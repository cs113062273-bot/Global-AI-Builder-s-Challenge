"""Small attributed ChEMBL assay snapshot, joined by exact InChIKey.

Database bioactivity is a measured assay result, never a plant-content assertion
or a claim that a historical preparation treats a disease. ChEMBL derivatives
retain their own CC BY-SA 3.0 licence, separate from the MIT application.
"""
import sys
from pathlib import Path
from urllib.parse import urlencode
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, DATA, read_json, write_json, now, digest
from src.ingestion.client import ScientificClient


def main():
    c = ScientificClient()
    status, status_prov = c.json('https://www.ebi.ac.uk/chembl/api/data/status.json')
    records, mappings, failures = [], [], []
    for compound in read_json(DATA / 'compounds.json'):
        try:
            props, prop_prov = c.json(f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/{compound['cid']}/property/InChIKey/JSON")
            key = props['PropertyTable']['Properties'][0]['InChIKey']
            molecules, mapping_prov = c.json('https://www.ebi.ac.uk/chembl/api/data/molecule.json?' + urlencode({'molecule_structures__standard_inchi_key': key, 'limit': 5}))
            exact = [m for m in molecules.get('molecules', []) if (m.get('molecule_structures') or {}).get('standard_inchi_key') == key]
            if len(exact) != 1:
                failures.append({'cid': compound['cid'], 'status': 'NO_UNIQUE_EXACT_STRUCTURE', 'matches': len(exact)})
                continue
            molecule = exact[0]
            mol_id = molecule['molecule_chembl_id']
            mapping = {'cid': compound['cid'], 'name': compound['name'], 'inchi_key': key, 'chembl_id': mol_id, 'match': 'EXACT_INCHIKEY', 'pubchem_provenance': prop_prov, 'chembl_provenance': mapping_prov}
            mappings.append(mapping)
            url = 'https://www.ebi.ac.uk/chembl/api/data/activity.json?' + urlencode({'molecule_chembl_id': mol_id, 'standard_type__in': 'IC50,Ki,Kd,EC50', 'standard_relation': '=', 'standard_units': 'nM', 'target_organism': 'Homo sapiens', 'order_by': 'activity_id', 'limit': 12})
            activities, provenance = c.json(url)
            rows = activities.get('activities', [])
            targets = sorted({r['target_chembl_id'] for r in rows if r.get('target_chembl_id')})
            targetmap = {}
            if targets:
                target_data, target_prov = c.json('https://www.ebi.ac.uk/chembl/api/data/target.json?' + urlencode({'target_chembl_id__in': ','.join(targets), 'limit': 100}))
                targetmap = {r['target_chembl_id']: {k: r.get(k) for k in ('target_chembl_id', 'pref_name', 'organism', 'target_type', 'target_components')} for r in target_data.get('targets', [])}
            for a in rows:
                if a.get('standard_relation') != '=' or a.get('standard_units') != 'nM' or a.get('target_organism') != 'Homo sapiens' or a.get('data_validity_comment'):
                    continue
                target = targetmap.get(a['target_chembl_id'])
                if not target:
                    continue
                records.append({'id': 'chembl-activity:' + str(a['activity_id']), 'cid': compound['cid'], 'compound': compound['name'], 'molecule_chembl_id': mol_id, 'inchi_key': key, 'target': target, 'standard_type': a['standard_type'], 'standard_value': a['standard_value'], 'standard_units': a['standard_units'], 'standard_relation': a['standard_relation'], 'assay_id': a['assay_chembl_id'], 'assay_type': a.get('assay_type'), 'assay_description': a.get('assay_description'), 'document_id': a.get('document_chembl_id'), 'document_year': a.get('document_year'), 'pchembl_value': a.get('pchembl_value'), 'potential_duplicate': a.get('potential_duplicate'), 'data_validity_comment': a.get('data_validity_comment'), 'url': 'https://www.ebi.ac.uk/chembl/explore/activity/' + str(a['activity_id']), 'licence': 'CC-BY-SA-3.0', 'provenance': provenance, 'target_provenance': target_prov, 'scope': 'Reported assay measurement for the isolated molecule. Not a clinical effect, a verified mechanism in humans, or proof that a named plant/preparation contains the molecule.'})
            print(compound['name'], mol_id, len(rows), 'candidate assays', flush=True)
        except Exception as exc:
            failures.append({'cid': compound['cid'], 'status': 'ACQUISITION_FAILED', 'error': type(exc).__name__ + ': ' + str(exc)[:200]})
            print(compound['name'], 'acquisition failed', type(exc).__name__, flush=True)
    output = {'created_at': now(), 'source': 'ChEMBL', 'release': status, 'release_provenance': status_prov, 'licence': 'CC-BY-SA-3.0', 'licence_url': 'https://creativecommons.org/licenses/by-sa/3.0/', 'rights_source': 'https://chembl.gitbook.io/chembl-interface-documentation/about', 'attribution': 'ChEMBL team, EMBL-EBI and original assay publications identified by document_id. Selected, transformed fields under CC BY-SA 3.0.', 'selection': 'Six existing PubChem compounds; exact InChIKey join; first 12 ChEMBL activities by activity_id with human target, IC50/Ki/Kd/EC50, equality and nM. Exclude flagged validity records. No potency-based selection. Not comprehensive.', 'mappings': mappings, 'records': records, 'failures': failures}
    path = DATA / 'mechanisms.json'
    write_json(path, output)
    write_json(ROOT / 'data' / 'mechanisms.lock.json', {'file': str(path.relative_to(ROOT)).replace('\\', '/'), 'sha256': digest(path.read_bytes()), 'licence': 'CC-BY-SA-3.0', 'records': len(records)})
    print('Saved', len(records), 'assay records;', len(failures), 'unavailable mappings')


if __name__ == '__main__':
    main()
