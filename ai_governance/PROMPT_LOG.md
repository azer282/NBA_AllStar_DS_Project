# Prompt Log

One entry per significant LLM interaction. Each entry is written and signed by its author.

## Template

```
### P-XXX
- Date:
- Author:
- Module:
- Goal:
- Bare prompt (what a naive request would look like):
- Constrained prompt (what we actually sent, or a faithful summary + key constraints):
- What the LLM got wrong / had to be corrected:
- What we changed / kept:
- Linked audit entries: A-XXX
- Signed:
```

## Entries

> Entries P-001 to P-004 were drafted with the LLM (Claude) itself from the conversation history
> and must be checked, corrected where needed and signed by Basile before submission.

### P-001
- Date: 2026-11-26
- Author: Basile Chabrel
- Module: 3-4 (decision D2, prediction time / leakage prevention)
- Goal: choose when the prediction is made, so that no feature contains information from after the All-Star selection.
- Bare prompt (what a naive request would look like): "Predict NBA All-Stars from player stats."
- Constrained prompt (faithful summary): "We want to predict the NEXT All-Star selection. Selections are made in January, the Kaggle data only has full-season statistics. Which features are known at prediction time? Compare: end-of-season stats, stats up to the All-Star break, previous-season stats. Give the leakage risk of each."
- What the LLM got wrong / had to be corrected: an earlier answer proposed the "end-of-season stats" setup as a way to simplify the project. It flagged it as retrospective, but this contradicts our stated goal (forecast the selection) and its effect was not measured (see A-001).
- What we changed / kept: main model = previous-season statistics only (D2 = c); the end-of-season version is kept only as a measured leakage demonstration (notebook 02, section 7).
- Linked audit entries: A-001
- Signed: _(Basile)_

### P-002
- Date: 2026-11-26
- Author: Basile Chabrel
- Module: 4 (metric choice under class imbalance)
- Goal: choose the evaluation metrics.
- Bare prompt: "What accuracy does the model get at detecting an All-Star?"
- Constrained prompt (faithful summary): "Positives are ~5.8 % of player-seasons. Which metrics are valid? Give the random baseline of each, and a metric a non-expert understands."
- What the LLM got wrong / had to be corrected: it first proposed a "top-12 per conference" metric; the dataset has no conference column, so the metric could not be computed as stated (see A-002).
- What we changed / kept: PR-AUC (random baseline = positive rate) as main metric, precision/recall/F1 at a threshold chosen on validation, Hits@K per season (K = real All-Stars that season), season-block bootstrap CIs. Accuracy is not used.
- Linked audit entries: A-002
- Signed: _(Basile)_

### P-003
- Date: 2026-11-27
- Author: Basile Chabrel
- Module: 3 (threshold selection, hyperparameter tuning v0.1)
- Goal: keep the validation scores out-of-sample when we choose the decision threshold after the grid search.
- Bare prompt: "Tune the logistic regression with GridSearchCV."
- Constrained prompt (faithful summary): "In src/models/automl_v01.py, GridSearchCV uses a PredefinedSplit (train seasons 1981-2010 = -1, validation seasons 2011-2017 = 0). After the search we pick the F1 threshold on the validation scores. With refit=True, is the final model refitted on train + validation? If yes, the validation scores used for the threshold are in-sample: how do we avoid that without changing the split? Keep SelectKBest(mutual_info_classif) inside the Pipeline and use SEED from src/config.py."
- What the LLM got wrong / had to be corrected: the answer on refit was correct, but the code it generated left mutual_info_classif without a random_state, so two runs could keep different features (A-003). It also kept the first C grid even though the best value, C = 0.01, was the smallest one tried (A-004).
- What we changed / kept: `refit=False`, then a manual refit of the best setting on the train seasons only, so the validation scores stay out-of-sample for the threshold; `partial(mutual_info_classif, random_state=SEED)`; C grid extended to {0.001, 0.01, 0.1, 1}.
- Linked audit entries: A-003, A-004
- Signed: _(Basile)_

### P-004
- Date: 2026-11-27
- Author: Basile Chabrel
- Module: 3 (MLP, algorithm outside the course, Week 3)
- Goal: compare the MLP fairly with the class-weighted models, even though MLPClassifier has no class_weight option.
- Bare prompt: "Add an MLP to the benchmark."
- Constrained prompt (faithful summary): "MLPClassifier has no class_weight, while our other v0.2 models use class_weight='balanced'. We do not want SMOTE: a synthetic player-season has no basketball meaning. Our main metric is PR-AUC, which only depends on the ranking, and the F1 threshold is tuned on validation 2011-2017. Is this enough to compare the MLP with gradient boosting on the same PredefinedSplit? Grid on hidden_layer_sizes and alpha only, same imputer and scaler as v0.1, SEED from src/config.py. Before running it, tell us what Grinsztajn, Oyallon & Varoquaux (NeurIPS 2022, arXiv:2207.08815) would predict for 11,482 training rows."
- What the LLM got wrong / had to be corrected: the proposed grid had alpha in {1e-4, 1e-2, 1.0} and the selected value was 1.0, the largest one, with (64, 32), the largest architecture. The LLM did not flag it, although this is the same grid-edge problem as A-004. We noticed it after the Week 3 run and did not extend the grid.
- What we changed / kept: no resampling; MLP ranked by PR-AUC with the threshold tuned on validation. Hypothesis written before the run: tree ensembles >= MLP on ~10K-row tabular data. Result: the MLP was first on validation (0.758 vs 0.741 for gradient boosting), within noise, so the hypothesis did not hold on point estimates and is reported as such. The grid edge is listed as a limitation in the final report.
- Linked audit entries: A-005
- Signed: _(Basile)_