"""Publish current product counts from reports; never copy blind figures over reruns."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.common import ROOT, now, read_json


def main():
    corpus = read_json(ROOT / 'reports/corpus_mining.json')
    product = read_json(ROOT / 'reports/product_evaluation.json')
    duke = read_json(ROOT / 'reports/independent_records.json')
    ema = read_json(ROOT / 'reports/regulator_agreement.json')
    known = read_json(ROOT / 'reports/known_answers.json')
    evidence = read_json(ROOT / 'reports/evidence_map.json')
    lines = ['# Current product measurements', '', 'Generated from the named reports at ' + now() + '.', '',
             'Scope: the live research product. Demo, video, slides, public-viewer deployment and repository logistics do not contribute to a product score. Counts describe coverage, not clinical validation. Reruns after repairs are development figures.', '',
             '| Product coverage | Current |', '|---|---:|',
             f"| Historical chapters | {product['coverage']['chapters']['total']} |",
             f"| Chapters with a plant candidate | {product['coverage']['chapters']['subject_resolved']} |",
             f"| Extracted statements | {len(corpus['records'])} |"]
    for role, count in corpus['roles'].items():
        lines.append(f'| {role} | {count} |')
    lines += [f"| Literature records (abstract coverage varies by installation) | {product['coverage']['papers_in_snapshot']} |",
              f"| Research-map pairs / plants / leads | {evidence['totals']['pairs']} / {evidence['totals']['plants']} / {evidence['totals']['leads']} |", '',
              '| Verification | Current development figure | Source |', '|---|---|---|']
    for stem,label in [('product_polish','Repair panel'),('product_polish_holdout','Final text panel')]:
        d = read_json(ROOT / f'reports/{stem}.json')
        first,current = d['first_run'],d['current']
        lines.append(f"| {label} | {current['passed']}/{current['total']} complete cases; first run preserved: {first['passed']}/{first['total']} | [report](../reports/{stem}.json) |")
    robustness_path=ROOT/'reports/product_robustness_development.json'
    if robustness_path.exists():
        robustness=read_json(robustness_path)
        first=read_json(ROOT/'reports/product_robustness_first_run.json')
        lines.append(f"| Sealed robustness mechanisms | {robustness['passed']}/{robustness['total']} development cases; first raw score {first['passed']}/{first['total']} (one span-boundary scoring correction disclosed) | [development](../reports/product_robustness_development.json), [first run](../reports/product_robustness_first_run.json) |")
    place_path=ROOT/'reports/place_name_senses_development.json'
    if place_path.exists():
        place=read_json(place_path)
        first=read_json(ROOT/'reports/place_name_senses_first_run.json')
        lines.append(f"| Geographic versus botanical roles | {place['passed']}/{place['total']} development cases; first run {first['passed']}/{first['total']}; unknown local names remain unidentified | [development](../reports/place_name_senses_development.json), [first run](../reports/place_name_senses_first_run.json) |")
    for suffix in ('','_round9','_round10'):
        stem='free_text_blind'+suffix
        d=read_json(ROOT/f'reports/{stem}.json')
        v=d['current']
        lines.append(f"| Free text {suffix.removeprefix('_') or 'round8'} | Leading plants {v['names_leading'][0]}/{v['names_leading'][1]}; uses {v['uses'][0]}/{v['uses'][1]}; extra leading names {len(v['other_leading_names'])} | [report](../reports/{stem}.json) |")
    t=product['identity_transfer']['with_historical_lexicon']
    lines += [f"| Author-asserted identity references | Top-1 {100*t['top1_of_all']:.1f}%; genus {100*t['genus_top1_of_all']:.1f}%; n={t['records']} | [report](../reports/product_evaluation.json) |",
              f"| Duke database concordance (also a ranking input; not held out) | {100*duke['agreement_read_as_use']:.1f}% vs {100*duke['agreement_shuffled_mean']:.1f}% shuffled; {duke['pairs_read_as_use']} map pairs; p={duke['permutation_p']} | [report](../reports/independent_records.json) |",
              f"| EMA regulatory classes | AUC {ema['auc']}; 95% interval {ema['auc_95_interval']}; n={ema['pairs']} | [report](../reports/regulator_agreement.json) |"]
    if 'blind_cochrane' in known:
        c=known['blind_cochrane']
        lines.append(f"| Cochrane review hidden, rerun | Human study found {100*c['found_human_study']:.1f}%; compatible {100*c['compatible']:.1f}%; exact {100*c['exact']:.1f}%; opposite {100*c['opposite']:.1f}%; n={c['pairs']} | [report](../reports/known_answers.json) |")
    audit_path=ROOT/'reports/map_provenance_audit.json'
    if audit_path.exists():
        a=read_json(audit_path)
        lines.append(f"| Map source audit | {a['statement_topic_plant_links']} exact source links; {a['eligible_links']} eligible and {a['uncertain_links_with_no_priority_weight']} uncertain, unweighted; all anchors and priority calculations checked | [report](../reports/map_provenance_audit.json) |")
    foresight=read_json(ROOT/'reports/lead_foresight.json')['cutoffs']['2010']
    f=foresight['benefit_reported_after']
    lines.append(f"| Source-only retrospective time split v2, 2010 cutoff (n={foresight['eligible_pairs']}) | AUC {f['auc_history_score']} vs retrieved-publication-only {f['auc_prior_publications_only']}; within publication bands {f['auc_history_within_publication_bands']}, p={f['permutation_p_within_bands']} | [report](../reports/lead_foresight.json) |")
    final_panel=read_json(ROOT/'reports/product_polish_holdout.json')['current']
    final_note = ('The original Hore-hound first-answer failure was corrected by source-first identity ordering; alternative identities remain visible and the original first run is unchanged.' if final_panel['passed']==final_panel['total'] else 'The remaining Hore-hound first-answer failure is retained; alternative historical identities remain visible.')
    lines += ['', 'Original first-run figures remain in each report or in [the pre-repair archive](../reports/review_baseline_2026-11-04/SHA256.json). The first Cochrane panel found human studies for 86%, compatible readings for 79%, exact readings for 32%, and opposite readings for 4% of 28 questions. EMA first-run AUC was 0.599. The exploratory temporal first run was 0.659; its numbers remain unchanged, but its protocol is now explicitly superseded, not validated as an as-of forecast.', '',
              'Temporal protocol v2 counts only attributable statements in books dated before the cutoff, checks all retrieved human studies instead of the six-card display excerpt, and excludes undated-human pairs. Undated Duke, relative-species and toxicity inputs do not enter the temporal score. The earlier protocol omitted these safeguards. Its original output remains in reports/temporal_protocol_review_2026-11-05/before_source_only.json. No retrieved earlier study does not prove that a use was never tested; this is retrospective development analysis, not prospective validation.', '',
              'The final text panel is AI-authored, dominated by short European-language herbal phrases and includes six negative prose cases; it is not expert gold or an estimate for arbitrary manuscripts. '+final_note+' Older free-text scoring checks use presence at passage level and are less strict than the new same-mention scoring.', '',
              'Interpretation: more conservative species screening can reduce apparent human-study coverage and regulatory AUC. Neither a regulatory traditional-use class nor a missing paper is proof of no benefit. Study direction remains an automated reading aid; species, preparation, dose, endpoint and comparator still require inspection.', '',
              'The current map and Duke agreement use statement-linked plant subjects. Shared or uncertain subjects do not contribute to lead priority or the Duke use-agreement cohort. This changes the evaluated population; the new agreement rate cannot be interpreted as an accuracy gain over the previous chapter-wide pairing. The temporal protocol and cohort have also changed; new and superseded AUCs are not an accuracy-improvement comparison. The current source-only score does not outperform retrieved prior publication volume.', '',
              'Duke names and recorded uses also inform candidate ranking. Duke agreement is therefore conditional concordance with an externally compiled database, not held-out validation. Its cohort is pinned to the displayed map and its hash, rather than independently selecting leading candidates again.', '',
              'Research-summary policy: identical DOI/PMID records count once; combination studies do not decide an isolated-plant summary. Conflicting or uncertain current reviews remain mixed, with the source records shown under Why this summary? and retained in exports. See [source-attribution upgrade](product_quality_upgrade_2026-11-05.md).', '',
              'Sources: [product coverage](../reports/product_evaluation.json), [library](../reports/corpus_mining.json), [map](../reports/evidence_map.json).']
    (ROOT/'docs/current_product_metrics.md').write_text('\n'.join(lines)+'\n',encoding='utf8')


if __name__ == '__main__':
    main()
