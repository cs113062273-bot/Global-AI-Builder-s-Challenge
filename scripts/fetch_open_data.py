"""Acquire a small, attributed, rights-filtered research demonstration snapshot."""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from urllib.parse import quote, urlencode

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bs4 import BeautifulSoup
from src.common import DATA, ROOT, digest, now, write_json
from src.ingestion.client import ScientificClient

NAMES = ["Salvia officinalis", "Matricaria chamomilla", "Chamaemelum nobile", "Salix alba", "Salix fragilis", "Hypericum perforatum", "Valeriana officinalis", "Tanacetum parthenium", "Mentha x piperita", "Mentha spicata", "Mentha aquatica", "Achillea millefolium", "Althaea officinalis", "Plantago major", "Plantago lanceolata", "Urtica dioica", "Rosmarinus officinalis", "Thymus vulgaris", "Sambucus nigra", "Melissa officinalis", "Lavandula angustifolia", "Glycyrrhiza glabra", "Digitalis purpurea", "Artemisia absinthium"]
QUERIES = ['"feverfew"', '"chamomile"', '"valerian"', '"Hypericum perforatum"', '"Salix" AND pain', '"Mentha" AND gastrointestinal', 'chamomile AND randomized', 'valerian AND randomized', 'Hypericum AND placebo', 'feverfew AND migraine', 'peppermint AND placebo']


def historical(client):
    url = "https://www.gutenberg.org/ebooks/49513.html.images"
    # Use the stable content endpoint, avoiding ebook image redistribution.
    url = "https://www.gutenberg.org/files/49513/49513-h/49513-h.htm"
    text, meta = client.get(url)
    if "END OF THE PROJECT GUTENBERG EBOOK" not in text or "</html>" not in text:
        raise ValueError("Historical HTML is truncated; do not ingest incomplete source")
    soup = BeautifulSoup(text, "html.parser")
    for element in soup(["script", "style"]):
        element.decompose()
    headings = []
    for heading in soup.find_all(["h2", "h3", "h4"]):
        title = re.sub(r"\s+", " ", heading.get_text(" ", strip=True))
        parts = []
        for sibling in heading.next_elements:
            if getattr(sibling, "name", None) in ("h2", "h3", "h4"):
                break
            if getattr(sibling, "name", None) == "p":
                parts.append(re.sub(r"\s+", " ", sibling.get_text(" ", strip=True)))
        body = "\n\n".join(parts)
        if len(body) >= 80 and len(title) < 100 and title.upper() == title:
            headings.append({"title": title, "text": body, "anchor": heading.get("id") or (heading.find("a", id=True) or {}).get("id"), "section_index": len(headings)})
    selected = []
    patterns = ["CAMOM", "CHAMOM", "FEVERFEW", "FEATHERFEW", "VALERIAN", "WILLOW", "JOHN", "MINT", "SAGE", "YARROW", "PLANTAIN", "MARSH", "NETTLE", "ROSEMARY", "THYME", "ELDER", "BALM", "LAVENDER", "LIQUORICE", "FOX", "WORMWOOD"]
    for section in headings:
        if any(p in section["title"] for p in patterns):
            selected.append({"id": "culpeper-" + str(section["section_index"]), "source_id": "culpeper-49513", **section, "language": "en", "processing": "HTML paragraph text with internal whitespace collapsed; paragraph boundaries preserved; no wording rewritten", "context": "European herbal, Thomas Kelly London edition dated MDCCCL (1850), attributed to Nicholas Culpeper. Editorial transmission must not be confused with an unmodified seventeenth-century text. Astrological and therapeutic statements are source attestation only.", "date": 1850, "community": None, "licence": "PUBLIC_DOMAIN_HISTORICAL_TEXT", "url": "https://www.gutenberg.org/ebooks/49513"})
    if len(selected) < 3:
        raise ValueError(f"Historical section parsing produced only {len(selected)} selected sections; inspect the source")
    # Only the historical authored sections are redistributed. No images or modern notes.
    write_json(DATA / "passages.json", selected)
    return {"id": "culpeper-49513", "title": "The Complete Herbal — Thomas Kelly, London, MDCCCL (1850); Gutenberg ebook 49513", "owner": "Nicholas Culpeper; compiled edition/transcription credited at source", "url": "https://www.gutenberg.org/ebooks/49513", "licence": "PUBLIC_DOMAIN_HISTORICAL_TEXT", "rights_note": "Historical authored prose only; no modern transcriber notes or images. Gutenberg identifies the ebook as public domain in the USA; preserve edition context and applicable local rules for reuse.", "edition_date": 1850, "edition_support": "LONDON: THOMAS KELLY, 17, PATERNOSTER ROW. MDCCCL.", "attribution": "Nicholas Culpeper; transcription produced by Chris Curnow, Emmy and Distributed Proofreaders; source images Internet Archive.", "selected_sections": len(selected), **meta}


def taxonomy(client):
    taxa, datasets = {}, {}
    for name in NAMES:
        match, meta = client.json("https://api.gbif.org/v1/species/match?" + urlencode({"name": name, "kingdom": "Plantae", "verbose": "true"}))
        key = match.get("acceptedUsageKey") or match.get("usageKey")
        if not key:
            raise ValueError(f"Taxonomy match absent for {name}")
        record, record_meta = client.json(f"https://api.gbif.org/v1/species/{key}")
        dataset_key = record.get("datasetKey")
        if dataset_key not in datasets:
            dataset, dm = client.json(f"https://api.gbif.org/v1/dataset/{dataset_key}")
            licence = dataset.get("license", "UNKNOWN")
            if not any(s in licence.lower() for s in ["creativecommons.org/licenses/by/", "creativecommons.org/publicdomain/zero/"]):
                raise ValueError(f"Unapproved taxonomy dataset licence: {licence}")
            datasets[dataset_key] = {"id": dataset_key, "title": dataset.get("title"), "licence": licence, "citation": dataset.get("citation"), **dm}
        vern, vm = client.json(f"https://api.gbif.org/v1/species/{key}/vernacularNames?limit=200")
        syn, sm = client.json(f"https://api.gbif.org/v1/species/{key}/synonyms?limit=100")
        aliases = [{"name": record.get("canonicalName", name), "kind": "ACCEPTED_NAME", "url": f"https://www.gbif.org/species/{key}"}]
        if name.casefold() != aliases[0]["name"].casefold():
            aliases.append({"name": name, "kind": "INPUT_SYNONYM_MATCH", "url": meta["url"]})
        for row in syn.get("results", []):
            if row.get("canonicalName"):
                aliases.append({"name": row["canonicalName"], "kind": "SYNONYM", "url": f"https://www.gbif.org/species/{row['key']}"})
        for row in vern.get("results", []):
            if row.get("language") in ("eng", "en") and row.get("vernacularName"):
                aliases.append({"name": row["vernacularName"], "kind": "VERNACULAR", "url": vm["url"]})
        taxa[str(key)] = {"id": f"gbif:{key}", "name": record.get("canonicalName", name), "scientific_name": record.get("scientificName", name), "rank": record.get("rank"), "family": record.get("family"), "genus": record.get("genus"), "status": record.get("taxonomicStatus"), "aliases": list({(a['name'].casefold(), a['kind']): a for a in aliases}.values()), "dataset_id": dataset_key, "licence": datasets[dataset_key]["licence"], "provenance": record_meta, "match_provenance": meta}
        print("taxonomy:", name, "→", taxa[str(key)]["name"], flush=True)
    # Genus-level vernacular names must not be forced into one species merely
    # because a species record happens to carry the same broad common name.
    genus_cache = {}
    for record in taxa.values():
        if record["genus"] not in {"Mentha", "Salix", "Plantago"}:
            continue
        raw, _ = client.json(record["provenance"]["url"])
        genus_key = raw.get("genusKey")
        if genus_key and genus_key not in genus_cache:
            values, metadata = client.json(f"https://api.gbif.org/v1/species/{genus_key}/vernacularNames?limit=200")
            genus_cache[genus_key] = [{"name": row["vernacularName"], "kind": "GENUS_VERNACULAR", "genus_id": f"gbif:{genus_key}", "url": metadata["url"]} for row in values.get("results",[]) if row.get("language") in ("eng","en") and row.get("vernacularName")]
        if genus_key:
            record["aliases"].extend(genus_cache.get(genus_key,[]))
    write_json(DATA / "taxa.json", list(taxa.values()))
    return list(datasets.values())


def literature(client):
    papers = {}
    for query in QUERIES:
        params = {"query": f"{query} AND OPEN_ACCESS:Y", "format": "json", "resultType": "core", "pageSize": 40}
        data, meta = client.json("https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urlencode(params))
        for row in data.get("resultList", {}).get("result", []):
            licence = row.get("license", "").lower().replace("_", " ").strip()
            # CC BY without NC, ND, SA. A bare open-access flag is never sufficient.
            if not (licence in ("cc by", "cc0", "cc-by") or re.fullmatch(r"cc by [1-4](\.0)?", licence)):
                continue
            abstract = BeautifulSoup(row.get("abstractText", ""), "html.parser").get_text(" ", strip=True)
            if not abstract or not row.get("pmcid"):
                continue
            papers[row["pmcid"]] = {"id": row["pmcid"], "pmid": row.get("pmid"), "doi": row.get("doi"), "title": BeautifulSoup(row["title"], "html.parser").get_text(" ", strip=True), "original_title": row["title"], "abstract": abstract, "year": row.get("pubYear"), "authors": row.get("authorString"), "publication_types": row.get("pubTypeList", {}).get("pubType", []), "licence": row["license"], "source_id": "europe_pmc", "url": f"https://europepmc.org/articles/{row['pmcid']}", "provenance": meta, "query": query, "retracted": row.get("isRetracted", "N") == "Y"}
        print("literature:", query, "approved total", len(papers), flush=True)
    if len(papers) < 8:
        raise ValueError(f"Only {len(papers)} appropriately licensed abstracts; inspect licence metadata")
    write_json(DATA / "papers.json", list(papers.values()))


def chemistry(client):
    records = []
    for name in ["apigenin", "salicin", "hypericin", "parthenolide", "menthol", "valerenic acid"]:
        data, meta = client.json("https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/" + quote(name) + "/property/MolecularFormula,CanonicalSMILES/JSON")
        props = data["PropertyTable"]["Properties"][0]
        records.append({"name": name, "cid": props["CID"], "molecular_formula": props.get("MolecularFormula"), "url": f"https://pubchem.ncbi.nlm.nih.gov/compound/{props['CID']}", "licence": "PUBLIC_IDENTIFIER_METADATA; PubChem source terms apply", "provenance": meta})
    # Identifier metadata only. No unsourced plant–compound edge is created here.
    write_json(DATA / "compounds.json", records)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--only", choices=["history", "taxonomy", "literature", "chemistry", "all"], default="all")
    args = parser.parse_args()
    client = ScientificClient(offline=args.offline)
    manifest_path = DATA / "acquisition.json"
    from src.common import read_json
    updates = {}
    if args.only in ("all", "history"):
        updates["historical"] = historical(client)
    if args.only in ("all", "taxonomy"):
        updates["taxonomy_datasets"] = taxonomy(client)
    if args.only in ("all", "literature"):
        literature(client)
    if args.only in ("all", "chemistry"):
        chemistry(client)
    manifest = read_json(manifest_path) if manifest_path.exists() else {"sources": []}
    manifest.update(updates)
    manifest.update({"updated_at": now(), "client_stats": client.stats})
    manifest["files"] = {p.name: {"sha256": digest(p.read_bytes()), "bytes": p.stat().st_size} for p in DATA.glob("*.json") if p.name != "acquisition.json"}
    write_json(manifest_path, manifest)


if __name__ == "__main__":
    main()
