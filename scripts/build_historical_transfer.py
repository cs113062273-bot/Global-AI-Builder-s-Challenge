"""Build the frozen second-source historical identity reference set (Fernie 1897).

Labels are SOURCE_ASSERTED_REFERENCE: the historical author's own binomial for a
section subject, mapped to a modern accepted GBIF usage. They are not expert gold:
the author may use a nineteenth-century concept or the wrong binomial, and the
first parenthetical binomial can name a comparison plant. Every record keeps the
supporting span so this can be audited.

The query is the section heading only. The resolver never sees the binomial, and its
aliases come from GBIF vernacular names, not from this book.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bs4 import BeautifulSoup
from src.common import ROOT, DATA, digest, now, read_json, write_json
from src.ingestion.client import ScientificClient

SOURCE_URL = "https://www.gutenberg.org/cache/epub/19352/pg19352-images.html"
OUT = ROOT / "benchmark" / "historical_transfer"
RULE_VERSION = "fernie-heading-binomial-0.1"
OPENING_CHARS = 600
# Parenthetical Latin binomial or genus written by the author, e.g. "( Digitalis purpurea )".
BINOMIAL = re.compile(r"\(\s*([A-Z][a-z]{2,})(?:\s+([A-Za-z][a-z]{2,}))?\s*\)")
FAMILY_LIKE = re.compile(r"(?:aceae|aceoe|acecoe|eae|eoe|oe)$")
NOT_SUBJECT = {"Gerard", "Linnaeus", "Dioscorides", "Pliny", "Galen", "Culpeper", "Parkinson"}


def heading_query(title):
    title = re.sub(r"\[\d+\]", " ", title)
    title = re.split(r"—|\(|,", title)[0]
    return " ".join(title.replace(".", " ").split())


def sections(html):
    soup = BeautifulSoup(html, "html.parser")
    for element in soup(["script", "style"]):
        element.decompose()
    for index, heading in enumerate(soup.find_all("h3")):
        title = " ".join(heading.get_text(" ", strip=True).split())
        parts = []
        for sibling in heading.next_elements:
            if getattr(sibling, "name", None) in ("h2", "h3"):
                break
            if getattr(sibling, "name", None) == "p":
                parts.append(" ".join(sibling.get_text(" ", strip=True).split()))
        yield {"index": index, "title": title, "anchor": heading.get("id"), "body": "\n\n".join(parts)}


def refuse_overwrite(out, *names):
    """The committed set is frozen: a rebuild is a new version in a new directory, never an edit."""
    existing = [str((out / n).relative_to(ROOT)) for n in names if (out / n).exists()]
    if existing:
        raise SystemExit(f"Refusing to overwrite frozen files {existing}. Write a new version with --out benchmark/historical_transfer_<version>; earlier results stay archived.")


def main(out, offline):
    refuse_overwrite(out, "FREEZE.json", "fernie_reference.json")
    client = ScientificClient(offline=offline)
    html, meta = client.get(SOURCE_URL, max_bytes=3_000_000)
    if "END OF THE PROJECT GUTENBERG EBOOK" not in html:
        raise ValueError("Fernie HTML is truncated; do not build a reference set from an incomplete source")
    snapshot_ids = {t["id"] for t in read_json(DATA / "taxa.json")}
    records, excluded = [], []
    for section in sections(html):
        query = heading_query(section["title"])
        if not query or query.upper() in {"INTRODUCTION", "INDEX", "PREFACE", "CONTENTS"} or len(section["body"]) < 200:
            excluded.append({"title": section["title"], "reason": "NOT_A_PLANT_SECTION_OR_TOO_SHORT"})
            continue
        opening = section["body"][:OPENING_CHARS]
        match = next((m for m in BINOMIAL.finditer(opening) if m[1] not in NOT_SUBJECT and not FAMILY_LIKE.search(m[1].lower())), None)
        if not match:
            excluded.append({"title": section["title"], "query": query, "reason": "NO_AUTHOR_BINOMIAL_IN_OPENING"})
            continue
        author_name = match[1] + (" " + match[2].lower() if match[2] else "")
        gbif, gbif_meta = client.json("https://api.gbif.org/v1/species/match?" + urlencode({"name": author_name, "kingdom": "Plantae", "verbose": "false"}))
        rank = gbif.get("rank")
        if gbif.get("matchType") in (None, "NONE") or gbif.get("kingdom") != "Plantae":
            excluded.append({"title": section["title"], "query": query, "author_name": author_name, "reason": "AUTHOR_NAME_NOT_MATCHED_IN_GBIF"})
            continue
        if rank == "SPECIES" and gbif.get("speciesKey"):
            reference_rank, reference_id = "SPECIES", f"gbif:{gbif['speciesKey']}"
        elif gbif.get("genusKey") and rank in ("GENUS", "SPECIES", "SUBSPECIES", "VARIETY", "FORM"):
            reference_rank, reference_id = "GENUS", f"gbif:{gbif['genusKey']}"
        else:
            excluded.append({"title": section["title"], "query": query, "author_name": author_name, "reason": f"REFERENCE_RANK_{rank}_NOT_USABLE"})
            continue
        start = match.start()
        records.append({
            "id": f"fernie-{section['index']}",
            "query": query,
            "heading": section["title"],
            "anchor": section["anchor"],
            "author_name": author_name,
            "support": opening[max(0, start - 160):match.end() + 40],
            "support_offset_in_section": start,
            "reference_rank": reference_rank,
            "reference_taxon_id": reference_id,
            "reference_name": gbif.get("species") if reference_rank == "SPECIES" else gbif.get("genus"),
            "reference_genus": gbif.get("genus"),
            "gbif_match": {k: gbif.get(k) for k in ("usageKey", "acceptedUsageKey", "scientificName", "status", "matchType", "confidence", "rank", "speciesKey", "genusKey", "family")},
            "gbif_match_url": gbif_meta["url"],
            "in_snapshot": reference_id in snapshot_ids,
            "label_flags": (["AUTHOR_NAME_FUZZY_MATCHED"] if gbif.get("matchType") == "FUZZY" else []) + (["AUTHOR_NAME_IS_MODERN_SYNONYM"] if gbif.get("status") == "SYNONYM" else []),
            "tier": "SOURCE_ASSERTED_REFERENCE",
        })
        print(f"{query:28} -> {author_name:28} -> {records[-1]['reference_name']} ({reference_rank}, {gbif.get('matchType')}) in_snapshot={records[-1]['in_snapshot']}", flush=True)
    value = {
        "created_at": now(),
        "rule_version": RULE_VERSION,
        "tier": "SOURCE_ASSERTED_REFERENCE",
        "not": "Not expert gold. Not a validated historical referent. The query is the section heading only.",
        "source": {"id": "fernie-19352", "title": "Herbal Simples Approved for Modern Uses of Cure, William Thomas Fernie, 2nd ed. (Bristol: John Wright, 1897); Project Gutenberg ebook 19352", "url": "https://www.gutenberg.org/ebooks/19352", "licence": "PUBLIC_DOMAIN_HISTORICAL_TEXT", "terms": "https://www.gutenberg.org/policy/license.html", **meta},
        "construction": {"heading_query": "Section heading text before an em dash, comma or parenthesis; page markers removed", "label": f"First author-written parenthetical Latin name within the first {OPENING_CHARS} characters of the section, excluding family-like names and cited authorities", "modernization": "GBIF backbone species/match (kingdom Plantae); synonym usages resolve to the accepted species key", "snapshot": "data/demo/taxa.json at build time"},
        "records": records,
        "excluded": excluded,
    }
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / "fernie_reference.json", value)
    reference_path = (out / "fernie_reference.json").relative_to(ROOT).as_posix()
    # Same layout benchmark/historical_transfer.py verifies. Add the AI audit file's hash to
    # "files" before any resolver output is computed on the new version.
    freeze = {"frozen_at": now(), "files": {reference_path: digest((out / "fernie_reference.json").read_bytes())}, "records": len(records), "in_snapshot": sum(r["in_snapshot"] for r in records), "rule_version": RULE_VERSION, "taxa_snapshot_sha256": digest((DATA / "taxa.json").read_bytes()), "evaluated_before_freeze": False, "policy": "Do not edit labels after evaluation. A changed rule needs a new version and a new frozen file; prior results stay archived."}
    write_json(out / "FREEZE.json", freeze)
    print({k: freeze[k] for k in ("records", "in_snapshot", "files")}, "excluded", len(excluded))


def record_gbif_baseline(out):
    """Record GBIF backbone vernacular search once, so the open-world baseline reruns offline."""
    from src.nlp.extract import normalize
    refuse_overwrite(out, "gbif_vernacular_baseline.json")
    reference = read_json(out / "fernie_reference.json")
    client = ScientificClient()
    responses = {}
    for record in reference["records"]:
        params = {"q": record["query"].lower(), "qField": "VERNACULAR", "datasetKey": "d7dddbf4-2cf0-4f39-9b2a-bb099caae36c", "highertaxonKey": 6, "status": "ACCEPTED", "rank": "SPECIES", "limit": 50}
        data, meta = client.json("https://api.gbif.org/v1/species/search?" + urlencode(params))
        wanted = {normalize(record["query"]), normalize(record["query"]).rstrip("s")}
        exact = next((r for r in data.get("results", []) if any(v.get("language") in ("eng", "en", None) and normalize(v.get("vernacularName", "")) in wanted for v in r.get("vernacularNames", []))), None)
        responses[record["id"]] = {"query": record["query"], "count": data.get("count"), "top_result": (data.get("results") or [{}])[0].get("canonicalName"), "exact_vernacular_species": {k: exact.get(k) for k in ("key", "canonicalName", "genus", "family")} if exact else None, "url": meta["url"], "retrieved_at": meta["retrieved_at"]}
        print(record["query"], "->", responses[record["id"]]["exact_vernacular_species"], flush=True)
    write_json(out / "gbif_vernacular_baseline.json", {"created_at": now(), "service": "GBIF species search, backbone dataset, qField=VERNACULAR, kingdom Plantae, ACCEPTED species", "selection": "First result with an English (or unlabelled) vernacular equal to the heading after normalization, or its singular", "responses": responses})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true", help="Use the local acquisition cache only")
    parser.add_argument("--gbif-baseline", action="store_true", help="Record the GBIF vernacular-search baseline for an existing reference set")
    parser.add_argument("--out", default=str(OUT.relative_to(ROOT)), help="Output directory, relative to the repository; must not already hold a frozen set")
    args = parser.parse_args()
    out = (ROOT / args.out).resolve()
    record_gbif_baseline(out) if args.gbif_baseline else main(out, args.offline)
