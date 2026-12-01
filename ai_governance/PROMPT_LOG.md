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
- Module: 3, split, model selection, tuning
- Goal: build the AutoML v0.1 pipeline with no way for validation or test rows to leak into training.
- Iteration 1, bare prompt: "Select the best model and why"
- What came back and why it was not enough: too open. "Best" on which data? The prompt says nothing about the split, where preprocessing is fitted, which metric decides, or whether the test seasons may be used to choose. Left unconstrained, the model can be picked on the test set, which is test-set leakage.
- Iteration 2, constrained prompt (faithful summary): "Split by target season: train 1981-2010, validation 2011-2017, test 2018-2026. Imputation, scaling and feature selection must live inside one sklearn Pipeline. Choose algorithm, hyperparameters and threshold on validation only, through a PredefinedSplit; score the test seasons once at the end. Compare with non-learned baselines. Every random step uses SEED from src/config.py."
  - Schema given: the column list of `model_table_prev.csv` (identifiers, 45 features, target `all_star`).
  - Leakage boundary: no `fit` on validation or test rows; no player id or name as a feature.
  - Assumptions to check: that the best hyperparameter is not on the edge of its grid; that every random component is seeded.
  - Fallback: extend the grid when the optimum sits on its edge.
- What we kept / changed: the pipeline as specified, plus `refit=False` and a refit on train only, so the validation scores used to pick the threshold stay out-of-sample. Two fixes after review (A-003, A-004).
- Linked audit entries: A-003, A-004
- Signed: _(Basile)_

### P-004
- Date: 2026-11-27
- Author: Basile Chabrel
- Module: 3, algorithm outside the course (Week 3)
- Goal: choose an out-of-course algorithm and back it with a paper we can actually check.
- Iteration 1, bare prompt: "Add a deep learning model."
- What came back and why it was not enough: a model with no justification and no expected outcome, which turns the comparison into a beauty contest.
- Iteration 2, constrained prompt (faithful summary): "Pick one algorithm outside the course. Justify it with a real, checkable paper. Write down the expected result before running it, then compare it with the baseline and with v0.1 under exactly the same split, metric and selection rule."
  - Schema given: training set size (11,482 rows, 45 features, 6.4 % positives).
  - Leakage boundary: same Pipeline, same validation-only selection.
  - Assumptions to check: that the reference exists and says what we claim (Grinsztajn, Oyallon & Varoquaux, NeurIPS 2022, arXiv:2207.08815).
  - Fallback: if the reference could not be verified, drop the claim rather than cite something we have not read.
- What we kept / changed: an MLP. The expected outcome (tree ensembles ≥ MLP on ~10K-row tables) did not hold here: the MLP came out first on validation, by a margin smaller than the noise. We report it that way.
- Linked audit entries: none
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
- Goal: declare that the prose of notebooks 02-03 and of `report/Week2-3_Modelling_and_Evaluation.pdf` was drafted with the LLM.
- Iteration 1, bare prompt: "Write the report for Weeks 2 and 3."
- What came back and why it was not enough: generic text that could describe any project, with claims not tied to our numbers.
- Iteration 2, constrained prompt (faithful summary): "Write in English, plainly, as a student would explain it to the teacher. Every number must be read from the CSV files in report/tables, never typed by hand. Report confidence intervals and the paired test, discuss where the model fails with named players and reasons from basketball, and say clearly what is not proven."
  - Schema given: the list of result tables and figures.
  - Leakage boundary: no number from memory; the PDF script reads the tables.
  - Assumptions to check: every claim in the text matches a table.
  - Fallback: if a claim cannot be traced to a table, cut it.
- What we kept / changed: the drafts were reread and corrected by Basile. Numbers are inserted by `report/build_week2_3_pdf.py`.
- Linked audit entries: none
- Signed: _(Basile)_

### P-007 (Augustin, Modules 1-2)
- _To be written by Augustin: at least one entry of his own is required (statistical tests of Module 2, for example)._
