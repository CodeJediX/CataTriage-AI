# Presentation readiness and remaining validation

## Improvements completed in this source update

- Model results carry a trace with the checkpoint ID, training dataset source, model-card link, input fields used, fields median-imputed, and (for images) a SHA-256 digest of the uploaded file. The UI explains that softmax scores are not calibrated probabilities.
- Class interpretation is withheld when the existing exploratory confidence gate is crossed, when too many structured inputs are missing, or when the simple image brightness/contrast screen flags an upload. Withheld is explicitly not a negative finding. These gates are demo safeguards, not clinically calibrated thresholds.
- The optional text model can select only from precomputed, allow-listed months/slots. Its free-form reasons and clinical advice are discarded. User-facing schedule reasons are generated from recorded doctor assessments and current calendar/capacity facts.
- Surgery planning no longer sends image-model confidence or image class predictions to the text provider. Clinical review checks expose which doctor text field triggered each keyword rule and link to their reference guidance.
- A reproducible report was generated from the frozen prediction files, with per-class measures, multiclass Brier score, top-label ECE, and descriptive accuracy/coverage at several score cutoffs. The new report and graph are linked in the model evidence page.

## New descriptive results

These values use the already-reported historical validation and test splits. They are not fresh validation and were not used to tune the models or select the app's display gates.

| Model / split | N | Accuracy | Macro-F1 | Multiclass Brier | Top-label ECE (10 bins) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Multi-data grading / test | 298 | 56.04% | 56.67% | 0.544 | 0.057 |
| Image-context fusion / test | 40 | 55.00% | 47.93% | 0.613 | 0.173 |

ECE depends on binning and is especially unstable for the 40-image fusion test. At the descriptive 0.65 score cutoff, grading retains 31.9% of test rows at 71.6% accuracy; image fusion retains 27.5% at only 45.5% accuracy. This small historical sample does not support a clinical operating threshold. The UI gates remain explicitly exploratory and cannot establish safety.

Reproduce with `python tools/evaluate_research_calibration.py`. Outputs are in `reports/model_evaluation_v2/`.

## Required before any clinical claim

1. Obtain the required institutional permission for the full CatScreen release, or another properly licensed slit-lamp dataset. Have ophthalmologists label an independent, contemporary cohort using a documented reference standard. Include enough normal and non-cataract examples to measure false reassurance and false positives precisely.
2. Keep participant-level train, validation, and final external test sets disjoint. Freeze model, preprocessing, thresholds, and analysis plan before evaluating the external test. Do not use the current historical test split to tune thresholds.
3. Assess calibration, subgroup performance, image-quality failure modes, and abstention coverage on data that represent the intended population. Report uncertainty intervals and all failures, not only accuracy.
4. Have ophthalmologists review the deterministic keyword rules, edge cases, citations, user-facing wording, and workflow. The current rule checks are not a substitute for that review.
5. Before a live clinical trial, use an approved protocol and evaluate workflow safety, human factors, overrides, and unintended effects. This project has no such evaluation.

## Presentation statement

> CataTriage AI is a competition research prototype. It demonstrates two retrospective models and a human-reviewed workflow. Its small historical test results do not establish clinical accuracy, safe waiting times, or suitability for patient care. External validation and clinician review are still required.

## Reporting references

- CLAIM 2024 medical-imaging reporting checklist: https://doi.org/10.1148/ryai.240300
- TRIPOD+AI prediction-model reporting guidance: https://doi.org/10.1136/bmj-2023-078378
- DECIDE-AI early-stage clinical evaluation guidance: https://doi.org/10.1038/s41591-022-01772-9
