import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, DATA, now, read_json, write_json
from src.evidence.model import StudyModel


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--demos", action="store_true")
    args = parser.parse_args()
    papers = read_json(DATA / "papers.json")
    model = StudyModel()
    training = model.fit(papers)
    if model.model is not None:
        model.save(ROOT / ".cache" / "study_model.joblib")
    # Reconstruct the supervised outcome model from its licensed, bundled training
    # corpus. Validation/test data are not needed for installation-time fitting.
    corpus = ROOT / 'benchmark/direction_corpus'
    if (corpus / 'manifest.json').exists() and (ROOT / 'reports/outcome_model.json').exists():
        import joblib
        from src.common import digest
        from src.evidence.outcome_model import make_model, model_input
        manifest = read_json(corpus / 'manifest.json')
        path = corpus / 'train.json'
        if digest(path.read_bytes()) != manifest['splits']['train']['sha256']:
            raise ValueError('Outcome training corpus checksum mismatch')
        rows = read_json(path)
        selected = read_json(ROOT / 'reports/outcome_model.json')['selected_method']
        learned = make_model(float(selected.split('_C')[-1]), characters=selected.startswith('word_char'))
        learned.fit([model_input(r['evidence'], r['outcome'], r['intervention'], r['comparator']) for r in rows], [r['label'] for r in rows])
        joblib.dump(learned, ROOT / '.cache/outcome_model.joblib')
    write_json(ROOT / ".cache" / "runtime_training.json", {"created_at": now(), **training, "warning": "Installation-time training fit, not held-out performance. Original evaluation reports are not overwritten."})
    if args.demos:
        from src.pipeline import Pipeline
        p = Pipeline()
        selected = [x for x in p.passages if any(term in x["title"] for term in ("CAMOM", "FEVERFEW", "VALERIAN"))]
        demos = []
        for passage in selected:
            source = {k:v for k,v in passage.items() if k != "text"}
            result = p.analyze(passage["title"] + "\n\n" + passage["text"], source=source)
            demos.append({"passage_id": passage["id"], "title": passage["title"], "run_id": result["run_id"], "mentions": len(result["mentions"]), "evidence_items": len(result["evidence"]), "identity_states": sorted({r["status"] for r in result["resolutions"]}), "latency_ms": result["performance"]["latency_ms"]})
        write_json(ROOT / "reports" / "demo_rehearsal.json", demos)
    print(training)


if __name__ == "__main__":
    main()
