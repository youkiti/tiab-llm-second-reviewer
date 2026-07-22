"""Generate the study-flow diagram referenced at the top of PROTOCOL.md.

Depicts the seven design stages of PROTOCOL.md 4 chapter, laid out as a
development branch that locks strategy/threshold/LLM configuration before an
independent external validation branch (12.1, 15.2, 15.4) evaluates the
primary success criterion L_95%(pi) > 0.90. The development branch itself is
two-staged (10.4, DECISIONS.md D-23): Stage 1 explores candidates on a
domain-stratified Chen et al. 2025 subsample (300 family), Stage 2 confirms
the top candidates by ablation on the 33 non-Chen review-families, since
Chen dominates the development pool ~250:1 and is entirely high-contamination
(excluded from external validation, D-21).

Usage:
    pip install matplotlib
    python scripts/generate_study_flowchart.py

Output:
    docs/figures/study_flowchart.png (referenced from PROTOCOL.md; PNG embeds
        cleanly in pandoc's default pdflatex PDF path with no extra tooling)
    docs/figures/study_flowchart.svg (vector source, for HTML output / future edits)
"""

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Polygon

plt.rcParams["font.family"] = "Meiryo"
plt.rcParams["axes.unicode_minus"] = False

OUT_DIR = Path(__file__).resolve().parent.parent / "docs" / "figures"

COLOR_DATA = "#e8ecf3"
COLOR_DEV = "#dbe9f7"
COLOR_LOCK = "#fbe7c6"
COLOR_VAL = "#dcefdc"
COLOR_DECISION = "#f5f5f5"
COLOR_MET = "#d4edda"
COLOR_UNMET = "#f4d6d6"
EDGE = "#333333"

FULL_X, FULL_W = 5.65, 10.6
LEFT_X, COL_W = 2.9, 5.0
RIGHT_X = 8.4


def box(ax, x, y, w, h, text, facecolor, fontsize=9.5, edgecolor=EDGE, lw=1.2, weight="normal"):
    patch = FancyBboxPatch(
        (x - w / 2, y - h / 2), w, h,
        boxstyle="round,pad=0.08,rounding_size=0.12",
        facecolor=facecolor, edgecolor=edgecolor, linewidth=lw, zorder=2,
    )
    ax.add_patch(patch)
    ax.text(x, y, text, ha="center", va="center", fontsize=fontsize,
             linespacing=1.35, zorder=3, fontweight=weight)
    return (x, y, w, h)


def diamond(ax, x, y, w, h, text, facecolor, fontsize=9.5):
    pts = [(x, y + h / 2), (x + w / 2, y), (x, y - h / 2), (x - w / 2, y)]
    ax.add_patch(Polygon(pts, closed=True, facecolor=facecolor, edgecolor=EDGE,
                          linewidth=1.2, zorder=2))
    ax.text(x, y, text, ha="center", va="center", fontsize=fontsize, zorder=3)
    return (x, y, w, h)


def arrow(ax, start, end, label=None, label_pos=0.5, connectionstyle="arc3,rad=0",
          fontsize=8.5, color=EDGE):
    ax.add_patch(FancyArrowPatch(
        start, end, arrowstyle="-|>", mutation_scale=14,
        connectionstyle=connectionstyle, color=color, linewidth=1.2, zorder=1,
    ))
    if label:
        lx = start[0] + (end[0] - start[0]) * label_pos
        ly = start[1] + (end[1] - start[1]) * label_pos
        ax.text(lx, ly, label, ha="center", va="center", fontsize=fontsize,
                 backgroundcolor="white", zorder=3)


def edge_point(node, side):
    x, y, w, h = node
    return {
        "top": (x, y + h / 2), "bottom": (x, y - h / 2),
        "left": (x - w / 2, y), "right": (x + w / 2, y),
    }[side]


def build_figure():
    fig, ax = plt.subplots(figsize=(11.3, 19))
    ax.set_xlim(0, 11.3)
    ax.set_ylim(0, 19)
    ax.axis("off")

    n_data = box(ax, FULL_X, 18.0, FULL_W, 1.3,
                 "データセットの収集・適格性確認・review-family同定（§6）\n"
                 "DTA 13／CDSR 69／協力者提供 約50／Chen et al. 2025 8,630（開発データ限定・D-21）",
                 COLOR_DATA)

    n_split = box(ax, FULL_X, 16.1, FULL_W, 1.5,
                  "review-family単位で開発データ／外部検証データに分割（§6.6, D-07）\n"
                  "family非分割・低汚染familyを外部検証に優先配置・両群にDTAと介入を含める\n"
                  "Chen et al. 2025由来familyは対象外化し開発データに固定配置（D-21）",
                  COLOR_DATA)
    arrow(ax, edge_point(n_data, "bottom"), edge_point(n_split, "top"))

    n_dev_h = box(ax, LEFT_X, 14.3, COL_W, 1.1,
                  "開発データ\n非Chen 33 family＋Chen 約8,630 family（開発限定）",
                  COLOR_DEV, weight="bold")
    n_val_h = box(ax, RIGHT_X, 14.3, COL_W, 0.9,
                  "外部検証データ（目標 ≥100 family）", COLOR_VAL, weight="bold")
    arrow(ax, (FULL_X - 1.2, edge_point(n_split, "bottom")[1]), edge_point(n_dev_h, "top"),
          connectionstyle="arc3,rad=-0.15")
    arrow(ax, (FULL_X + 1.2, edge_point(n_split, "bottom")[1]), edge_point(n_val_h, "top"),
          connectionstyle="arc3,rad=0.15")

    n_stage1 = box(ax, LEFT_X, 12.3, COL_W, 1.7,
                   "Stage 1：Chenサブサンプルによる探索的選択（§10.4）\n"
                   "領域層別抽出300 family（DTA45・その他60・介入195）\n"
                   "LLM判定 → 有病割合推定 → nested CVで\n"
                   "LLM構成・境界・監査規則・安全層を共同選択\n"
                   "→ 作業量下位5候補に絞り込み",
                   COLOR_DEV, fontsize=9)
    arrow(ax, edge_point(n_dev_h, "bottom"), edge_point(n_stage1, "top"))

    n_stage2 = box(ax, LEFT_X, 9.7, COL_W, 1.5,
                   "Stage 2：非Chen 33 familyでablation確認（§10.4）\n"
                   "Stage 1上位5候補を非Chenのみで再評価\n"
                   "基準を満たす中で作業量最小を採用\n"
                   "（全滅時はStage 1候補中最も安全側を採用）",
                   COLOR_DEV, fontsize=9)
    arrow(ax, edge_point(n_stage1, "bottom"), edge_point(n_stage2, "top"))

    n_lock = box(ax, LEFT_X, 7.3, COL_W, 1.1,
                 "戦略・カテゴリー閾値・LLM構成・ASReview設定・\n停止基準を外部検証開始前にロック",
                 COLOR_LOCK, weight="bold")
    arrow(ax, edge_point(n_stage2, "bottom"), edge_point(n_lock, "top"))

    n_val1 = box(ax, RIGHT_X, 7.3, COL_W, 1.1,
                 "ロック済み構成を適用：\nLLM判定 → 有病割合推定 → 適応型戦略\n"
                 "（LLM出力は事前固定 $O^{fix}$；D-17）",
                 COLOR_VAL)
    arrow(ax, edge_point(n_lock, "right"), edge_point(n_val1, "left"), label="ロック")

    n_val2 = box(ax, RIGHT_X, 5.6, COL_W, 0.9,
                 "familyごとに事前指定したprimary runの\n"
                 "$Se_{ij}$・$Y_{ij}=I(Se_{ij}\\geq 0.95)$ を算出（§12.1）",
                 COLOR_VAL)
    arrow(ax, edge_point(n_val1, "bottom"), edge_point(n_val2, "top"))

    n_val3 = box(ax, RIGHT_X, 3.9, COL_W, 1.0,
                 "主要解析：Clopper–Pearson片側95%\n下側信頼限界 $L_{95\\%}(\\pi)$ を算出（§15.2）",
                 COLOR_VAL)
    arrow(ax, edge_point(n_val2, "bottom"), edge_point(n_val3, "top"))

    n_decision = diamond(ax, RIGHT_X, 2.15, 4.6, 1.3,
                          "$L_{95\\%}(\\pi) > 0.90$？\n（主要成功基準／§12.1）", COLOR_DECISION)
    arrow(ax, edge_point(n_val3, "bottom"), edge_point(n_decision, "top"))

    n_met = box(ax, RIGHT_X, 0.55, 3.4, 0.9,
                "満たす\n主要成功基準を達成", COLOR_MET)
    arrow(ax, edge_point(n_decision, "bottom"), edge_point(n_met, "top"), label="Yes")

    n_unmet = box(ax, LEFT_X + 0.2, 0.55, 5.0, 1.0,
                  "満たさない\n目標未達を明記して結果を報告\n"
                  "（達成可能な検出力を提示。戦略の無効性とは同一視しない）",
                  COLOR_UNMET)
    arrow(ax, edge_point(n_decision, "left"), edge_point(n_unmet, "right"), label="No",
          connectionstyle="arc3,rad=0.15")

    fig.tight_layout()
    return fig


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fig = build_figure()
    fig.savefig(OUT_DIR / "study_flowchart.png", dpi=220, bbox_inches="tight")
    fig.savefig(OUT_DIR / "study_flowchart.svg", bbox_inches="tight")
    print(f"Wrote {OUT_DIR / 'study_flowchart.png'}")
    print(f"Wrote {OUT_DIR / 'study_flowchart.svg'}")


if __name__ == "__main__":
    main()
