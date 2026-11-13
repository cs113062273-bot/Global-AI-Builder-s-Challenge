"""Record exact selected releases without granting blanket rights to a source family."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, DATA, now, read_json, write_json

registry=read_json(ROOT/'data'/'source_registry.yaml')
manifest=read_json(DATA/'acquisition.json')
releases=[]
for ds in manifest.get('taxonomy_datasets',[]):
    releases.append({'id':ds['id'],'source_id':'gbif','licence':ds['licence'],'title':ds['title'],'citation':ds.get('citation'),'retrieved_at':ds['retrieved_at'],'url':ds['url'],'allowed_fields':['accepted names','scientific names','synonym names','English vernacular names'],'scope':'Only the selected dataset names/metadata, not every GBIF resource'})
releases.append({'id':'culpeper-49513-1850-selected-prose','source_id':'culpeper','licence':'PUBLIC_DOMAIN_HISTORICAL_TEXT','title':manifest['historical']['title'],'retrieved_at':manifest['historical']['retrieved_at'],'url':manifest['historical']['url'],'allowed_fields':['selected historical prose'],'scope':'1850 authored prose only; modern notes and images excluded; whitespace normalized','attribution':manifest['historical']['attribution']})
for p in read_json(DATA/'papers.json'):
    releases.append({'id':p['id'],'source_id':'europe_pmc','licence':p['licence'],'authors':p['authors'],'title':p['title'],'url':p['url'],'doi':p.get('doi'),'retrieved_at':p['provenance']['retrieved_at'],'rights_evidence':p['provenance']['url'],'allowed_fields':['metadata','abstract prose'],'scope':'Article-level CC BY/CC0 statement returned by Europe PMC; licence version not supplied by index; no figures or full text bundled'})
gold=read_json(ROOT/'benchmark'/'gold'/'external_clinical_direction.json')
transfer=ROOT/'benchmark'/'gold'/'external_transfer_direction.json'
if transfer.exists():gold+=read_json(transfer)
for p in {c['paper']['id']:c['paper'] for c in gold}.values():
    releases.append({'id':'external-gold-'+p['id'],'source_id':'evidence_inference_annotations','licence':p['licence'],'authors':p['authors'],'title':p['title'],'url':p['url'],'retrieved_at':p['provenance']['retrieved_at'],'allowed_fields':['selected published human annotation labels','support spans from this licensed article'],'scope':'Paper span CC BY/CC0; annotation repository MIT, original authors credited separately'})
used={'gbif':['accepted/synonym/English vernacular names'],'culpeper':[f"{len(read_json(DATA/'passages.json'))} selected historical prose sections"],'europe_pmc':[f"{len(read_json(DATA/'papers.json'))} article-level licensed abstracts and metadata"],'pubchem':['compound identifiers and molecular formula facts']}
for source in registry['sources']:
    if source['source_id'] in used:
        source['data_categories_used']=used[source['source_id']]
        source['retrieval_date']=now()[:10]
        source['notes']+=' Selected-release scope and rights evidence are in data/releases.json. No blanket rights approval is implied.' if 'data/releases.json' not in source['notes'] else ''
if not any(s['source_id']=='evidence_inference_annotations' for s in registry['sources']):
    registry['sources'].append({'source_id':'evidence_inference_annotations','source_name':'Evidence Inference selected external human annotations','owner':'Eric Lehman, Jay DeYoung, Regina Barzilay, Byron C. Wallace; article rights holders separately','url':'https://github.com/jayded/evidence-inference','access_method':'Public repository CSV, local filtering, article-level Europe PMC rights check','licence':'REPOSITORY_MIT; ARTICLE_SPANS_CC_BY_OR_CC0','terms':'https://github.com/jayded/evidence-inference/blob/master/LICENSE','retrieval_date':now()[:10],'redistribution_allowed':'CONDITIONAL','commercial_restrictions':'Retain upstream MIT notice and per-article attribution/licence; no blanket rights to raw full texts','citation_requirement':'Lehman et al. NAACL 2019 and DeYoung et al. BioNLP 2020; each original article','data_categories_used':['15 selected published human labels and licensed support spans'],'planned_categories':[],'cache_policy':'Full CSV private/ignored; selected attributed cases public','notes':'External gold tests clinical outcome direction, not historical identity or newly performed human review. Per-article rights evidence in data/releases.json.','status':'REVIEWED_CONDITIONAL'})
releases.append({'id':'pubchem-identifiers-selected','source_id':'pubchem','licence':'PUBLIC_FACTUAL_IDENTIFIERS_ONLY','retrieved_at':now(),'url':'https://pubchem.ncbi.nlm.nih.gov/','allowed_fields':['compound name','CID','molecular formula'],'scope':'Factual identifier metadata only, no copied narrative or inferred plant–compound relationships'})
write_json(ROOT/'data'/'releases.json',{'generated_at':now(),'policy':'Selected records only; no blanket source licence; preserve all attribution and source-specific restrictions','releases':releases})
write_json(ROOT/'data'/'source_registry.yaml',registry)
print('Source families:',len(registry['sources']),'selected release records:',len(releases))
