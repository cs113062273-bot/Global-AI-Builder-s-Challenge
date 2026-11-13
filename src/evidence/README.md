# evidence

classify.py implements metadata/rule study design, source-span PICO cues, population checks, conservative abstract relations, citation guards and potential-conflict grouping. model.py trains a real TF-IDF logistic study-design model from publication-type silver labels. calibration.py uses disjoint calibration data. direction.py is a separate externally human-labelled clinical-direction baseline, not clinical validation of the product.

Working orchestration: `src/pipeline.py`. See `tests_py/` and `reports/verification.json` for actual checks.
