"""Audit exact source anchors, identity assumptions and priority arithmetic.

Structural verification is not independent historical annotation. Selected
single-plant passages are source-read regression checks, not a new blind test.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, DATA, read_json, write_json, now, digest
from src.evidence.map_support import priority


def main():
    path=ROOT/'reports/evidence_map.json'
    report=read_json(path)
    passages={p['id']:p for file in ('passages.json','fernie_passages.json') for p in read_json(DATA/file)}
    links=eligible=uncertain=0
    unique=set()
    checks=[]
    for row in report['rows']:
        assert row['direct_statements']+row['uncertain_statements']==row['historical_statements']
        assert row['historical_statements']==len(row['statements'])
        score,parts=priority(row,row['state'],row)
        assert score==row['lead_score'] and parts==row['priority_components']
        for source in row['statements']:
            passage=passages[source['source_id']]
            text=passage['title']+'\n\n'+passage['text']
            span=source['statement']
            assert text[span['start']:span['end']]==span['text']==source['text']
            assert row['taxon_id'] in {c['taxon_id'] for c in source['identity_candidates']}
            links+=1
            eligible+=source['eligible_for_priority']
            uncertain+=not source['eligible_for_priority']
            unique.add((source['source_id'],source['claim_id']))
    selected=[
        ('Raw Onions increase the flow of urine','Allium cepa',{'Allium sativum','Allium ampeloprasum'}),
        ('Onions, when eaten at night','Allium cepa',{'Allium sativum','Allium ampeloprasum'}),
        ('If employed as a poultice for ear-ache','Allium cepa',{'Allium sativum','Allium ampeloprasum'}),
        ('Garlic proves useful in asthma','Allium sativum',{'Allium cepa','Allium ampeloprasum'}),
        ('"Spearmint," says John Evelyn','Mentha spicata',{'Mentha piperita','Mentha pulegium'}),
    ]
    for prefix,wanted,excluded in selected:
        found=[(r,s) for r in report['rows'] for s in r['statements'] if s['text'].lstrip().startswith(prefix)]
        assert found,prefix
        assert any(r['taxon']==wanted and s['eligible_for_priority'] for r,s in found),prefix
        assert not any(r['taxon'] in excluded for r,s in found),prefix
        checks.append({'source_opening':prefix,'linked_plant':wanted,'excluded_heading_peers':sorted(excluded),'passed':True})
    result={'created_at':now(),'tier':'STRUCTURAL_AND_SOURCE_READ_DEVELOPMENT_AUDIT_NOT_BLIND_GOLD','map_sha256':digest(path.read_bytes()),'code_fingerprint':report['code_fingerprint'],'pairs':len(report['rows']),'statement_topic_plant_links':links,'unique_source_statements':len(unique),'eligible_links':eligible,'uncertain_links_with_no_priority_weight':uncertain,'exact_source_anchors_and_identity_membership_passed':True,'priority_arithmetic_passed':True,'selected_source_checks':checks,'all_checks_passed':True}
    write_json(ROOT/'reports/map_provenance_audit.json',result)
    print(result)


if __name__=='__main__':main()
