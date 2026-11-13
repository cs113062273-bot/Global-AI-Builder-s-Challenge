"""Record congeners outside the snapshot that share an English vernacular name.

Pre-registered rule (written before any effect on the Fernie transfer set was measured):
a snapshot vernacular alias is OPEN_WORLD when another ACCEPTED species of the same
genus, absent from the snapshot, carries an English vernacular equal to the alias or
ending with it as a whole phrase ("thyme" -> "creeping thyme"), and that species has
at least MIN_REGION_RECORDS GBIF occurrence records in the source region. Both bundled
historical sources are English (London 1850; Bristol 1897), so the region is GB.

This is a data-derived name-collision signal from GBIF. It does not identify the
historical referent; it only blocks a single-candidate presentation.
"""
from __future__ import annotations

import sys
from pathlib import Path
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import DATA, digest, now, read_json, write_json
from src.ingestion.client import ScientificClient
from src.nlp.extract import normalize

REGION = "GB"
MIN_REGION_RECORDS = 100
BACKBONE = "d7dddbf4-2cf0-4f39-9b2a-bb099caae36c"


def main():
    client = ScientificClient()
    taxa = read_json(DATA / "taxa.json")
    snapshot_keys = {int(t["id"].split(":")[1]) for t in taxa}
    occurrence_cache = {}
    aliases = {}
    for taxon in taxa:
        key = int(taxon["id"].split(":")[1])
        record, _ = client.json(f"https://api.gbif.org/v1/species/{key}")
        genus_key = record.get("genusKey")
        for alias in {normalize(a["name"]) for a in taxon["aliases"] if a["kind"] == "VERNACULAR" and len(normalize(a["name"])) >= 4}:
            params = {"q": alias, "qField": "VERNACULAR", "datasetKey": BACKBONE, "highertaxonKey": genus_key, "status": "ACCEPTED", "rank": "SPECIES", "limit": 100}
            data, meta = client.json("https://api.gbif.org/v1/species/search?" + urlencode(params))
            congeners = []
            for row in data.get("results", []):
                if row.get("key") in snapshot_keys or row.get("genus") != taxon["genus"]:
                    continue
                names = [v.get("vernacularName", "") for v in row.get("vernacularNames", []) if v.get("language") in ("eng", "en", None)]
                shared = [n for n in names if normalize(n) == alias or normalize(n).endswith(" " + alias)]
                if not shared:
                    continue
                if row["key"] not in occurrence_cache:
                    occ, occ_meta = client.json("https://api.gbif.org/v1/occurrence/search?" + urlencode({"taxonKey": row["key"], "country": REGION, "limit": 0}))
                    occurrence_cache[row["key"]] = {"count": occ.get("count", 0), "url": occ_meta["url"], "retrieved_at": occ_meta["retrieved_at"]}
                congeners.append({"gbif_key": row["key"], "name": row.get("canonicalName"), "shared_vernacular": sorted(set(shared))[:3], "region_records": occurrence_cache[row["key"]]["count"], "region_records_url": occurrence_cache[row["key"]]["url"]})
            in_region = [c for c in congeners if c["region_records"] >= MIN_REGION_RECORDS]
            aliases.setdefault(taxon["id"], {})[alias] = {"congeners_sharing_name": len(congeners), "congeners_in_region": sorted(in_region, key=lambda c: -c["region_records"])[:8], "search_url": meta["url"], "retrieved_at": meta["retrieved_at"]}
            if in_region:
                print(f"{taxon['name']:24} '{alias}': {len(in_region)} regional congeners, e.g. {[c['name'] for c in in_region[:3]]}", flush=True)
    value = {"created_at": now(), "rule": {"region": REGION, "min_region_records": MIN_REGION_RECORDS, "match": "English vernacular equal to the alias or ending with it as a whole phrase", "scope": "ACCEPTED species in the same genus, absent from the snapshot", "backbone_dataset": BACKBONE}, "interpretation": "Name-collision signal only. GBIF occurrence counts include casual and cultivated records; they are not historical distributions.", "taxa_sha256": digest((DATA / "taxa.json").read_bytes()), "aliases": aliases}
    write_json(DATA / "vernacular_congeners.json", value)
    manifest = read_json(DATA / "acquisition.json")
    manifest["files"]["vernacular_congeners.json"] = {"sha256": digest((DATA / "vernacular_congeners.json").read_bytes()), "bytes": (DATA / "vernacular_congeners.json").stat().st_size}
    write_json(DATA / "acquisition.json", manifest)
    print("aliases checked:", sum(len(v) for v in aliases.values()), "open-world aliases:", sum(bool(x["congeners_in_region"]) for v in aliases.values() for x in v.values()))


if __name__ == "__main__":
    main()
