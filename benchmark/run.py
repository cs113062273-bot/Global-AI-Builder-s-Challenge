from __future__ import annotations

import argparse
import csv
import json
import subprocess
import time
import shutil
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split

from src.common import ROOT, DATA, digest, now, read_json, write_json
from src.nlp.extract import Extractor, normalize, CONDITIONS
from src.taxonomy import Resolver
from src.retrieval.index import LiteratureIndex
from src.evidence.classify import classify_study, relation_to_claim, citation_check
from src.evidence.model import StudyModel, metadata_label


def git_commit():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    except subprocess.SubprocessError:
        return "UNCOMMITTED"


def taxonomy_cases(taxa):
    aliases = defaultdict(set)
    provenance = {}
    for t in taxa:
        for alias in t["aliases"]:
            key = normalize(alias["name"])
            aliases[key].add(t["id"])
            provenance[key] = alias["url"]
    cases = []
    for t in taxa:
        selected = [a for a in t["aliases"] if a["kind"] in ("ACCEPTED_NAME", "SYNONYM", "INPUT_SYNONYM_MATCH")][:8]
        selected += [a for a in t["aliases"] if a["kind"] == "VERNACULAR"][:3]
        for a in selected:
            cases.append({"id": f"taxonomy-{len(cases)}", "query": a["name"], "expected": sorted(aliases[normalize(a["name"]) ]), "tier": "SILVER", "category": a["kind"], "source_url": a["url"], "group": t["id"], "evaluation_scope": "LOOKUP_NOT_ML_GENERALIZATION"})
        name = t["name"]
        for variant in [name.lower(), name.replace(" ", "  "), name[:max(3,len(name)-2)] + name[-1], name[0] + ". " + name.split()[-1]]:
            cases.append({"id": f"taxonomy-{len(cases)}", "query": variant, "expected": [t["id"]], "tier": "SYNTHETIC", "category": "SPELLING_OR_ABBREVIATION", "source_url": t["provenance"]["url"], "group": t["id"], "evaluation_scope": "CONTROLLED_PERTURBATION_NOT_HISTORICAL_GOLD"})
    for value in ["zzzyyxx unknown specimen", "Unregistered plant 000", "London bridge", "Patient John", "quux not a species"]:
        cases.append({"id": f"taxonomy-{len(cases)}", "query": value, "expected": [], "tier": "SYNTHETIC", "category": "UNRESOLVABLE_NEGATIVE", "source_url": None, "group": "negative", "evaluation_scope": "SYNTHETIC_ABSTENTION"})
    unique = {c["query"].casefold(): c for c in cases}
    return list(unique.values())


def cluster_interval(rows, field="correct"):
    groups = defaultdict(list)
    for row in rows:
        groups[row["group"]].append(float(row[field]))
    keys = list(groups)
    if len(keys) < 5:
        return None
    rng = np.random.default_rng(20261102)
    means = [np.mean([x for key in rng.choice(keys,len(keys),replace=True) for x in groups[key]]) for _ in range(1000)]
    return {"low": round(float(np.quantile(means,.025)),3), "high": round(float(np.quantile(means,.975)),3), "clusters":len(keys), "draws":1000, "seed":20261102}


def identity_propagation(pipeline, passages, method):
    """Count identity-dependent changes that a single-answer presentation would hide."""
    names, rows = [], []
    for passage in passages:
        result = pipeline.analyze(passage['title']+'\n\n'+passage['text'], source={k:v for k,v in passage.items() if k!='text'}, method=method, persist=False)
        for c in result['identity_counterfactuals']:
            if len(c['branches']) < 2 and not c['open_world']:
                continue
            single = c['single_answer_view']
            others = [b for b in c['branches'] if b['taxon_id'] != single['taxon_id']]
            rows.append({'passage': passage['id'], 'name': c['label'], 'branches': len(c['branches']), 'open_world_alternatives': len(c['open_world']), 'sensitivity': c['sensitivity'], 'tie': single['tie_broken_arbitrarily'], 'single_answer': single['name'], 'single_state': single['would_state'], 'other_states': [b['state'] for b in others], 'hidden_papers': len(single['hidden_papers']), 'hidden_species_specific_papers': len(single['hidden_species_specific_papers']), 'misattributed_papers': len(single['misattributed_papers'])})
    multi = [r for r in rows if r['branches'] > 1]
    return {
        'scope': 'All bundled historical sections; behavioural counts of what a top-1 presentation would change, not accuracy against a referent',
        'retrieval': method,
        'names_considered': len(rows),
        'multi_candidate_names': len(multi),
        'open_world_names': sum(r['open_world_alternatives'] > 0 for r in rows),
        'top_tie_broken_by_sort_order': sum(r['tie'] for r in multi),
        'conclusion_changes_with_identity': sum(r['sensitivity'] == 'CONCLUSION_CHANGES_WITH_IDENTITY' for r in multi),
        'evidence_set_changes_with_identity': sum(r['sensitivity'] == 'EVIDENCE_SET_CHANGES_WITH_IDENTITY' for r in multi),
        'stable_across_candidates': sum(r['sensitivity'] == 'STABLE_ACROSS_CANDIDATES' for r in multi),
        'single_answer_false_absence': sum(r['single_state'] == 'NO_EVIDENCE_IN_SNAPSHOT' and any(s != 'NO_EVIDENCE_IN_SNAPSHOT' for s in r['other_states']) for r in multi),
        'hidden_papers': sum(r['hidden_papers'] for r in multi),
        'hidden_species_specific_papers': sum(r['hidden_species_specific_papers'] for r in multi),
        'misattributed_papers': sum(r['misattributed_papers'] for r in multi),
        'misattribution_scope': 'Papers listed under the top candidate only via the shared common name while naming another candidate',
        'rows': rows,
    }


def run(output, fast=False):
    started = time.perf_counter()
    taxa, papers, passages = [read_json(DATA / name) for name in ("taxa.json", "papers.json", "passages.json")]
    resolver, extractor = Resolver(taxa), Extractor(taxa)
    cases = taxonomy_cases(taxa)
    out = Path(output)
    out.mkdir(parents=True,exist_ok=True)
    write_json(ROOT / "benchmark" / "silver" / "taxonomy_lookup.json", [c for c in cases if c["tier"]=="SILVER"])
    write_json(ROOT / "benchmark" / "fixtures" / "taxonomy_perturbations.json", [c for c in cases if c["tier"]=="SYNTHETIC"])
    predictions, errors, summary, tax_metrics = [], [], [], {}
    for method in ("exact", "fuzzy", "full"):
        rows = []
        for c in cases:
            result = resolver.resolve(c["query"],method=method)
            actual = [x["taxon_id"] for x in result["candidates"]]
            expected = c["expected"]
            correct = bool(actual and actual[0] in expected) if expected else not actual
            rank = next((i+1 for i,t in enumerate(actual) if t in expected),None)
            row = {"task":"taxonomy", "method":method, **c, "predicted":actual, "status":result["status"], "correct":correct, "top3":bool(set(actual[:3]) & set(expected)) if expected else not actual, "reciprocal_rank":1/rank if rank else 0.0}
            rows.append(row); predictions.append(row)
            if not correct:
                errors.append({"task":"taxonomy", "method":method, "id":c["id"], "category":c["category"], "expected":";".join(expected), "actual":";".join(actual)})
        for tier in ("SILVER","SYNTHETIC"):
            subset = [r for r in rows if r["tier"]==tier]
            resolvable=[r for r in subset if r['expected']]
            negatives=[r for r in subset if not r['expected']]
            metrics = {"n":len(subset),"top1":round(float(np.mean([r['correct'] for r in subset])),3),"top3":round(float(np.mean([r['top3'] for r in subset])),3),"mrr":round(float(np.mean([r['reciprocal_rank'] for r in resolvable])),3),"mrr_scope":"Resolvable cases only; abstention scored separately", "abstention_negative_n":len(negatives),"abstention_accuracy":float(np.mean([r['correct'] for r in negatives])) if negatives else None,"top1_cluster_ci95":cluster_interval(subset), "ambiguous_reference_count":sum(len(r['expected'])>1 for r in subset)}
            tax_metrics[method+"_"+tier]=metrics
            summary.append({"task":"Modern taxonomy lookup","method":method,"n":len(subset),"tier":tier,"result":f"Top-1 {metrics['top1']:.1%}; Top-3 {metrics['top3']:.1%}; MRR {metrics['mrr']:.3f}"})
    # Historical headings supply structural weak labels, not exhaustive NER gold.
    heading_results=[]
    for p in passages:
        title=p['title'].rstrip('. ')
        found=extractor.mentions(title)
        heading_results.append({"passage_id":p['id'],"heading":title,"recognized":bool(found),"source_url":p['url'],"tier":"WEAK_SOURCE_STRUCTURE"})
    heading_recall=sum(r['recognized'] for r in heading_results)/max(len(heading_results),1)
    summary.append({"task":"Historical section-heading recognition","method":"gazetteer+patterns","n":len(heading_results),"tier":"WEAK","result":f"Recognized headings {heading_recall:.1%}; not exhaustive span F1"})
    # Independent publication IDs are held out; metadata labels are silver, not gold.
    labelled=[p for p in papers if metadata_label(p)]
    counts=Counter(metadata_label(p) for p in labelled)
    labelled=[p for p in labelled if counts[metadata_label(p)]>=4]
    study_metrics={"status":"NOT_RUN","reason":"Insufficient supported classes"}
    if len(set(metadata_label(p) for p in labelled))>=2:
        development,test=train_test_split(labelled,test_size=.3,random_state=20261102,stratify=[metadata_label(p) for p in labelled])
        train,calibration=train_test_split(development,test_size=.28,random_state=20261103,stratify=[metadata_label(p) for p in development])
        model=StudyModel();training=model.fit(train)
        expected=[metadata_label(p) for p in test]
        predicted=[model.predict(p['title']+' '+p['abstract'])['label'] for p in test]
        from src.evidence.calibration import fit_temperature, temperature_scale, calibration_metrics
        classes=list(model.model.classes_)
        cal_scores=model.model.predict_proba([p['title']+' '+p['abstract'] for p in calibration])
        cal_y=np.asarray([classes.index(metadata_label(p)) for p in calibration])
        temperature=fit_temperature(cal_scores,cal_y)
        test_scores=model.model.predict_proba([p['title']+' '+p['abstract'] for p in test])
        test_y=np.asarray([classes.index(y) for y in expected])
        calibrated={'task':'SILVER_STUDY_DESIGN_ONLY','calibration_n':len(calibration),'calibration_ids':[p['id'] for p in calibration],'test_n':len(test),'classes':classes,'temperature':temperature,'uncalibrated':calibration_metrics(test_scores,test_y),'temperature_scaled':calibration_metrics(temperature_scale(test_scores,temperature),test_y),'method':'One temperature fitted on a distinct calibration split; test labels never used for fitting'}
        rule_predictions=[]
        for p in test:
            value=classify_study({**p,"publication_types":[]})['types']
            rule_predictions.append(next((x for x in ['META_ANALYSIS','SYSTEMATIC_REVIEW','CLINICAL_TRIAL','REVIEW'] if x in value),'UNKNOWN'))
        study_metrics={"status":"RUN","tier":"SILVER_PUBLICATION_METADATA","train_n":len(train),"test_n":len(test),"split":"DOCUMENT_DISJOINT_STRATIFIED_SEED_20261102","train_ids":[p['id'] for p in train],"test_ids":[p['id'] for p in test],"training":training,"classifier_accuracy":float(accuracy_score(expected,predicted)),"classifier_macro_f1":float(f1_score(expected,predicted,average='macro',zero_division=0)),"rules_macro_f1":float(f1_score(expected,rule_predictions,average='macro',zero_division=0)),"per_class":classification_report(expected,predicted,output_dict=True,zero_division=0),"confusion_labels":sorted(set(expected+predicted)),"confusion_matrix":confusion_matrix(expected,predicted,labels=sorted(set(expected+predicted))).tolist()}
        study_metrics['calibration']=calibrated
        for method,actual in [('TFIDF logistic',predicted),('text rules',rule_predictions)]:
            summary.append({"task":"Study-design classification","method":method,"n":len(test),"tier":"SILVER","result":f"Macro-F1 {f1_score(expected,actual,average='macro',zero_division=0):.3f}; accuracy {accuracy_score(expected,actual):.1%}"})
            for p,y,a in zip(test,expected,actual):
                predictions.append({"task":"study_type","id":p['id'],"expected":y,"predicted":a,"method":method,"tier":"SILVER"})
                if y!=a:errors.append({"task":"study_type","method":method,"id":p['id'],"category":"STUDY_TYPE","expected":y,"actual":a})
    # Source-title lexical qrels are weak relevance labels, not clinical support labels.
    index=LiteratureIndex(papers,taxa)
    qrels=[]
    for t in taxa:
        for key, terms in CONDITIONS.items():
            relevant=[p['id'] for p in papers if normalize(t['name']) in normalize(p['title']) and any(normalize(term) in normalize(p['title']) for term in terms)]
            if relevant:qrels.append((t,key,set(relevant)))
    retrieval={}
    for method in ['bm25','embedding','hybrid']:
        if method!='bm25' and (fast or not index.encoder.available):
            retrieval[method]={"status":"NOT_RUN","reason":"fast mode" if fast else "encoder not installed"};continue
        values=[]
        for t,key,expected in qrels:
            actual=index.search(t,key,method=method,limit=5)
            values.append(len(expected & {r['paper']['id'] for r in actual})/len(expected))
        score=float(np.mean(values)) if values else None
        retrieval[method]={"n_queries":len(values),"recall_at5":score,"tier":"WEAK_TITLE_LEXICAL_QRELS","judgment_limit":"Title-name/condition matching, not expert relevance or entailment"}
        summary.append({"task":"Literature retrieval","method":method,"n":len(values),"tier":"WEAK","result":f"Recall@5 {score:.1%}" if score is not None else "No assessable queries"})
    # Exact snapshot integrity and deliberate corruptions, never called entailment accuracy.
    citation_results=[]
    for paper in papers:
        result=citation_check(paper,paper['abstract'][:min(len(paper['abstract']),100)],'SCIENTIFIC_NAME',True,paper)
        citation_results.append(result['status']!='REJECTED')
    corruptions=[]
    for p in papers[:20]:
        for field,value in [('pmid','invented-pmid'),('doi','10.0000/fabricated'),('title',p['title']+' WRONG')]:
            mutated={**p,field:value}
            corruptions.append(citation_check(mutated,'invented support not in the source','SCIENTIFIC_NAME',True,p)['status']=='REJECTED')
    grounding={"snapshot_metadata_checks_n":len(citation_results),"snapshot_metadata_pass_rate":sum(citation_results)/max(len(citation_results),1),"synthetic_corruptions_n":len(corruptions),"synthetic_corruption_rejection_rate":sum(corruptions)/max(len(corruptions),1),"expert_citation_grounding_precision":"NOT_MEASURED","unsupported_scientific_claim_rate":"NOT_MEASURED","reason":"Source/span integrity is not expert biomedical entailment; no human gold exists"}
    summary.append({"task":"Citation snapshot integrity","method":"identifier/title/span guard","n":len(citation_results),"tier":"SILVER_SOURCE_RECORDS","result":f"Source-record consistency {grounding['snapshot_metadata_pass_rate']:.1%}; not entailment precision"})
    external_gold = {}
    for subset_name,file_name in [('development','external_clinical_direction.json'),('transfer','external_transfer_direction.json')]:
        gold_path=ROOT/'benchmark'/'gold'/file_name
        if not gold_path.exists():continue
        from src.evidence.direction import outcome_direction
        gold=read_json(gold_path);expected=[c['expected_code'] for c in gold]
        for aware in [False,True]:
            method='outcome_aware_rules' if aware else 'lexical_direction'
            actual=[outcome_direction(c['evidence'],c['outcome'],aware=aware)['code'] for c in gold]
            predicted=[x if x is not None else 99 for x in actual]
            key=subset_name+'_'+method
            value={"n":len(gold),"articles":len({c['paper']['id'] for c in gold}),"accuracy":float(accuracy_score(expected,predicted)) if gold else None,"macro_f1":float(f1_score(expected,predicted,labels=[-1,0,1],average='macro',zero_division=0)) if gold else None,"macro_scope":"Fixed three directions; absent classes score zero; inspect support counts","class_support":dict(Counter(expected)),"coverage":sum(x is not None for x in actual)/max(len(gold),1),"upstream":"Evidence Inference published human annotations","task":"Outcome direction on supplied evidence; not end-to-end retrieval or historical identity","tier":"EXTERNAL_HUMAN_GOLD","subset":subset_name,"confusion_labels":[-1,0,1,99],"confusion_matrix":confusion_matrix(expected,predicted,labels=[-1,0,1,99]).tolist()}
            external_gold[key]=value
            summary.append({"task":"Clinical direction / "+subset_name,"method":method,"n":len(gold),"tier":"EXTERNAL_HUMAN_GOLD","result":f"Accuracy {value['accuracy']:.1%}; macro-F1 {value['macro_f1']:.3f}; coverage {value['coverage']:.1%}"})
            for c,y,a in zip(gold,expected,predicted):
                predictions.append({"task":"external_clinical_direction","id":c['id'],"expected":y,"predicted":a,"method":method,"subset":subset_name,"tier":"EXTERNAL_HUMAN_GOLD","group":c['paper']['id']})
                if y!=a:errors.append({"task":"external_clinical_direction","method":subset_name+'/'+method,"id":c['id'],"category":"RELATION_SCOPE_OR_DIRECTION","expected":str(y),"actual":str(a)})
    # Component ablations use the same source-backed passages and explicit coverage denominators.
    from src.pipeline import Pipeline
    p=Pipeline();ablation=[]
    demo_passages=[x for x in passages if any(s in x['title'] for s in ['CAMOM','FEVERFEW','VALERIAN'])][:3]
    for name,config in [('full',{}),('no_synonyms',{'use_synonyms':False}),('first_identity_only',{'branch_propagation':False}),('no_citation_guard',{'citation_guard':False})]:
        rows=[]
        for passage in demo_passages:
            result=p.analyze(passage['title']+'\n\n'+passage['text'],source={k:v for k,v in passage.items() if k!='text'},method='bm25' if fast or not p.index.encoder.available else 'hybrid',persist=False,**config)
            rows.append({'passage':passage['id'],'branches_in_evidence':len({e['taxon_id'] for e in result['evidence']}),'evidence_records':len(result['evidence']),'retained_span_links':sum(e['citation']['exact_support_span'] for e in result['evidence']),'total_citation_links':len(result['evidence']),'latency_ms':result['performance']['latency_ms']})
        ablation.append({'method':name,'cases':rows,'evidence_records':sum(r['evidence_records'] for r in rows),'branch_coverage_sum':sum(r['branches_in_evidence'] for r in rows),'scope':'Component behavior on source-backed demo cases, not independent scientific accuracy'})
    # Identity propagation: what a single-answer presentation would misstate, on every bundled section.
    propagation=identity_propagation(p,passages,'bm25')
    summary.append({"task":"Identity propagation (all 28 sections)","method":"single answer vs candidate branches","n":propagation['multi_candidate_names'],"tier":"BEHAVIOURAL_COUNT","result":f"{propagation['conclusion_changes_with_identity']} names change branch-level conclusion; {propagation['single_answer_false_absence']} single answers would report no evidence while another branch has some; {propagation['hidden_papers']} papers hidden; {propagation['misattributed_papers']} misattributed to the top candidate"})
    # Second historical source, frozen before evaluation; source-asserted references, not gold.
    from benchmark.historical_transfer import run as historical_transfer
    transfer,transfer_predictions=historical_transfer(taxa,p.congeners)
    predictions.extend(transfer_predictions)
    for method,value in transfer['results'].items():
        v=value['primary_ai_audited_subject']
        summary.append({"task":"Historical identity transfer (Fernie 1897)","method":method,"n":v['n'],"tier":"SOURCE_ASSERTED_REFERENCE","result":f"In-snapshot candidate recall {v['outcomes']['CORRECT_SINGLE']+v['outcomes']['CORRECT_IN_HEDGED_SET']}/{v['in_snapshot_n']}; correct abstention {v['outcomes']['CORRECT_ABSTAIN']}/{v['out_of_snapshot_n']}; false certainty {v['false_certainty_count']}/{v['single_candidate_outputs']} single answers"})
        for r in transfer_predictions:
            if r['method']==method and r['outcome'] in ('FALSE_CERTAINTY','WRONG_SINGLE','WRONG_HEDGED_SET','MISSED_IN_SNAPSHOT'):
                errors.append({"task":"historical_transfer_identity","method":method,"id":r['id'],"category":{"FALSE_CERTAINTY":"DATABASE_GAP_FALSE_CERTAINTY","MISSED_IN_SNAPSHOT":"HISTORICAL_NOMENCLATURE"}.get(r['outcome'],"COMMON_NAME_AMBIGUITY"),"expected":r['reference'],"actual":";".join(r['predicted_names'])})
    if 'open_world_gbif_baseline' in transfer:
        g=transfer['open_world_gbif_baseline']
        summary.append({"task":"Historical identity transfer (Fernie 1897)","method":"GBIF vernacular search (recorded, open-world)","n":g['n'],"tier":"SOURCE_ASSERTED_REFERENCE","result":f"Correct {g['outcomes'].get('CORRECT',0)}, wrong {g['wrong_answers']}, no answer {g['outcomes'].get('NO_ANSWER',0)}; accuracy when answered {g['accuracy_when_answered']:.1%}"})
    metrics={"status":"RUN","created_at":now(),"identity_propagation":propagation,"historical_transfer":transfer,"git_commit":git_commit(),"snapshot_sha256":p.snapshot,"protocol_version":"0.3 actual limited-scope evaluation; amendment documented","summary":summary,"taxonomy":tax_metrics,"historical_headings":{"n":len(heading_results),"recognized_fraction":heading_recall,"tier":"WEAK_SOURCE_STRUCTURE","details":heading_results},"study_type":study_metrics,"retrieval":retrieval,"citations":grounding,"external_gold_direction":external_gold,"ablation":ablation,"calibration":{"historical_identity":"NOT_FIT","display":"QUALITATIVE_ONLY","reason":"No independent expert historical identity labels; study-design silver calibration is a separate task in study_type.calibration"},"runtime_seconds":round(time.perf_counter()-started,2),"gold_cases":sum(v['n'] for k,v in external_gold.items() if k.endswith('outcome_aware_rules')),"historical_identity_gold_cases":0,"llm_baselines":{"status":"NOT_RUN","reason":"No generative model installed; neural retrieval and supervised local classifier are the actual learned components"},"limitations":["No human historical-identity gold or generalization estimate; external clinical labels test a separate narrow task.","Taxonomy scores measure access to the same authoritative synonym snapshot; this is lookup capability.","Weak retrieval labels use title matching, not expert relevance or clinical support.","Publication design labels are database-derived silver; sparse classes and document-only split limit generalization.","Citation consistency and synthetic corruption detection do not measure expert entailment or clinical validity."]}
    metrics['pipeline_code_fingerprint']=p.code_fingerprint
    metrics['benchmark_runner_sha256']=digest(Path(__file__).read_bytes())
    metrics['git_dirty']=bool(subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip())
    if (out/'metrics.json').exists():
        previous=read_json(out/'metrics.json');archive=ROOT/'reports'/'experiments'/('run-'+digest(previous['created_at'])[:12]);archive.mkdir(parents=True,exist_ok=True)
        for name in ['metrics.json','predictions.jsonl','errors.csv','report.md','ablations.json']:
            if (out/name).exists():shutil.copy2(out/name,archive/name)
    write_json(out/'metrics.json',metrics)
    (out/'predictions.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in predictions),encoding='utf-8')
    with (out/'errors.csv').open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=['task','method','id','category','expected','actual']);writer.writeheader();writer.writerows(errors)
    report='# Evaluation results\n\n'+ '\n'.join(f"- {r['task']} / {r['method']}: n={r['n']}, {r['tier']}, {r['result']}" for r in summary)+'\n\n## Limitations\n\n'+'\n'.join('- '+x for x in metrics['limitations'])+'\n'
    (out/'report.md').write_text(report,encoding='utf-8')
    write_json(out/'ablations.json',ablation)
    write_json(ROOT/'reports'/'failure_summary.json',{'failures':len(errors),'categories':dict(Counter(e['category'] for e in errors)),'source':'reports/benchmark/errors.csv','note':'No failures suppressed; lookup/synthetic/silver labels are not human historical gold'})
    registry=ROOT/'reports'/'experiments.jsonl'
    with registry.open('a',encoding='utf-8') as f:f.write(json.dumps({'id':digest(now())[:12],'created_at':now(),'git_commit':git_commit(),'snapshot':p.snapshot,'config':{'fast':fast},'metrics_file':str(out.relative_to(ROOT))+'/metrics.json' if out.is_relative_to(ROOT) else 'external-output/metrics.json','runtime_seconds':metrics['runtime_seconds'],'model':'MiniLM ONNX + TFIDF logistic' if index.encoder.available and not fast else 'BM25 + TFIDF logistic','gpu_used':False})+'\n')
    print(report)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',default=str(ROOT/'reports'/'benchmark'));parser.add_argument('--fast',action='store_true');args=parser.parse_args();run(Path(args.output),args.fast)
