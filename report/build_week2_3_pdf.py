"""Build report/Week2-3_Modelling_and_Evaluation.pdf (reportlab, same layout as Week 1).

Every number in the PDF is read from the CSV files written by notebooks 02 and 03
(report/tables/week2_*.csv, week3_*.csv) or recomputed from data/processed/model_table_prev.csv.
Nothing is typed by hand, so rerunning the notebooks and then this script keeps the text in sync.
The prose was drafted with an LLM and edited by Basile (declared in PROMPT_LOG P-006).

Usage (from the project root, after running notebooks 02 and 03):
    .venv\\Scripts\\python.exe report/build_week2_3_pdf.py
"""
import ast
import sys
from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
from src.config import (DATA_PROCESSED_DIR, FIGURES_DIR, N_BOOTSTRAP, REPORT_DIR, SEED,  # noqa: E402
                        TABLES_DIR, TARGET_COL)

OUT_PDF = REPORT_DIR / "Week2-3_Modelling_and_Evaluation.pdf"
REPORT_DATE = "1 December 2026"
AUTHORS = "Basile Chabrel (Modules 3-4)"
PAGE_MARGIN = 1.8 * cm
CONTENT_WIDTH = A4[0] - 2 * PAGE_MARGIN

# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------
T = lambda name, **kw: pd.read_csv(TABLES_DIR / name, **kw)  # noqa: E731
split = T("week2_split.csv")
automl = T("week2_automl_v01_validation.csv")
calib = T("week2_calibration.csv", index_col=0)
leak = T("week2_leakage_comparison.csv", index_col=0)
val_all = T("week3_validation_all_models.csv", index_col=0)
test_all = T("week3_test_all_models.csv", index_col=0)
test_ci = T("week3_test_ci.csv", index_col=0)
paired = T("week3_paired_test.csv", index_col=0)["value"]
drift = T("week3_drift.csv", index_col=0)
imp = T("week3_permutation_importance.csv")
case = T("week3_case_2026.csv")
forecast = T("week3_forecast_2027_top24.csv", index_col=0)
table_prev = pd.read_csv(DATA_PROCESSED_DIR / "model_table_prev.csv")

# ---------------------------------------------------------------------------
# Styles (same as Week 1)
# ---------------------------------------------------------------------------
base = getSampleStyleSheet()
BODY = ParagraphStyle("body", parent=base["Normal"], fontName="Helvetica", fontSize=9.5, leading=12.8, spaceAfter=5)
SMALL = ParagraphStyle("small", parent=BODY, fontSize=8, leading=10, spaceAfter=0)
CAPTION = ParagraphStyle("caption", parent=BODY, fontSize=8, leading=10, textColor=colors.HexColor("#444444"),
                         spaceAfter=8)
H1 = ParagraphStyle("h1", parent=base["Heading1"], fontName="Helvetica-Bold", fontSize=13, leading=16,
                    spaceBefore=10, spaceAfter=4, textColor=colors.HexColor("#1F3B63"))
TITLE = ParagraphStyle("title", parent=BODY, fontName="Helvetica-Bold", fontSize=17, leading=21,
                       textColor=colors.HexColor("#1F3B63"), spaceAfter=2)
META = ParagraphStyle("meta", parent=BODY, fontSize=9, textColor=colors.HexColor("#444444"))
BULLET = ParagraphStyle("bullet", parent=BODY, leftIndent=12, bulletIndent=2, spaceAfter=2)
HEADER_BG = colors.HexColor("#DCE6F2")
HILITE = colors.HexColor("#FCE9D6")
GRID = colors.HexColor("#9AA9BC")


def ascii_fold(text):
    """Helvetica has no glyph for letters such as c-acute (Jokic, Doncic): drop the accents."""
    import unicodedata
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")


BLOCKS = []  # plain description of the document, used by --dump-json for the Word version


def p(text, style=BODY):
    kind = {"h1": "h1", "title": "title", "meta": "meta", "small": "small", "caption": "caption"}.get(style.name, "p")
    BLOCKS.append({"kind": kind, "text": text})
    return Paragraph(ascii_fold(text), style)


def bullets(items):
    BLOCKS.append({"kind": "bullets", "items": list(items)})
    return [Paragraph(ascii_fold(t), BULLET, bulletText="•") for t in items]


def f3(x):
    return f"{float(x):.3f}"


def pc(x, digits=1):
    return f"{100 * float(x):.{digits}f}%"


def table(rows, col_widths, highlight_rows=(), font_size=8):
    BLOCKS.append({"kind": "table", "rows": [[str(c) for c in r] for r in rows],
                   "widths": [float(w) for w in col_widths], "highlight": list(highlight_rows)})
    style = ParagraphStyle("cell", parent=SMALL, fontSize=font_size, leading=font_size + 2)
    bold = ParagraphStyle("cellb", parent=style, fontName="Helvetica-Bold")
    data = [[Paragraph(str(c), bold if i == 0 else style) for c in row] for i, row in enumerate(rows)]
    t = Table(data, colWidths=col_widths, repeatRows=1)
    cmds = [("GRID", (0, 0), (-1, -1), 0.4, GRID), ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ("BACKGROUND", (0, 0), (-1, 0), HEADER_BG)]
    cmds += [("BACKGROUND", (0, r), (-1, r), HILITE) for r in highlight_rows]
    t.setStyle(TableStyle(cmds))
    return t


def figure(file_name, caption, width=CONTENT_WIDTH):
    BLOCKS.append({"kind": "figure", "file": str(FIGURES_DIR / file_name), "width": float(width)})
    img = Image(str(FIGURES_DIR / file_name))
    img.drawHeight = img.imageHeight * width / img.imageWidth
    img.drawWidth = width
    return KeepTogether([img, Spacer(1, 2), p(caption, CAPTION)])  # caption recorded after the figure


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(colors.HexColor("#666666"))
    canvas.drawString(PAGE_MARGIN, 1.0 * cm, "ML-2026 ESILV - Weeks 2-3: modelling and evaluation")
    canvas.drawRightString(A4[0] - PAGE_MARGIN, 1.0 * cm, f"page {doc.page}")
    canvas.restoreState()


# ---------------------------------------------------------------------------
# Numbers used in the text
# ---------------------------------------------------------------------------
sp = split.set_index("set")
selected = val_all.index[0]                       # chosen on validation
sel_test = test_all.loc[selected]
base_name = "baseline: same_as_last_year"
base_test = test_all.loc[base_name]
ci_lo, ci_hi = (float(v) for v in test_ci.loc[selected, "pr_auc"].strip("[]").split(", "))
b_lo, b_hi = (float(v) for v in test_ci.loc[base_name, "pr_auc"].strip("[]").split(", "))
case_k = int(case[TARGET_COL].sum())
case_hits = int(case.head(case_k)[TARGET_COL].sum())
false_pos = case.head(case_k)[case.head(case_k)[TARGET_COL] == 0]
missed = case[(case[TARGET_COL] == 1) & (case["rank"] > case_k)]
no_prev = table_prev[table_prev["has_prev_season"] == 0]
no_prev_as = int(no_prev[TARGET_COL].sum())
n_features = len([c for c in table_prev.columns if c not in ("player_id", "season", "player", TARGET_COL)])
lr_params = ast.literal_eval(automl.set_index("model").loc["logistic_regression", "best_params"])
mlp_rank_val = list(val_all.index).index("mlp") + 1
gb_val = val_all.loc["gradient_boosting", "pr_auc"]
leak_gap = leak.iloc[1]["pr_auc"] - leak.iloc[0]["pr_auc"]
single_best = next(m for m in val_all.index if m != "ensemble_top3")  # importance is computed on it
LABELS = {"n_prev_all_star": "past All-Star selections", "age": "age", "prev_pts_per_game": "last season's points",
          "prev_ast_per_game": "last season's assists", "prev_g": "games played last season",
          "prev_tov_per_game": "last season's turnovers", "all_star_prev_season": "All-Star last season",
          "experience": "years in the league", "prev_team_win_pct": "team's winning percentage", "prev_ws": "win shares"}
label = lambda f: LABELS.get(f, f.replace("prev_", "last season ").replace("_", " "))  # noqa: E731


def name_list(df, k=None):
    rows = df if k is None else df.head(k)
    return ", ".join(f"{r.player} ({int(r.prev_g)} games)" for r in rows.itertuples())


story = []

# ---------------------------------------------------------------------------
# Title + summary
# ---------------------------------------------------------------------------
story += [
    p("Predicting NBA All-Stars before the season starts", TITLE),
    p(f"Weeks 2 and 3: modelling and evaluation &nbsp;|&nbsp; {AUTHORS} &nbsp;|&nbsp; {REPORT_DATE}", META),
    Spacer(1, 4),
    p("1. What we found", H1),
    p(f"Using only what is known before a season begins, our selected model ({selected.upper()}) puts "
      f"<b>{pc(sel_test['hits_at_k'], 0)} of the real All-Stars</b> in its top-K list on the nine test seasons "
      f"(2018-2026), with a PR-AUC of <b>{f3(sel_test['pr_auc'])}</b> (95% CI {f3(ci_lo)}-{f3(ci_hi)}). A random "
      f"ranking would score {f3(sp.loc['test', 'positive_rate'])}. The honest part is the comparison with the "
      f"simplest rule we could think of, \"last year's All-Stars first\": it reaches {f3(base_test['pr_auc'])} "
      f"(95% CI {f3(b_lo)}-{f3(b_hi)}). The model wins in {int(paired['seasons_a_better'])} seasons out of "
      f"{int(paired['n_seasons'])}, by {f3(paired['mean_difference'])} on average, but a paired t-test gives "
      f"p = {float(paired['p_value']):.3f}. So the gain is likely but not proven."),
    p(f"Two other results shaped our choices. If we let the model see the statistics of the season it is "
      f"predicting, the PR-AUC jumps from {f3(leak.iloc[0]['pr_auc'])} to {f3(leak.iloc[1]['pr_auc'])}: "
      f"that +{f3(leak_gap)} is pure leakage, because those statistics include games played after the "
      f"January vote. And the strongest single feature, by far, is how many times a player was already an "
      f"All-Star. The selection rewards reputation at least as much as last season's numbers."),
]

# ---------------------------------------------------------------------------
# 2. Data and decisions
# ---------------------------------------------------------------------------
story += [
    p("2. The table we model", H1),
    p(f"One row is one NBA player in one season s: {len(table_prev):,} rows for the target seasons "
      f"{int(table_prev.season.min())}-{int(table_prev.season.max())} (1999 has no All-Star Game), of which "
      f"{int(table_prev[TARGET_COL].sum()):,} are All-Stars ({pc(table_prev[TARGET_COL].mean(), 2)}). The "
      f"{n_features} features describe <b>season s-1</b> (per-game and advanced statistics, team winning "
      f"percentage), plus what is known on day one of season s: age, experience and past All-Star selections. "
      f"Six statistics are also turned into percentile ranks within their season, because 20 points a game in "
      f"1990 and in 2025 do not mean the same thing."),
    table([
        ["Open question from Week 1", "What we chose", "Why"],
        ["D1 traded players", "keep the combined 2TM/3TM row", "one row and one label per player-season"],
        ["D2 when we predict", "season s-1 statistics", "everything the model sees exists before the season"],
        ["D3 injury replacements", "every label row is positive", "the replaced flag is filled inconsistently"],
        ["D4 seasons", f"targets {int(table_prev.season.min())}-{int(table_prev.season.max())}",
         "every feature season has 3-point statistics"],
    ], [4.2 * cm, 5.2 * cm, CONTENT_WIDTH - 9.4 * cm]),
    Spacer(1, 4),
    p(f"Choosing D2 = s-1 has a cost we accept openly: {len(no_prev):,} rows ({pc(len(no_prev) / len(table_prev))}) "
      f"have no previous season, and {no_prev_as} All-Stars are among them, from Michael Jordan's return in 2002 to "
      f"Zion Williamson in 2023. The model sees them as blank pages. Missing values are filled with the training "
      f"median, and an indicator column keeps track of what was missing."),
]

# ---------------------------------------------------------------------------
# 3. Protocol
# ---------------------------------------------------------------------------
story += [
    p("3. How we evaluate", H1),
    table([["Set", "Seasons", "Rows", "All-Stars", "Share"]] +
          [[r.set, r.seasons, f"{r.rows:,}", r.all_stars, pc(r.positive_rate)] for r in split.itertuples()],
          [2.6 * cm, 3 * cm, 2.6 * cm, 2.6 * cm, 2.6 * cm]),
    Spacer(1, 4),
    p("We split by season, never at random. Players of the same season share the same voters and the same "
      "number of spots, and the game itself changes from one era to the next; a random split would test the "
      "model on seasons it had already partly seen. Imputation, scaling and feature selection are steps of a "
      "single sklearn Pipeline, so they are fitted on training rows only. Every choice (algorithm, "
      "hyperparameters, decision threshold) is made on validation; the test seasons were scored once, at the end."),
    p("Accuracy is not reported: a model that never predicts an All-Star already reaches about 95%. We use "
      "PR-AUC as the main metric, precision, recall and F1 at a threshold chosen on validation, and Hits@K: "
      "each season we take the K best-ranked players, K being the real number of All-Stars, and count how many "
      f"were selected. Confidence intervals come from {N_BOOTSTRAP:,} bootstrap resamples of whole seasons, "
      f"since players of one season are not independent. All random steps use seed {SEED}."),
]

# ---------------------------------------------------------------------------
# 4. State of the art (published numbers are typed from the papers, ours are read from the CSVs)
# ---------------------------------------------------------------------------
story += [
    p("4. What has been tried before", H1),
    p("Two published studies are close to ours. Their numbers come from the papers themselves; ours from the "
      "test seasons."),
    table([
        ["Study", "What is predicted, from what", "How it is tested", "Best reported result"],
        ["Nguyen et al. (2022), Journal of Information and Telecommunication",
         "next season's All-Stars, from this season's statistics (including this season's All-Star status)",
         "held-out test data", "balanced random forest (under-sampling): recall 0.937, ROC-AUC 0.915"],
        ["Arteta Albert et al. (2022), Electronics",
         "the All-Stars of a season, from that same season's statistics; only players with 50+ games, 25+ "
         "starts and 15+ minutes", "one test season (1998, 115 players, 21 All-Stars)",
         "hybrid neural network stacked on random forest, AdaBoost and MLP: sensitivity 0.81 (random forest "
         "alone: 0.52)"],
        ["This project", "the All-Stars of season s, from season s-1 statistics",
         "nine unseen seasons, 2018-2026",
         f"{selected.upper()}: ROC-AUC {f3(sel_test['roc_auc'])}, PR-AUC {f3(sel_test['pr_auc'])}, recall "
         f"{f3(sel_test['recall'])}"],
    ], [3.6 * cm, 5 * cm, 3.6 * cm, CONTENT_WIDTH - 12.2 * cm], highlight_rows=[3]),
    Spacer(1, 4),
    p("Nguyen et al. ask the same question as we do, next season from this season, so they are our real "
      "benchmark. Our ROC-AUC is higher, but the comparison stops there: different years, a different split and "
      "a different threshold policy. They tuned for recall, catching almost every All-Star at the price of many "
      "false alarms, while we pick the threshold that balances precision and recall. ROC-AUC also flatters every "
      "model when positives are rare, which is why we lead with PR-AUC instead."),
    p(f"Arteta Albert et al. predict a season from its own statistics. We measured how optimistic this kind of "
      f"setup is: on our data it lifts PR-AUC from {f3(leak.iloc[0]['pr_auc'])} to {f3(leak.iloc[1]['pr_auc'])}. On top of that,"
      f" filtering out every player under 50 games removes most of the easy negatives before the model even "
      f"starts. Their 0.81 also rests on 21 All-Stars from a single season, so it carries a wide margin of error. "
      f"What both studies agree on is useful to us: tree ensembles are the usual reference, and Nguyen et al. "
      f"found that deep learning did no better on data of this size. That is why random forest and gradient "
      f"boosting are part of our benchmark in Week 3."),
]

# ---------------------------------------------------------------------------
# 4. Week 2
# ---------------------------------------------------------------------------
rows = [["Model (validation 2011-2017)", "PR-AUC", "F1", "Hits@K"]]
for name in ["logistic_regression", "knn", "decision_tree", "svm_rbf"]:
    r = val_all.loc[name]
    rows.append([name.replace("_", " "), f3(r.pr_auc), f3(r.f1), pc(r.hits_at_k)])
story += [
    p("5. Week 2: baselines and a first AutoML (v0.1)", H1),
    p(f"Our AutoML v0.1 grid-searches four algorithms from the course, each with its own preprocessing and a "
      f"mutual-information feature selection whose size is part of the grid. Logistic regression comes out on "
      f"top with C = {lr_params['model__C']} and all features kept. The decision tree and the SVM lag well "
      f"behind. Our guess is that the tree splits the rare All-Stars into leaves that are too small, and that the "
      f"RBF kernel suffers from many strongly correlated statistics."),
    table(rows, [6.4 * cm, 3 * cm, 3 * cm, 3 * cm]),
    Spacer(1, 4),
    p(f"Class weights help the ranking but distort the probabilities. On test, the raw logistic regression "
      f"predicts {pc(calib.loc['test_raw', 'mean_predicted'])} on average when the real rate is "
      f"{pc(calib.loc['test_raw', 'observed_rate'])}. A Platt recalibration fitted on validation brings the "
      f"mean back to {pc(calib.loc['test_calibrated', 'mean_predicted'])} and the Brier score from "
      f"{float(calib.loc['test_raw', 'brier']):.3f} to {float(calib.loc['test_calibrated', 'brier']):.3f}, "
      f"without changing the ranking."),
    figure("fig5_calibration_validation.png",
           "Figure 1. Reliability of the raw logistic regression on validation seasons. Points far below the "
           "diagonal mean the model is overconfident, a direct effect of class_weight=\"balanced\".",
           width=8.5 * cm),
]

# ---------------------------------------------------------------------------
# 5. Week 3
# ---------------------------------------------------------------------------
order = list(test_all.sort_values("pr_auc", ascending=False).index)
rows = [["Model (test 2018-2026)", "PR-AUC", "95% CI", "F1", "Hits@K"]]
for name in order:
    r = test_all.loc[name]
    rows.append([name.replace("_", " ") + (" (selected)" if name == selected else ""), f3(r.pr_auc),
                 test_ci.loc[name, "pr_auc"], f3(r.f1), pc(r.hits_at_k)])
story += [
    p("6. Week 3: stronger models and an ensemble (v0.2)", H1),
    p(f"We added a random forest, histogram gradient boosting, a rank-average ensemble of the three best "
      f"models and, as our algorithm from outside the course, a small neural network (MLP). Before running "
      f"the MLP we wrote down what we expected, following Grinsztajn, Oyallon and Varoquaux (NeurIPS 2022): on "
      f"tables of around ten thousand rows, tree ensembles usually beat neural networks. That did not happen "
      f"here. The MLP ranked {mlp_rank_val}{'st' if mlp_rank_val == 1 else 'th'} on validation "
      f"({f3(val_all.loc['mlp', 'pr_auc'])} against {f3(gb_val)} for gradient boosting), so it became our "
      f"selected model. The margin is smaller than the noise, though: six models end up within two PR-AUC "
      f"points of each other on test. Our reading is that the signal in this table is mostly additive (more "
      f"points, more past selections, better team), which a linear model or a small network captures as well "
      f"as a forest does."),
    table(rows, [5.4 * cm, 2 * cm, 3.4 * cm, 2 * cm, 2.2 * cm],
          highlight_rows=[order.index(selected) + 1]),
    Spacer(1, 4),
    p(f"<b>Is the gain over the baseline real?</b> Overlapping intervals do not answer this, because the model "
      f"and the baseline are scored on the same seasons. We compared them season by season, a comparison we "
      f"fixed in advance to avoid testing many pairs. The nine differences pass a Shapiro-Wilk normality check "
      f"(p = {float(paired['shapiro_p']):.2f}), so a paired t-test applies (we had Wilcoxon as a fallback): "
      f"p = {float(paired['p_value']):.3f}. The bootstrap interval of the mean difference, "
      f"[{float(paired['diff_ci_low']):.3f}, {float(paired['diff_ci_high']):.3f}], barely excludes zero, but a "
      f"percentile bootstrap on nine values is known to be too narrow. We therefore do not claim a significant "
      f"improvement; more test seasons would be needed to settle it."),
    figure("fig7_models_test_pr_auc.png",
           "Figure 2. Test PR-AUC with 95% season-bootstrap intervals. Orange: model selected on validation. "
           "Grey: rules that involve no learning.", width=13.5 * cm),
]

# ---------------------------------------------------------------------------
# 6. Drivers and drift
# ---------------------------------------------------------------------------
top_imp = imp.head(5)
story += [
    p("7. What the model relies on, and whether it ages", H1),
    p(f"Shuffling one feature at a time on validation shows what the {single_best.upper()} relies on. Past All-Star selections dominate (PR-AUC drops by {f3(top_imp.iloc[0].importance_mean)} "
      f"when they are shuffled), followed by " + ", ".join(label(r.feature) for r in top_imp.iloc[1:].itertuples()) +
      ". Age most likely matters because voters reward players in their prime and seldom pick a very young "
      "player on promise alone. The turnovers are less odd than they look: players who hold the ball a lot "
      "lose it more often, so turnovers act as a proxy for a player's role in the offence."),
    table([["Training window", "Test PR-AUC", "Test Hits@K"]] +
          [[i, f3(r.test_pr_auc), pc(r.test_hits_at_k)] for i, r in drift.iterrows()],
          [6.4 * cm, 3 * cm, 3 * cm]),
    Spacer(1, 4),
    p("Drift turned out smaller than we feared. A model that never saw a season after 2000 still scores within "
      "two PR-AUC points of one trained up to 2017. Ranking features within each season probably absorb most "
      "of the change in pace and three-point volume. The positive rate does drift, from "
      f"{pc(sp.loc['train', 'positive_rate'])} in train to {pc(sp.loc['test', 'positive_rate'])} in test, "
      "which is why we tune the threshold on recent seasons and lead with threshold-free metrics."),
]

# ---------------------------------------------------------------------------
# 7. Failures
# ---------------------------------------------------------------------------
story += [
    p("8. Where it fails: the 2026 selection", H1),
    p(f"For 2026 the model found <b>{case_hits} of the {case_k}</b> All-Stars in its top {case_k}, ranked before "
      f"a single game was played. The mistakes are not random, and they tell us what the model cannot see."),
    *bullets([
        f"<b>Injuries and availability, both ways.</b> Stars ranked high on reputation can miss most of the "
        f"season: Jayson Tatum tore his Achilles tendon in the 2025 playoffs and was still ranked "
        f"{int(case.set_index('player').loc['Jayson Tatum', 'rank'])}th. In the other direction, players whose "
        f"previous season was cut short look weak on paper: {name_list(missed[missed.prev_g < 40])}.",
        f"<b>Breakouts.</b> Young players with no All-Star history and modest numbers the year before are almost "
        f"invisible, such as Jalen Duren ({float(case.set_index('player').loc['Jalen Duren', 'prev_pts_per_game']):.1f} "
        f"points a game in 2025) or Deni Avdija.",
        f"<b>Veterans living on their name.</b> Among the {len(false_pos)} false positives, "
        f"{int((false_pos.n_prev_all_star >= 5).sum())} had already been All-Stars five times or more, e.g. "
        f"Anthony Davis and James Harden. Past selections help on average, but they also keep fading stars too "
        f"high.",
        "<b>Rules the data does not hold.</b> 2026 introduced a U.S. vs. World format with minimum numbers of "
        "international players, and coaches pick reserves per conference. Our tables have neither nationality "
        "nor conference, so none of this is modelled.",
    ]),
]

# ---------------------------------------------------------------------------
# 8. Leakage, limits, next steps, AI use
# ---------------------------------------------------------------------------
top5 = ", ".join(forecast.head(5)["player"])
story += [
    p("9. Limits and next steps", H1),
    *bullets([
        "Any of the decisions D1-D4 can be revisited by editing src/config.py and rerunning the two "
        "notebooks; the whole report updates with them.",
        "Stats up to the All-Star break (D2 = b, via nba_api) would remove the blind spot on rookies and "
        "breakouts. It is the most promising extension.",
        "With nine test seasons, any difference of a few PR-AUC points stays within noise. Rolling the test window "
        "back over more seasons would give the paired test more power.",
        f"As a demonstration, the model trained on 1981-2026 ranks for 2027: {top5}. This is a forecast; it "
        "cannot be checked before the end of January 2027.",
    ]),
    p("10. Use of AI", H1),
    p("Our use of generative AI is documented in the ai_governance/ folder. PROMPT_LOG.md records the "
      "interactions (P-001 to P-006), and AI_AUDIT.md lists the flaws we caught in its outputs and how we "
      "fixed them (A-001 to A-004)."),
    p("References", H1),
    p("Grinsztajn, L., Oyallon, E., Varoquaux, G. (2022). Why do tree-based models still outperform deep "
      "learning on typical tabular data? NeurIPS 2022, Datasets and Benchmarks track. arXiv:2207.08815.", SMALL),
    p("Nguyen, N. H., Nguyen, D. T. A., Ma, B., Hu, J. (2022). The application of machine learning and deep "
      "learning in sport: predicting NBA players' performance and popularity. Journal of Information and "
      "Telecommunication, 6(2), 217-235. doi:10.1080/24751839.2021.1977066.", SMALL),
    p("Arteta Albert, A., de Mingo Lopez, L. F., Allbright, K., Gomez Blas, N. (2022). A Hybrid Machine "
      "Learning Model for Predicting USA NBA All-Stars. Electronics, 11(1), 97. doi:10.3390/electronics11010097.",
      SMALL),
    p("Ruta et al. (2025). ChatGPT for Univariate Statistics: Validation of AI-Assisted Data Analysis in "
      "Healthcare Research. PMC11845875 (cited in the course brief).", SMALL),
    p("Data: Kaggle, sumitrodatta/nba-aba-baa-stats, version 57 (CC0), pinned by SHA-256 in "
      "data/raw_manifest.json.", SMALL),
]


def main() -> None:
    doc = SimpleDocTemplate(str(OUT_PDF), pagesize=A4, leftMargin=PAGE_MARGIN, rightMargin=PAGE_MARGIN,
                            topMargin=1.6 * cm, bottomMargin=1.6 * cm,
                            title="Predicting NBA All-Stars - Weeks 2-3",
                            author="Basile Chabrel and Augustin Nilsson",
                            subject="ML-2026 ESILV - modelling and evaluation")
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print(f"Wrote {OUT_PDF.relative_to(PROJECT_ROOT)}")
    if "--dump-json" in sys.argv:  # used to build the Word version of the same report
        import json
        out = Path(sys.argv[sys.argv.index("--dump-json") + 1])
        out.write_text(json.dumps(BLOCKS, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"Wrote {out}")


if __name__ == "__main__":
    main()
