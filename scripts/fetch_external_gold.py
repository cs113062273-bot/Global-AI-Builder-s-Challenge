"""Small external human-annotated clinical direction audit, with per-article text rights."""
import csv
import argparse
import io
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlencode
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from bs4 import BeautifulSoup
from src.common import ROOT, now, digest, write_json
from src.ingestion.client import ScientificClient


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--transfer',action='store_true');args=parser.parse_args()
    cache=ROOT/'.cache'/'evidence-inference';cache.mkdir(parents=True,exist_ok=True)
    client=ScientificClient()
    raw={}
    for name in ['prompts_merged.csv','annotations_merged.csv']:
        path=cache/name
        if not path.exists():
            from urllib.request import urlopen
            from src.ingestion.tls import tls_context
            with urlopen('https://raw.githubusercontent.com/jayded/evidence-inference/master/annotations/'+name,timeout=60,context=tls_context()) as response: body=response.read(12_000_000)
            path.write_bytes(body)
        raw[name]=path.read_text(encoding='utf-8')
    prompts=list(csv.DictReader(io.StringIO(raw['prompts_merged.csv'])))
    terms=['chamomile','camomile','valerian','hypericum','feverfew','peppermint','salix','ginger','ginkgo']
    botanical=[p for p in prompts if any(term in p['Intervention'].lower() for term in terms)]
    if args.transfer:
        excluded_ids={p['PMCID'] for p in botanical}
        groups=defaultdict(list)
        for p in prompts:
            if p['PMCID'] not in excluded_ids:groups[p['PMCID']].append(p)
        selected_ids=sorted(groups,key=lambda x:digest('transfer-v1:'+x))[:24]
        prompts=[p for key in selected_ids for p in sorted(groups[key],key=lambda x:x['PromptID'])[:3]]
    else:prompts=botanical
    annotations=defaultdict(list)
    for row in csv.DictReader(io.StringIO(raw['annotations_merged.csv'])):
        if row['Valid Label'].lower()=='true' and row['Valid Reasoning'].lower()=='true':annotations[row['PromptID']].append(row)
    sources={};excluded=[]
    for pmcid in sorted({p['PMCID'] for p in prompts}):
        result, provenance=client.json('https://www.ebi.ac.uk/europepmc/webservices/rest/search?'+urlencode({'query':'PMCID:PMC'+pmcid,'format':'json','resultType':'core','pageSize':1}))
        rows=result.get('resultList',{}).get('result',[])
        if not rows:excluded.append({'pmcid':pmcid,'reason':'NOT_FOUND'});continue
        paper=rows[0];licence=paper.get('license','').lower().strip()
        if licence not in ('cc by','cc0','cc-by'):
            excluded.append({'pmcid':pmcid,'reason':'ARTICLE_LICENCE_NOT_APPROVED','licence':paper.get('license')});continue
        sources[pmcid]={'id':'PMC'+pmcid,'title':BeautifulSoup(paper['title'],'html.parser').get_text(' ',strip=True),'doi':paper.get('doi'),'pmid':paper.get('pmid'),'licence':paper['license'],'authors':paper.get('authorString'),'url':'https://europepmc.org/articles/PMC'+pmcid,'provenance':provenance}
    cases=[]
    for p in prompts:
        rows=annotations[p['PromptID']]
        if p['PMCID'] not in sources or not rows:continue
        labels={r['Label Code'] for r in rows}
        if len(labels)!=1:
            excluded.append({'prompt_id':p['PromptID'],'reason':'ANNOTATOR_DISAGREEMENT'});continue
        # Published annotation evidence comes from the paper, whose CC BY rights have
        # been checked above. Attribution and upstream annotation licence stay distinct.
        row=max(rows,key=lambda r:len(r['Annotations']))
        cases.append({'id':'evidence-inference-'+p['PromptID'],'tier':'EXTERNAL_HUMAN_GOLD','task':'CLINICAL_OUTCOME_DIRECTION_ON_SUPPLIED_EVIDENCE','intervention':p['Intervention'],'comparator':p['Comparator'],'outcome':p['Outcome'],'expected_code':int(row['Label Code']),'expected_label':row['Label'],'evidence':row['Annotations'],'annotation_count':len(rows),'annotation_agreement':'ALL_AVAILABLE_VALID_ANNOTATIONS_AGREE','in_abstract':row['In Abstract'],'paper':sources[p['PMCID']],'annotation_source':'https://github.com/jayded/evidence-inference','annotation_rights':'Repository MIT; original paper span separately CC BY/CC0','scope_note':'External published human annotations, not annotations or historical validation performed by this project. Ginger/ginkgo may be outside the application taxonomy snapshot.'})
    name='external_transfer_direction' if args.transfer else 'external_clinical_direction'
    write_json(ROOT/'benchmark'/'gold'/(name+'.json'),cases)
    write_json(ROOT/'reports'/(name+'_acquisition.json'),{'created_at':now(),'upstream':'jayded/evidence-inference','selection':'24 article groups by SHA256(transfer-v1:PMCID), excluding botanical development articles; <=3 prompts per group; article-rights filter; no label-based outcome selection' if args.transfer else 'Botanical keyword development subset','source_files':{n:digest(t) for n,t in raw.items()},'candidate_prompts':len(prompts),'accepted_cases':len(cases),'accepted_articles':len(sources),'excluded':excluded,'rights_note':'Only selected evidence spans from explicitly CC BY/CC0 articles bundled. No full raw annotation corpus redistributed.'})
    print('External human-labelled cases:',len(cases),'approved articles:',len(sources))


if __name__=='__main__':main()
