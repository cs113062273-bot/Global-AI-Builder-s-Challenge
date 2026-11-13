"""Second-source historical identity transfer evaluation (Fernie 1897, frozen).

The query is a section heading. The reference is the author's own Latin name,
modernized through GBIF. Outcomes separate correct identification, hedged output
that still contains the reference, correct abstention and false certainty. This is a
source-asserted reference, not expert gold; see benchmark/historical_transfer/.
"""
from __future__ import annotations

from collections import Counter

import numpy as np

from src.common import ROOT, digest, read_json

BASE = ROOT / "benchmark" / "historical_transfer"
OUTCOMES = ["CORRECT_SINGLE", "CORRECT_IN_HEDGED_SET", "WRONG_SINGLE", "WRONG_HEDGED_SET", "CORRECT_ABSTAIN", "FALSE_CERTAINTY", "HEDGED_OUT_OF_SNAPSHOT", "MISSED_IN_SNAPSHOT"]


def verify_freeze(base=BASE):
    freeze = read_json(base / "FREEZE.json")
    for path, expected in freeze["files"].items():
        if digest((ROOT / path).read_bytes()) != expected:
            raise ValueError(f"Frozen historical transfer file changed after freeze: {path}")
    return freeze


def load_frozen(base=BASE):
    freeze = verify_freeze(base)
    reference = read_json(base / "fernie_reference.json")
    audit = read_json(base / "fernie_ai_audit.json")
    return freeze, reference, audit


def matches(candidate, record, taxmap):
    if record["reference_rank"] == "SPECIES":
        return candidate["taxon_id"] == record["reference_taxon_id"]
    return taxmap[candidate["taxon_id"]]["genus"] == record["reference_genus"]


def committed(resolution):
    """A single named taxon shown without an explicit hedge."""
    return len(resolution["candidates"]) == 1 and resolution["status"] in ("RESOLVED_MODERN_NAME", "PROVISIONAL")


def outcome(resolution, record, taxa):
    taxmap = {t["id"]: t for t in taxa}
    if record["reference_rank"] == "SPECIES":
        in_snapshot = record["reference_taxon_id"] in taxmap
    else:
        in_snapshot = any(t["genus"] == record["reference_genus"] for t in taxa)
    candidates = resolution["candidates"]
    hit = any(matches(c, record, taxmap) for c in candidates)
    if not candidates:
        return in_snapshot, "MISSED_IN_SNAPSHOT" if in_snapshot else "CORRECT_ABSTAIN"
    single = committed(resolution)
    if in_snapshot:
        if hit:
            return in_snapshot, "CORRECT_SINGLE" if single else "CORRECT_IN_HEDGED_SET"
        return in_snapshot, "WRONG_SINGLE" if single else "WRONG_HEDGED_SET"
    return in_snapshot, "FALSE_CERTAINTY" if single else "HEDGED_OUT_OF_SNAPSHOT"


def wilson(k, n):
    if not n:
        return None
    z = 1.96
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return {"low": round(float(centre - half), 3), "high": round(float(centre + half), 3), "method": "Wilson 95%"}


def summarize(rows):
    counts = Counter(r["outcome"] for r in rows)
    n = len(rows)
    in_snap = [r for r in rows if r["in_snapshot"]]
    out_snap = [r for r in rows if not r["in_snapshot"]]
    singles = [r for r in rows if r["outcome"] in ("CORRECT_SINGLE", "WRONG_SINGLE", "FALSE_CERTAINTY")]
    false_single = sum(r["outcome"] in ("WRONG_SINGLE", "FALSE_CERTAINTY") for r in singles)
    abstain_ok = counts["CORRECT_ABSTAIN"]
    recall_hits = counts["CORRECT_SINGLE"] + counts["CORRECT_IN_HEDGED_SET"]
    return {
        "n": n,
        "in_snapshot_n": len(in_snap),
        "out_of_snapshot_n": len(out_snap),
        "outcomes": {k: counts.get(k, 0) for k in OUTCOMES},
        "candidate_set_recall_in_snapshot": round(recall_hits / len(in_snap), 3) if in_snap else None,
        "candidate_set_recall_ci95": wilson(recall_hits, len(in_snap)),
        "correct_abstention_out_of_snapshot": round(abstain_ok / len(out_snap), 3) if out_snap else None,
        "correct_abstention_ci95": wilson(abstain_ok, len(out_snap)),
        "single_candidate_outputs": len(singles),
        "false_certainty_among_single_outputs": round(false_single / len(singles), 3) if singles else None,
        "false_certainty_ci95": wilson(false_single, len(singles)),
        "false_certainty_count": false_single,
        "out_of_snapshot_reference_named_in_open_world_list": sum(r.get("reference_in_open_world_list", False) for r in out_snap),
        "coverage": round(sum(r["outcome"] not in ("CORRECT_ABSTAIN", "MISSED_IN_SNAPSHOT") for r in rows) / n, 3) if n else None,
    }


def evaluate(resolver_factory, taxa, methods=("exact", "fuzzy", "full")):
    freeze, reference, audit = load_frozen()
    verdicts = audit["verdicts"]
    records = reference["records"]
    taxmap = {t["id"]: t for t in taxa}
    results, predictions = {}, []
    for label, resolve in resolver_factory(methods):
        rows = []
        for record in records:
            resolution = resolve(record["query"])
            in_snapshot, value = outcome(resolution, record, taxa)
            verdict = verdicts.get(record["id"], {}).get("verdict", audit["default_verdict"])
            row = {"task": "historical_transfer_identity", "method": label, "id": record["id"], "query": record["query"], "reference": record["reference_name"], "reference_rank": record["reference_rank"], "in_snapshot": in_snapshot, "status": resolution["status"], "predicted": [c["taxon_id"] for c in resolution["candidates"]], "predicted_names": [taxmap.get(c["taxon_id"], {}).get("name", c["taxon_id"]) for c in resolution["candidates"]], "flags": sorted({f for c in resolution["candidates"] for f in c.get("reasons", []) if f.startswith(("OPEN_WORLD", "OUT_OF_SNAPSHOT"))}), "open_world_names": [a["name"] for a in resolution.get("open_world_alternatives", [])], "reference_in_open_world_list": any(f"gbif:{a['gbif_key']}" == record["reference_taxon_id"] for a in resolution.get("open_world_alternatives", [])), "outcome": value, "ai_audit": verdict, "tier": "SOURCE_ASSERTED_REFERENCE"}
            rows.append(row)
            predictions.append(row)
        primary = [r for r in rows if r["ai_audit"] == "SUBJECT"]
        results[label] = {"primary_ai_audited_subject": summarize(primary), "all_records": summarize(rows)}
    return {"status": "RUN", "tier": "SOURCE_ASSERTED_REFERENCE", "source": reference["source"]["title"], "source_url": reference["source"]["url"], "rule_version": reference["rule_version"], "frozen_at": freeze["frozen_at"], "frozen_sha256": freeze["files"], "label_scope": "The author's own binomial for a section heading, modernized through GBIF. Not expert gold or a validated historical referent; AI audit verdicts are not human review.", "query_scope": "Section heading only; the resolver never sees the binomial", "results": results}, predictions


def resolver_factory(taxa, congeners=None):
    from src.taxonomy import Resolver
    resolver = Resolver(taxa)

    def factory(methods):
        for method in methods:
            yield f"resolver_{method}" + ("_closed_world" if method == "full" and congeners else ""), (lambda q, m=method: resolver.resolve(q, method=m))
        if congeners:
            open_world = Resolver(taxa, congeners)
            yield "resolver_full_open_world_check", (lambda q: open_world.resolve(q, method="full"))
    return factory


def run(taxa, congeners=None):
    recorded_path = BASE / "gbif_vernacular_baseline.json"
    recorded = read_json(recorded_path)["responses"] if recorded_path.exists() else {}
    metrics, predictions = evaluate(resolver_factory(taxa, congeners), taxa)
    # The public-service baseline is open-world: its candidates are not restricted to the
    # snapshot, so genus matching uses the recorded GBIF genus rather than local taxa.
    if recorded:
        _, reference, audit = load_frozen()
        rows = []
        for record in reference["records"]:
            hit = recorded.get(record["id"], {}).get("exact_vernacular_species")
            verdict = audit["verdicts"].get(record["id"], {}).get("verdict", audit["default_verdict"])
            if not hit:
                value = "NO_ANSWER"
            elif record["reference_rank"] == "SPECIES":
                value = "CORRECT" if f"gbif:{hit['key']}" == record["reference_taxon_id"] else "WRONG"
            else:
                value = "CORRECT" if hit.get("genus") == record["reference_genus"] else "WRONG"
            rows.append({"id": record["id"], "query": record["query"], "outcome": value, "ai_audit": verdict, "answer": hit.get("canonicalName") if hit else None, "reference": record["reference_name"]})
        primary = [r for r in rows if r["ai_audit"] == "SUBJECT"]
        c = Counter(r["outcome"] for r in primary)
        answered = c["CORRECT"] + c["WRONG"]
        metrics["open_world_gbif_baseline"] = {"n": len(primary), "outcomes": dict(c), "accuracy_when_answered": round(c["CORRECT"] / answered, 3) if answered else None, "accuracy_when_answered_ci95": wilson(c["CORRECT"], answered), "answer_rate": round(answered / len(primary), 3) if primary else None, "wrong_answers": c["WRONG"], "rows": rows, "scope": "GBIF backbone vernacular search recorded once; first ACCEPTED species whose English vernacular equals the heading. Open-world: it can name taxa outside the local snapshot. The local resolver can only abstain on those."}
    return metrics, predictions
