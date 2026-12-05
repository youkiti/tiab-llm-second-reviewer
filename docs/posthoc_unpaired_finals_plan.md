# 評価2で2票がそろわなかった最終組み入れを AI が選んだか（結果を見た後に足す集計の定義）

2026-12-01。共著者（野間先生）の 2026-12-01 の指摘 4 の後半「2人分の判定がそろわなかった182報のうち Jev が何報を選んでいたか」に答えるための集計。評価2（`docs/experiment_plan_humanvotes.md`）の結果を見た後に足す集計で、計画どおりの結果とは分けて、原稿の Methods の「Analyses added after the results were seen」にそう書く。この文書は、集計を流して数を見る前にコミットする。

## 対象

- ベンチマーク：`simulation/results/humanvotes/bench/vembye2025`（`benchmark.json` の SHA-256 照合を通るもの）。対象レビューは AI の出力ファイル（`simulation/results/humanvotes-ai-20261008/scores/jev.jsonl.gz`・`qwen.jsonl.gz`）にある 10 レビュー。読み込みと検査は `experiments/tiab_exp/humanvotes/combine.py` の `read_inputs` と同じ。
- 最終組み入れ：`label_final == 1` のレコード（519）から、2026-11-02 の照合で別の文献と分かった 2 件（`campbell_class_size` の 13740475 と 13742619。`docs/vembye_data_audit.md` 6 節）を除いた 517。
- 2票がそろったもの：抄録段階の判定（`decision` が null でない票）がちょうど 2 つのレコード。`combine.py` の `two_votes` と同じ定義で、335 になるはず。
- そろわなかったもの：517 − 335 = 182。判定の数で 0・1・3 以上に分けて数える。除いた 2 件は 3 票なので、182 には入らない。

数が 517・335・182 にならないときは、集計を止めて原因を調べる（数を合わせるために定義を変えない）。

## AI が選んだかの規則

主解析と同じ：出力が 0.3 以上か、出力が取れなかった（`status` が `ok` でない）ものを、その AI が選んだとする。出力が取れなかったものは陽性として数え、その件数も別に示す。

## 数えるもの

182 報について、Jev が選んだ数、Qwen が選んだ数、どちらかが選んだ数（戦略4と同じ和集合）。それぞれを判定の数（0・1・3 以上）別とレビュー別にも示す。参考に、335 報の側の同じ数も並べる（335 報の Jev は 333、どちらかは 335 になるはずで、主解析の表3との照合に使う）。

## 使い方

原稿の評価2の結果に1文で足す（「2票がそろわなかった182報のうち、Jev は X、Qwen は Y を選んでいた」）。判定の基準は置かず、表2・表3の数と判定は変えない。数はこの集計の出力（`summary.json`）から写し、参照したファイルの SHA-256 とコミットを一緒に書く。

## 実行

```bash
cd experiments
PYTHONUTF8=1 python -m tiab_exp.humanvotes.unpaired --bench ../simulation/results/humanvotes/bench/vembye2025 --scores jev=../simulation/results/humanvotes-ai-20261008/scores/jev.jsonl.gz --scores qwen=../simulation/results/humanvotes-ai-20261008/scores/qwen.jsonl.gz --out ../simulation/results/humanvotes-ai-20261008/unpaired --markdown
```
