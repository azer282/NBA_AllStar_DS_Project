# Prompt Log

One entry per high-stakes LLM interaction (the brief asks for 4 to 6, at least one per student).
Each entry is written and signed by its author. For every entry we show how the request went
from a bare prompt to a constrained one: the data schema we gave, the leakage boundary, the
statistical assumptions to check, and the fallback if they fail.

## Template

```
### P-XXX
- Date:
- Author:
- Module:
- Goal:
- Iteration 1, bare prompt:
- What came back and why it was not enough:
- Iteration 2, constrained prompt (what we sent, or a faithful summary):
  - Schema given:
  - Leakage boundary:
  - Assumptions to check:
  - Fallback:
- What we kept / changed:
- Linked audit entries: A-XXX
- Signed:
```

## Entries

> Basile's entries (P-001 to P-006) were drafted with the help of the LLM (Claude), from the
> actual conversation history, then read and corrected by Basile. Augustin writes his own
> entries for Modules 1-2.

### P-001
- Date: 2026-11-26
- Author: Basile Chabrel
- Module: 3-4, decision D2 (when we predict)
- Goal: decide which information the model is allowed to see, so that no feature comes from after the All-Star selection.
- Iteration 1, bare prompt: "Predict NBA All-Stars from player stats."
- What came back and why it was not enough: the answer treated the Kaggle season files as ready-made features. Among the options it offered was "use end-of-season stats, it is the simplest". Nothing tied the date of a feature to the date of the label.
- Iteration 2, constrained prompt (faithful summary): "We want to forecast next season's All-Star selection. Selections are announced in late January; the Kaggle files only hold full-season totals. For each option (end-of-season stats, stats up to the All-Star break, previous-season stats), tell us which columns exist at prediction time and what leaks."
  - Schema given: one row per player × season × team; label file `All-Star Selections.csv` keyed on `player_id`, `season`; 487 columns screened in Week 1 (32 leaky, 361 suspect, 94 safe).
  - Leakage boundary: nothing measured after the selection date may enter the features; awards, votes and Hall of Fame columns are banned outright.
  - Assumptions to check: that previous-season stats still carry enough signal; that rookies are a small share of All-Stars.
  - Fallback: if previous-season stats turned out too weak, collect stats up to the All-Star break with `nba_api` (D2 = b).
- What we kept / changed: the main model uses season s−1 only. The end-of-season version is kept, but only to measure how much leakage would inflate the score (notebook 02, section 7).
- Linked audit entries: A-001
- Signed: _(Basile)_

### P-002
- Date: 2026-11-26
- Author: Basile Chabrel
- Module: 4, choice of metrics
- Goal: pick metrics that mean something with about 5 % positives.
- Iteration 1, bare prompt: "What accuracy does the model get at detecting an All-Star?"
- What came back and why it was not enough: the question itself was the trap. Accuracy rewards a model that never predicts an All-Star (about 94 %). The first metric suggested in return, a "top-12 per conference" hit rate, needs a conference column we do not have.
- Iteration 2, constrained prompt (faithful summary): "Positives are 5.8 % of player-seasons and the number of All-Stars per season is fixed (23 to 29). Give metrics with their random baseline, one metric a non-specialist can read, and a way to get confidence intervals when rows of the same season are not independent. Only use columns that exist in these files: [list of Team Summaries / Team Abbrev columns]."
  - Schema given: the column lists of the team tables, the per-season count of All-Stars.
  - Leakage boundary: the decision threshold is chosen on validation, never on test.
  - Assumptions to check: rows of one season are not independent (same voters, fixed number of spots), so a row-level bootstrap would understate uncertainty.
  - Fallback: if a metric needs data we lack, replace it with one we can compute.
- What we kept / changed: PR-AUC as the main metric (random baseline = share of positives), precision / recall / F1 at a validation threshold, Hits@K per season with K = real number of All-Stars, and a bootstrap that resamples whole seasons.
- Linked audit entries: A-002
- Signed: _(Basile)_

### P-003
- Date: 2026-11-27
- Author: Basile Chabrel
- Module: 3, threshold selection and hyperparameter tuning (v0.1)
- Goal: keep the validation scores out-of-sample when we choose the decision threshold after the grid search.
- Iteration 1, bare prompt: "Tune the logistic regression with GridSearchCV."
- What came back and why it was not enough: the prompt says nothing about our PredefinedSplit, nor that the F1 threshold is picked afterwards on the validation scores. Nothing in it guards against GridSearchCV's default `refit=True`, which refits the best model on train + validation and makes those scores in-sample.
- Iteration 2, constrained prompt (faithful summary): "In src/models/automl_v01.py, GridSearchCV uses a PredefinedSplit (train seasons 1981-2010 = -1, validation seasons 2011-2017 = 0). After the search we pick the F1 threshold on the validation scores. With refit=True, is the final model refitted on train + validation? If yes, the validation scores used for the threshold are in-sample: how do we avoid that without changing the split? Keep SelectKBest(mutual_info_classif) inside the Pipeline and use SEED from src/config.py."
  - Schema given: `src/models/automl_v01.py`, PredefinedSplit with train seasons 1981-2010 (-1) and validation seasons 2011-2017 (0).
  - Leakage boundary: the validation scores used for the threshold must come from a model that never saw the validation seasons; the split itself does not change.
  - Assumptions to check: whether `refit=True` refits on train + validation; that every random step (here mutual_info_classif) is seeded.
  - Fallback: if the refit does include validation, switch to `refit=False` and refit the best setting on the train seasons only.
- What we kept / changed: the answer on refit was correct, but the code it generated had two flaws. It left mutual_info_classif without a random_state, so two runs could keep different features (A-003). It also kept the first C grid even though the best value, C = 0.01, was the smallest one tried (A-004). Kept: `refit=False`, then a manual refit of the best setting on the train seasons only, so the validation scores stay out-of-sample for the threshold; `partial(mutual_info_classif, random_state=SEED)`; C grid extended to {0.001, 0.01, 0.1, 1}.
- Linked audit entries: A-003, A-004
- Signed: _(Basile)_

### P-004
- Date: 2026-11-27
- Author: Basile Chabrel
- Module: 3, MLP, algorithm outside the course (Week 3)
- Goal: compare the MLP fairly with the class-weighted models, even though MLPClassifier has no class_weight option.
- Iteration 1, bare prompt: "Add an MLP to the benchmark."
- What came back and why it was not enough: the prompt does not say that MLPClassifier has no class_weight while our other v0.2 models use class_weight='balanced'. It leaves open either an unfair comparison or resampling such as SMOTE, and it states no expected result, so the comparison could not test anything.
- Iteration 2, constrained prompt (faithful summary): "MLPClassifier has no class_weight, while our other v0.2 models use class_weight='balanced'. We do not want SMOTE: a synthetic player-season has no basketball meaning. Our main metric is PR-AUC, which only depends on the ranking, and the F1 threshold is tuned on validation 2011-2017. Is this enough to compare the MLP with gradient boosting on the same PredefinedSplit? Grid on hidden_layer_sizes and alpha only, same imputer and scaler as v0.1, SEED from src/config.py. Before running it, tell us what Grinsztajn, Oyallon & Varoquaux (NeurIPS 2022, arXiv:2207.08815) would predict for 11,482 training rows."
  - Schema given: 11,482 training rows; same imputer and scaler as v0.1; grid on hidden_layer_sizes and alpha only.
  - Leakage boundary: same PredefinedSplit, threshold tuned on validation 2011-2017 only; no synthetic rows.
  - Assumptions to check: that PR-AUC, which only depends on the ranking, makes class weighting unnecessary for a fair comparison; what the reference predicts for a table of this size.
  - Fallback: if the hypothesis written before the run does not hold, report it as such rather than change the protocol.
- What we kept / changed: no resampling; MLP ranked by PR-AUC with the threshold tuned on validation. Hypothesis written before the run: tree ensembles >= MLP on ~10K-row tabular data. Result: the MLP was first on validation (0.758 vs 0.741 for gradient boosting), within noise, so the hypothesis did not hold on point estimates and is reported as such. One flaw: the proposed grid had alpha in {1e-4, 1e-2, 1.0}, and the selected values were alpha = 1.0 and (64, 32), the largest of their grids. The LLM did not flag it, although this is the same grid-edge problem as A-004. We noticed it after the Week 3 run and did not extend the grid (A-005).
- Linked audit entries: A-005
- Signed: _(Basile)_

### P-005
- Date: 2026-12-01
- Author: Basile Chabrel
- Module: 4, is the gain over the baseline real?
- Goal: test whether the selected model beats the "same as last year" baseline, instead of eyeballing overlapping confidence intervals.
- Iteration 1, bare prompt: "Is my model significantly better than the baseline?"
- What came back and why it was not enough: an unpaired comparison of two confidence intervals. Both models are scored on the same seasons, so the comparison has to be paired; and nothing was said about the assumptions of the test.
- Iteration 2, constrained prompt (faithful summary): "Compare model A and baseline B with one paired difference per test season (9 seasons). Check normality of the differences with Shapiro-Wilk first. If normality holds, paired t-test; otherwise Wilcoxon signed-rank. Also give a bootstrap CI of the mean difference. Fix the comparison in advance (selected model vs strongest baseline) to avoid multiple testing, and state the power problem with n = 9."
  - Schema given: per-season PR-AUC of A and B, seasons 2018-2026.
  - Leakage boundary: the model compared is the one chosen on validation, not the best one on test.
  - Assumptions to check: normality of the differences (Shapiro-Wilk); independence between seasons.
  - Fallback: Wilcoxon signed-rank if Shapiro-Wilk rejects normality.
- What we kept / changed: `paired_season_test` in `src/evaluation/metrics.py` and section 4 of notebook 03. Result: Shapiro p = 0.75, so the t-test applies; mean gain +0.038 PR-AUC, model better in 6 of 9 seasons, p = 0.094. Not significant at 5 %. The bootstrap interval only just excludes zero, but with nine seasons a percentile bootstrap is known to be too narrow, so we do not call the gain proven.
- Linked audit entries: none
- Signed: _(Basile)_

### P-006
- Date: 2026-12-01
- Author: Basile Chabrel
- Module: 3-4, written explanations (notebook text, Weeks 2-3 report)
- Goal: declare that the prose of notebooks 02-03 and of the Week 2 and Week 3 reports (`report/Week2_Data_Baselines_AutoML.pdf`, `report/Week3_Advanced_Models.pdf`) was drafted with the LLM.
- Iteration 1, bare prompt: "Write the report for Weeks 2 and 3."
- What came back and why it was not enough: generic text that could describe any project, with claims not tied to our numbers.
- Iteration 2, constrained prompt (faithful summary): "Write in English, plainly, as a student would explain it to the teacher. Every number must be read from the CSV files in report/tables, never typed by hand. Report confidence intervals and the paired test, discuss where the model fails with named players and reasons from basketball, and say clearly what is not proven."
  - Schema given: the list of result tables and figures.
  - Leakage boundary: no number from memory; every number is read from the tables.
  - Assumptions to check: every claim in the text matches a table.
  - Fallback: if a claim cannot be traced to a table, cut it.
- What we kept / changed: the drafts were reread and corrected by Basile. Numbers are taken from the CSV files in `report/tables`; the Word documents were then edited by hand.
- Linked audit entries: none
- Signed: _(Basile)_

### P-007 (Augustin, Modules 1-2)
- _To be written by Augustin: at least one entry of his own is required (statistical tests of Module 2, for example)._
