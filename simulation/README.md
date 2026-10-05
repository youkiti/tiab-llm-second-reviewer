# simulation/ — 合成データによる v0 シミュレータ

PROTOCOL.md 14.2（ストレステスト）の枠組みを、実テキスト・実LLM・ASReview を使わない**合成データ**で先行実装したもの。目的は、有病割合の推定（9.2）→カテゴリー選択（10.1）→残りの処理（10.2 の戦略と安全層）という流れを、総文献数 $N$・真の有病割合 $p$・LLM感度／特異度・監査標本数・ランキング性能を振って動かし、感度95%の達成率と人手作業量の関係を掴むこと。実データシミュレーション（14.1）の実装ではない。

**プロトコル v1.9（D-25）への対応状況**：v1.9 は感度の参照基準を最終組み入れに変更し、戦略の実行中に人手確認が返す判定（スクリーニング判定ラベル）と区別した。本シミュレータは 2 種類のラベルを持ち、`compare` の採点は最終組み入れ（参照基準ラベル）で行う（「2 種類のラベルと、人のスクリーニングを模したアーム」の節）。既定（`--inc-share 1.0`）では 2 つのラベルが一致する。この節より前の説明（`runner`・`summarize`・`optimize`）と、ラベルを 1 種類で扱っていた時期の試算結果での「適格」「感度」「$R$」は、スクリーニング判定ラベル（v1.9 の $R^{TA}$）に対するもので、v1.9 の主要評価項目の値ではない。

**プロトコル v1.11（D-27・D-28）との対応**：以下で「プロトコル外の参考アーム」と書いているアームの一部は、v1.11 で 11 章の副次比較（探索的）または 14.2 のストレステストに入った。対応は次のとおり。`llm_only_fixed`＝11 章の a。`hybrid_fixed`（`hybrid_cut_19`、`spot_n` 100）＝11 章の b。`score_rank_fixed`＝11 章の c（再生では Jev の出力値の順。18 章の人手確認対象を先に確認する）。`sample_threshold_fixed`＝11 章の d（標本でしきい値を決め、絞り込み後を記録済みの判定で全件人手確認する）。`calib_*` の 8 アーム＝14.2 の「11 章の d の変種」の表の全組み合わせ（`dual`／`llm`＝標本の判定方法、`exact`／`noisy`＝標本ラベル、`adj`／`union`＝絞り込み後の判定方法）。`single_human`・`dual_human`・`human_llm_union`・`human_llm_adjudicated`＝14.2 の人手判定の誤りを仮定したアーム。抄録の無いレコードは、再生では既定の `--missing as_is` でタイトルのみの判定を使う（18 章）。`--missing forced` は人手確認に回す感度分析（15.7 の 7）で、LLM-positive として扱い、絞り込みでは除外せず、しきい値の計算にも使わない。合成データには人手確認対象を作っていない（14.2 の抄録欠損率のグリッドは未実装）。未対応の点：`hybrid_fixed` の優先順位付けは固定の順位で、確認済みラベルでの学習（ASReview）は未接続。`hybrid_cut`（既定 19）と `spot_n`（既定 100）は 11 章の b に対応する。v1.15（D-32）では再検定を `spend` に固定し、ハイブリッドを 10.2 の提案戦略の候補にも加えた。検定なしに停止する経路には個別の統計的保証がない。

本ディレクトリの追加はプロトコル本文の変更を伴わない（PROTOCOL.md・DECISIONS.md・CHANGELOG.md は変更していない）。プロトコルが開発段階で確定するとしている規則は、すべて**パラメータ化した v0 の仮置き**として実装し、コードの docstring に「v0 placeholder」と該当節を明記している。

## 構成

```
simulation/
├── README.md                 # 本ファイル
├── .gitignore                # results/ と Python のキャッシュを除外
├── toy/
│   ├── srs_prevalence_toy.py            # 2026-10-01 の試算（閉形式。下記「試算」）
│   └── srs_prevalence_toy_output.txt    # その出力（固定）
├── tiab_sim/
│   ├── data/          # 現実寄りの集合に使う集計値（Chan et al. 2025 由来。下記「停止規則の比較」）
│   ├── synth.py       # 合成データ：ラベル・LLM判定（感度・特異度）・ランキングスコア（AUC指定。二正規／前半集中型）
│   ├── oracle.py      # event-log 型のラベル開示（14.1）。戦略側は reveal() 経由でしかラベルを見られない
│   ├── estimate.py    # 層別監査（9.2）・Beta-Binomial モンテカルロ区間（9.2 手順3）・区間によるカテゴリー選択（9.2・10.1）
│   ├── stopping.py    # 超幾何停止検定（10.2 安全層）：K0・最小標本数 m_min・検定の実行。累積標本の検定と、参考規則の順位付け順検定
│   ├── strategies.py  # 全件人手／LLM-positive 全件＋安全層（低）／ランキング＋安全層（中・高）。検定の時点・再検定・低カテゴリー手順は選択式
│   ├── human_arms.py  # 査読者の判定誤りをモデル化した参考アーム 4 つ（1 人・2 人・1 人＋LLM）
│   ├── calibrated_arms.py  # 無作為標本でしきい値を決めて絞り込む参考アーム 8 つ（下記「較正標本つきフィルター」）
│   ├── arms.py        # 1 run で比較する 12 アーム（11章の主要・副次比較の v0 版と参考アーム）
│   ├── runner.py      # シナリオグリッド（14.2）・seed（19章）・CSV 逐次追記・再開
│   ├── summarize.py   # シナリオ×アーム別の π̂・片側95%下限（Clopper–Pearson）・作業量
│   ├── optimize.py    # Optuna による v0 仮置きパラメータの多目的探索（下記「パラメータ探索」）
│   ├── readdepth.py   # 過去レビューから読了量を学習・校正する参考手順と、3 モデルによる順位の比較
│   └── compare.py     # 現実寄りの集合の上で停止規則の構成を対応比較し、R の層別に 3 つの基準で採点（下記「停止規則の比較」）
└── tests/             # pytest
```

## 実行方法

```bash
cd simulation
PYTHONUTF8=1 python -m pytest tests -q -p no:cacheprovider     # テスト
PYTHONUTF8=1 python -m tiab_sim.runner --grid smoke --reps 20 --out results/runs.csv   # 動作確認（3シナリオ）
PYTHONUTF8=1 python -m tiab_sim.runner --grid one_factor --reps 2500 --out results/runs.csv  # base case＋一因子変動（14.2）
PYTHONUTF8=1 python -m tiab_sim.summarize results/runs.csv --markdown  # 集計（results/summary.csv と Markdown 表）
```

- 依存は numpy・scipy（テストは pytest）。
- `results/` は git 管理外。CSV は 1 run（＝1 シナリオ×1 反復×1 アーム）1 行で逐次追記し、同じ出力先で再実行すると未実行分だけを足す（中断前提の設計）。再開時は、シナリオ ID の裏にある定義と master seed を変えないこと。
- 乱数は master seed 20260719（19章）から `SeedSequence(master, spawn_key=(crc32(scenario_id), 反復番号))` で導出し、子 stream をデータ生成と各アームに割り当てる。seed はシナリオ ID・反復番号・master seed だけで決まり、グリッド内の順序や絞り込みには依存しない。同じ反復の全アームは同じデータを共有する（対応のある比較、15.5）。
- `--arms` でアームの部分集合、`--scenario` でシナリオ ID の部分一致絞り込みができる。部分集合・絞り込みで走らせても、各 run の乱数列は全体実行時と同じ。

## 1 run の流れ

1. `synth.make_dataset`：$R=\max(1,\ \mathrm{round}(pN))$ 件を適格にし、LLM 判定を感度 $Se$・特異度 $Sp$ の独立ベルヌーイで生成、ランキングスコアを二正規モデル（適格 $\sim N(d,1)$、非適格 $\sim N(0,1)$、$d=\sqrt{2}\,\Phi^{-1}(\mathrm{AUC})$）で生成する。
2. アームごとに `Oracle.view()` で開示状態を新しくし、戦略は `LabelView.reveal(ids)` でだけラベルを得る（ラベル配列は view の属性に持たせない。テストで確認）。
3. 適応型アームは、監査（LLM-positive 層・LLM-negative 層からそれぞれ非復元単純無作為抽出。層が小さければ悉皆）→ Beta-Binomial モンテカルロ区間（10,000 draws）→ 区間全体でカテゴリー選択（単一カテゴリーならそれ、跨ぐなら安全順序上の最安全側）→ カテゴリーの戦略、の順に進む。
4. 戦略の最後は必ず安全層：未確認集合 $U$ から $m_{\min}$ 件を無作為に抜き、適格が 0 件なら停止（$H_0$：recall < 0.95 ⇔ 未確認集合に $K_0=\lfloor r/19\rfloor+1$ 件以上残る、を有意水準 5% で棄却）。適格が出れば確認を続ける。
5. `Oracle.evaluate`：感度・$Y=I(Se\ge0.95)$・ユニーク人手確認数・作業量割合を出す。

## アーム（11章との対応）

| アーム | 内容 | 11章 |
|---|---|---|
| `all_human` | 全件人手確認 | 主要比較1（基準） |
| `low_fixed` | LLM-positive 全件＋negative 層に安全層（非適応） | 副次「LLM-positive全件確認＋統計学的停止基準」 |
| `priority_fixed` | ランキング順に確認＋安全層（非適応） | 主要比較2（ASReview＋統計学的停止基準の v0 代替） |
| `adaptive_stratified` | 層別監査→区間→カテゴリー→戦略（提案手法） | 主要比較4 |
| `adaptive_srs` | 監査を全体からの単純無作為抽出に替えたもの。件数は層別監査が悉皆の切り詰め後に実際に抜く合計と同じ | v0 独自（推定段階の比較用） |
| `adaptive_oracle` | 真の有病割合カテゴリーを与えた適応型 | 副次「oracle 適応型戦略」 |
| `low_priority_fixed` | LLM-positive 全件→残りをランキング順に確認＋安全層（非適応） | 10.2 の低カテゴリー候補（「優先順位付けは補助」）の v0 版 |
| `llm_spot_fixed` | LLM-positive 全件→LLM-negative 層から固定件数（既定 100）を抜き取り、適格 0 件なら停止。出たら安全層に移る | **プロトコル外の参考アーム**（停止の根拠が LLM の感度に依存する。10.2 の 1・2 が採らない形） |
| `hybrid_fixed` | LLM-positive 全件＋陰性から `spot_n` 件（既定 100）を抜き取り。見つかった適格数が `hybrid_cut`（既定 19）以上なら残りをランキング順に確認＋安全層。未満なら `llm_spot_fixed` と同じ止め方 | v1.15 の 10.2 の候補（11 章 b と同じ手順）。検定なしの停止に個別の統計的保証はない |
| `llm_only_fixed` | LLM-positive だけを人手確認して停止（抜き取りも検定もしない）。感度は LLM の感度そのものになる | **プロトコル外の参考アーム**。11 章の診断的ベンチマーク「LLM 単独」に、LLM-positive の人手確認を付けた形 |
| `score_rank_fixed` | 18 章の人手確認対象を先に全件確認し、残りをスコアの降順に確認＋安全層。人手確認対象が無いデータでは `priority_fixed` と同じ手順（乱数列は別） | 11 章の c（v1.11。再生ではスコア＝Jev の出力値） |
| `sample_threshold_fixed` | 無作為順列の先頭 500 件（`calib_batch`）を確認し、標本内の適格（人手確認対象を除く）のスコアの最小値をしきい値にする。適格が無ければ 500 件ずつ追加。標本外は、人手確認対象と、スコアがしきい値以上の文献だけを確認して停止（安全層なし） | 11 章の d（v1.11） |

新しいアームは `ARMS` の末尾に足してある。アームごとの乱数列は並び順で決まるので、既存アームの結果は追加前と一致する（テストで固定値と照合している）。例外は v1.11 対応での `hybrid_fixed`・`llm_spot_fixed` の `procedure`・`n_tests`・`stopped_by_test` の数え方の変更（下の出力列の説明）で、確認した文献と感度・作業量は変わらない。

## v0 の仮置き（プロトコルが開発段階で確定するとしている事項）

| 事項 | v0 の置き方 | 確定する節 |
|---|---|---|
| LLM 構成 | 単一 LLM（感度・特異度）。union／多数決・FN 相関・反復は未実装 | 8.3・14.2 |
| 優先順位付け | 学習しない固定スコア（AUC 指定）。既定は二正規。前半集中型（`rank_shape="front_loaded"`：適格の一部を非適格と区別できない「難しい文献」にし、残りを上位に集める）を選べる。LLM 誤りとの依存は未実装 | 10・14.2 |
| 監査標本規則 | 層あたり既定 200 件、小規模層は悉皆、逐次追加なし | 9.2 手順4 |
| カテゴリー境界 | 既定 $c_1=0.5\%$・$c_2=5\%$（10.1 グリッドの中央）。グリッド 3×3 を one_factor に含む | 10.1 |
| グローバル安全順序 | 全件人手 > 低 > 中 > 高 | 10.2 の3 |
| 中・高の戦略 | 同一手順（候補集合の違いは未実装） | 10.2 |
| 停止検定のチェックポイント | 確認済みが $N$ の 5% 増えるごと。検定に入る条件は `trigger` で選ぶ：`plateau`（既定。直前区間で新規適格 0 件）、`every`（毎回）、`plateau_or_cheap`（plateau、または検定標本が 1 区間以下）、`window`（順位付け順の検定が通った時点。判定そのものは無作為標本の検定が行う） | 10.2 の1 |
| 停止検定の標本数・再抽出 | 最小標本数 $m_{\min}$。既定の `spend` は t 回目を水準 α／2^t（t＝1, 2, …）で、毎回その時点の未確認文献から新しい単純無作為標本を取り、陽性 0 件のときだけ棄却する。`redraw`・`cumulative`・`single` は過去の探索の再現用 | 10.2 の1（v1.15 で固定） |
| ハイブリッドの境目・抜き取り | 既定 `hybrid_cut=19`、`spot_n=100`。旧境目は再現用に指定可能 | 10.2・11章 b |
| 低カテゴリーの手順 | `low_procedure` で選ぶ：`llm_positive`（既定。LLM-positive 全件＋安全層）、`llm_positive_then_priority`（LLM-positive 全件→ランキング順＋安全層） | 10.2 |
| base case | $N=10{,}000$、$p=1\%$、$Se=0.95$、$Sp=0.90$、AUC 0.90、監査 200/200 | 14.2（開発データの中央値） |
| $R$ の丸め | 半分切り上げ（`round_half_up`）。プロトコルは丸め規則未定義 | 14.2 |
| 欠損・強制人手層 | 再生では出力なしは人手確認。抄録なしは既定 `as_is`（タイトルのみの判定）、`forced` は人手確認に回す感度分析。合成データの欠損グリッドは未実装 | 18章の1・15.7の7 |
| 読了量の候補・格子・特徴・延長 | A0・A1・A2、6 特徴、延長幅 100 は計画で固定し、調整する v0 の仮置きではない。`run_read_depth` は安全層を持たない reference rule outside PROTOCOL.md 10.2。他のレビューから与える読了量が必要なので、意図的に `ARMS` に加えず `readdepth` から実行する | `docs/experiment_plan_read_depth.md` 3 節 |

## 過去レビューによる読了量の校正

`python -m tiab_sim.readdepth <command>` は `docs/experiment_plan_read_depth.md` 3・4.1・7・10 節の固定手順を実行する。延長なし（window 0）が主、延長 100 件は補足。既存のアーム・構成には追加しない。

| コマンド | 入力・処理 | 出力 |
|---|---|---|
| `depth` | `--scores`、`--criteria-lengths`（`review,chars` CSV）、`--baseline-runs`、`--baseline-config`、`--baseline-arm`。必要読了量の計算より先に分割を固定 | `split.json`、`depths.csv`、`gate.json` |
| `fit` | 同じ `--scores`、`--out` と baseline の 3 引数。保存した分割と特徴を使い、主分割と別の 20 分割で学習・校正・評価。`--margin 0.05`、`--allowed-failures 11`、`--boot 2000`。`--ids` は未確認を数えるレコード ID の JSON リスト | `rounds.csv`、`reviews.csv`（主分割のみ）、`splits.csv`、`summary.json`、`manifest.json` |
| `tango` | `--n`、`--max-b`、`--max-c`、`--margin`。対応のある未達割合の差の片側 95% スコア上限 | 表示、`--out` 指定時は `tango_table.csv` |
| `rerank` | Jev の `--scores` と 2 つの `--other name=path`。共通レビューの ID を揃え、最大値・救済の順位を比較 | `rerank.csv`、`rerank_summary.json` |

共通の `--reviews-file` はレビュー ID のリスト、`--out` は出力ディレクトリ、`--markdown` は表の表示。master seed の既定は 20260719、`--threshold` は計画どおり 0.3 に固定する。`fit` は `depth` の凍結ファイルを上書きしない。基準文章のハッシュは `gate.json` から引き継ぎ、同ファイルがない場合は `--criteria-lengths` が必要。`gate.json` の `proceed` を確認してから `fit` を実行する。

## 留意点

- **旧 `redraw` の再抽出では第一種過誤が累積する。** 水準 5% の検定を繰り返す旧規則は、過去の探索の再現用に残す。v1.15 の既定は各検定に水準を配分する `spend` である。旧 smoke グリッドも再現のため `redraw` のままとする。
- **適格数が少ないと安全層は残りをほぼ全件要求する。** $r<19$ では $m_{\min}/U=95\%$（試算の表2）。この領域では優先順位付けや LLM で作業量は減らず、v0 の結果もそれを反映する。

## 出力列（`results/runs.csv`）

`scenario_id, n, p, se, sp, auc, n_pos, n_neg, c1, c2, draws, checkpoint_step, plateau_steps, safety_order, stop_rule, target_recall, alpha, trigger, retest, low_procedure, spot_n, rank_shape, hybrid_cut, inc_share, se_final, h_se, h_se_ta, h_sp, rho_hl, rho_hh, calib_batch, master_seed, rep, data_rep, arm, r, true_cat, est_lo, est_med, est_hi, sel_cat, sel_single, sel_spanned, audit_n, audit_census, tp, fn, sensitivity, y, y90, r_final, tp_final, sensitivity_final, y_final, y90_final, advanced, unique_human, workload_fraction, procedure, n_tests, stopped_by_test, exhausted, calib_n, calib_pos, calib_threshold, filtered_share, filter_sensitivity_final, elapsed_ms`

- `true_cat`／`sel_cat`：0＝低、1＝中、2＝高、3＝全件人手（fallback）。非適応アームは空。`sel_spanned` は区間が跨いだカテゴリー（`0|1` のように `|` 区切り）。
- `y`：感度 ≥ 0.95 なら 1（12.1）。`y90`：感度 ≥ 0.90 なら 1（参考）。どちらも評価の定義で、停止規則が使う `target_recall` には依存しない。`workload_fraction`：ユニーク人手確認数／$N$（監査・停止検定標本を含む。12.3）。
- `r`・`tp`・`sensitivity`・`y`・`y90` はスクリーニング判定ラベル、`r_final`・`tp_final`・`sensitivity_final`・`y_final`・`y90_final` は参照基準ラベル（最終組み入れ）での値。`advanced` は全文確認に進めた件数。人のスクリーニングを模したアームでは `workload_fraction` の分母が $2N$ になる（後述）。
- `audit_census`：監査が悉皆になった層の数（層別監査で 0〜2）。監査が LLM-positive 層の全件確認になっていないかを見るための列。
- `procedure`：その run が実際に通った手順の名前（`low`・`prioritized`・`llm_spot`・`sample_threshold` など）。`hybrid_fixed` では 11 章の b の 4 経路のどれか 1 つ：`hybrid_all_checked`（未確認の文献が残らずに終了。他の経路より優先して分類する）、`hybrid_cut_test`（境目以上で、停止検定により停止）、`hybrid_spot_test`（境目未満・抜き取りで適格を検出し、停止検定により停止）、`hybrid_spot_stop`（境目未満・抜き取り 0 件で、検定なしに停止）。抜き取りは `n_tests` に数えず、検定なしの停止は `stopped_by_test`＝0。`compare paths <出力先> --markdown` が経路別の件数・作業量・束ねた感度を出す（記述的な集計。経路は戦略が作る部分集団で、経路間の差を因果効果とは読まない）。`sample_threshold_fixed` は `calib_n`（標本の件数）・`calib_pos`（標本内の、しきい値に使える適格の数）・`calib_threshold`・`filtered_share`（確認せずに除外した割合）を出す。
- `calib_n`・`calib_pos`・`calib_threshold`・`filtered_share`・`filter_sensitivity_final` は較正標本つきフィルターのアームだけが持つ（ほかのアームは空欄。意味は後述）。
- 列を追加したので、追加前に書いた `runs.csv` への追記は見出しの不一致で拒否される。新しい出力先で実行する。

`summarize.py` はシナリオ×アームごとに `pi_hat`（$Y$ の平均）、`lcl95`（片側95% Clopper–Pearson 下限。`scripts/sample_size_power.py` と同じ式）、`premature_rate`、感度と作業量の平均・中央値、`stop_rate`・`exhausted_rate`、適応型アームでは `cat_agree_rate`・`danger_rate`（真より効率側のカテゴリーを選んだ割合）・`fallback_rate`・`single_rate`（9.3 の戦略選択3指標に対応）を出す。

## 試算（toy/）

`srs_prevalence_toy.py` は、パッケージを作る前に閉形式で確かめた 2 つの表を再現する（2026-10-01。`PYTHONUTF8=1 python srs_prevalence_toy.py`、約40秒）。

- 表1：全体からの単純無作為標本 $n_0$ 件で 9.2 の区間が真のカテゴリーに収まる確率（$N$×$p$×$n_0$）。$p\le1\%$ では $n_0$ が $N$ の 10〜30% 必要で、LLM 層別監査が要る理由になる。
- 表2：停止検定に必要な標本の割合 $m_{\min}/U$（発見済み適格数 $r$ の関数。$U$ にほぼ依存しない）。$r<19$ で 95%、$r=100$ で 39%、$r=1{,}000$ で 5.5%。

パッケージの `stopping.k0`・`m_min` と `estimate.beta_binomial_interval` は、テストでこの試算の関数と一致することを確認している。

## パラメータ探索（`tiab_sim/optimize.py`、Optuna）

v0 の仮置きパラメータを総当たりでなく Optuna で探索する。プロトコル 10.3 が「制約付き最適化により選択」とだけ定めている内側の探索手段に相当し、探索空間は 10.1 の事前登録グリッドと v0 の仮置きに限る。合成レビュー上で回す分は「規則の形を探る予備研究」であり、プロトコルの選択そのもの（開発データ上、10.4）でも、10.3 の nested CV による選択手続きの評価でもない。実データの選択に使う場合は、探索法（サンプラー・trial 数・seed・停止規則）を外部検証前に固定して記録する（17 章）。

```bash
cd simulation
pip install optuna
PYTHONUTF8=1 python -m tiab_sim.optimize --k 200 --trials 200 --holdout 0.3 --out results/optuna                  # 既定：グリッドを無作為順で前から（重複なし）
PYTHONUTF8=1 python -m tiab_sim.optimize --k 200 --trials 200 --holdout 0.3 --out results/optuna_tpe --sampler tpe  # TPE（多目的ベイズ最適化。小さな離散空間では重複が多い）
```

流れ：

1. **開発集合の凍結**：14.2 の範囲（N 500〜50,000・p 0.1〜30% は対数一様、感度・特異度 0.80〜0.99・AUC 0.75〜0.95 は一様）から合成レビュー K 件を 1 回だけ抽出し、`dev_set.csv` に固定する（10.4 Stage 1 がサブサンプルを 1 回抽出して固定するのと同じ流儀）。先頭 (1−holdout) を探索用、残りを holdout にする。この事前分布は 14.2 の範囲を独立に混ぜたストレス混合であり、実レビューの分布の推定ではない。約 4 分の 1 のレビューは適格数 R≤18 で、そこでは停止検定が残りの 95% を要求するため、どの構成でも作業量はほぼ 1 になる（結果の読み方に注意。R≥19 層別は `reviews.csv` から出せる）。
2. **1 trial**：探索空間から 1 組を選び、探索用レビュー全件で `adaptive_stratified` を走らせ、作業量平均と premature 率（1−π̂）を目的にする。seed は runner と同じ規則（scenario_id・反復番号）で、監査・区間・停止検定は用途別の乱数列（19 章）なので、全 trial が同じレビュー・同じデータ実現値で評価され、監査件数だけが違う候補は停止検定の乱数も共有する。監査は 1 つの並べ替えの先頭を取るので、件数の違う監査は入れ子になる。
3. **Pareto 前線**：`pareto.csv`（同一構成はまとめて `multiplicity` を付ける）と Markdown 表。
4. **選択**：完了 trial のうち探索用レビューでの片側 95% Clopper–Pearson 下限 > 0.90 を満たす中で作業量最小（同点は premature 率、次に trial 番号。v0 の同点規則で、15.3 の「1 ポイント以内は同等→単純さ→費用」ではない）。1 件も満たさなければ premature 率最小を選び `feasible=false` と記録する（10.4 手順 6 の「上位候補のうち作業量最大」とは異なる v0 の仮置き）。この「探索用での実行可能」は選択のフィルタであり、選んだ後の保証ではない（同じ結果で探索と選択をしているため）。
5. **再評価**：選ばれた 1 組を 3 通りで再評価する。`holdout`＝探索に使っていないレビュー（rep=0）、`train_recheck_streams`＝探索用レビューと同じデータで監査・停止検定の乱数だけ新しく（rep=1, data_rep=0）、`train_recheck_data`＝探索用レビューの特性でデータ実現値も新しく（rep=1）。あわせて holdout で 6 アーム全部を対応比較する（`holdout_arms`）。

探索用レビューは **29 件以上**必要（全件成功でも片側下限は $0.05^{1/n}$ で、$n<29$ では 0.90 を超えられない。`docs/statistical_appendix.md` 2 節）。holdout 60 件なら許容失敗は 1 件で、58/60 でも基準を満たさない。holdout の合否だけで過学習を断じず、差と不確実性を見る。

中断再開：study は `study.db`（sqlite）に、サンプラーの状態は trial ごとに `sampler-<study名>.pkl` に原子的に保存され、同じ `--out` と `--study-name` で再実行すると `--trials` 件を追加する。実験の指紋（開発集合・holdout・seed・探索空間・サンプラー）を study に記録し、違う条件での再開は拒否する。サンプラーの保存が trial 数や Optuna の版と合わないときも拒否し、`--fresh-sampler` で新しいサンプラー（seed をずらす）から続けられる。`--sampler tpe` では同じ構成が再提案されることがあり（2026-10-01 の 200 trial では 134 件、67% が重複）、そのときは再評価せず保存済みの値を返して `duplicate_of` に記録する（提案数と実評価数・異なる構成数は `selected.json` に分けて出す）。既定のグリッド無作為順では重複は出ず、同じ 200 trial で TPE と同等の選択に着いたので既定にした。journal ファイル保存は Windows の権限（symlink）で失敗するため使わない。

探索空間（v0）：

| パラメータ | 候補 | 出所 |
|---|---|---|
| 監査件数 n_pos・n_neg | 50・100・200・300・500（層ごと） | 9.2 手順4 の仮置き |
| 境界 c1 | 0.2%・0.5%・1% | 10.1 グリッド |
| チェックポイント幅 | N の 2%・5%・10% | 10.2 の1 の仮置き |
| plateau 回数 | 1・2・3 | 同上 |
| 安全順序 | 全件人手>低>中>高、全件人手>中>低>高 | 10.2 の3 の仮置き |

境界 c2 は 5% に固定（v0 では中・高が同じ手順なので c2 は結果に効かない。中・高が分かれたら探索空間に戻す）。異なる構成は 1,350 通り。

出力：`dev_set.csv`、`manifest.json`（指紋・サンプラー・seed・版・git revision）、`trials.csv`（全 trial。`train_feasible`・`duplicate_of`・`is_pareto`）、`pareto.csv`、`reviews.csv`（実評価のレビュー単位の結果と再評価・比較アームの行）、`selected.json`（選択・3 通りの再評価・holdout の 6 アーム・件数・provenance）。

留意点：目的の第 2 軸（premature 率）は固定件数では下限と同じ情報で、安全側の情報を足していない。前線を描く用途と、全 trial で 0 のときの退化に注意。停止検定を繰り返す v0 の規則では個々の 5% 水準が全体の保証にならない（「留意点」節）。

## 停止規則の比較（`tiab_sim/compare.py`）

2026-10-01 の探索で、提案手法の人手作業量は全件人手の 0.88 にとどまった。原因は戦略ではなく安全層の算術にある：停止検定が要求する標本は残りの $1-0.05^{1/K_0}$（$K_0=\lfloor R/19\rfloor+1$）で、$R\le18$ では 95% になる。`compare.py` は、プロトコルの安全層と、それを動かした参考規則を、同じ合成レビューの上で比べる。**参考規則はプロトコルの改訂案ではない。** 安全層の形を変えるかどうかの材料を作るためのものである。

```bash
cd simulation
PYTHONUTF8=1 python -m tiab_sim.compare run --k 200 --r-multiplier 1 --out results/compare_m1   # 全構成×全アーム
PYTHONUTF8=1 python -m tiab_sim.compare summarize results/compare_m1 --markdown                 # R の層別・3 基準
PYTHONUTF8=1 python -m tiab_sim.compare pairs results/compare_m1 --reference all_human --markdown  # 対照アームとの対応比較（差と 95% 区間）
```

**レビュー集合（現実寄り、v0 の仮置き）**：適格数 $R$ を Chan et al. 2025（*Research Synthesis Methods* 16(2):308–322、Mendeley DOI 10.17632/7sgmg89zb6.1、CC BY 4.0。D-21 の開発データ）の経験分布から、総文献数 $N$ を同データで検索を再実行した 22 レビューの候補件数から、独立に抽出する。$R/N$ が 14.2 の上限 30% を超える組は両方引き直す。LLM 感度・特異度・AUC は探索と同じ範囲の一様分布。集計値は `tiab_sim/data/` に同梱している（2026-10-01 に `Cochrane-bench` の `data/chen/processed/` から集計）。

- `chen_r_counts.csv`：3 値ラベルを持つ 8,608 レビューについて、$R$＝included＋excluded_fulltext（全文確認に進んだ件数）の値ごとのレビュー数。中央値 17、$R=0$ が 334、$1\le R\le18$ が 4,153。$R=0$ は抽出しない（感度が定義できない。12.1）。
- `chen_manual_search_n.csv`：22 レビューの $N$（690〜49,162、中央値 3,097）。
- この $R$ は Cochrane の掲載リストからの再構成で、実際に全文確認へ進んだ件数より少ない可能性が高い。`--r-multiplier`（1・2・3）で $R$ を整数倍した集合を作れる。3 値ラベルのレビューの $N$ は再構成された候補プールで検索規模を表さないため使っていない。

**構成（`CONFIGS`）**：構成を替えても `scenario_id` は変えないので、全構成が同じデータと同じ乱数列を共有する（15.5 の対応比較）。

| 構成 | 内容 | 位置づけ |
|---|---|---|
| `protocol_v0` | 旧既定（無作為標本の検定、目標 0.95・水準 0.05、plateau、`redraw`、区間 5%、`hybrid_cut=50`） | 過去の探索の再現用 |
| `protocol_window` | 区間 2%、検定に入る時点を順位付け順の検定で決める | 旧 `redraw` の探索の再現用（時点の仮置き） |
| `protocol_window_cum` | 上に加え、累積標本で検定 | 旧累積標本の探索の再現用 |
| `relaxed_90_05`・`relaxed_95_10`・`relaxed_90_10` | `protocol_window_cum` の目標 recall・水準を緩めたもの | **プロトコル外の参考規則** |
| `ranked_window` | 追加の無作為標本を取らず、順位付け順に確認した直近分を標本とみなして検定（Callaghan & Müller-Hansen 2020 の原法）。順位付けが無作為より悪くないことが前提 | **プロトコル外の参考規則**（10.2 の 1 は無作為抽出版に統一している） |
| `hybrid_cut_19`・`_50`・`_100`・`_200` | `hybrid_fixed` の境目（見つかった適格数）だけを替える。ほかのアームは `protocol_v0` と同じ結果になる | 旧 `redraw` での探索の再現用。境目 19 の手順は v1.15 の 10.2 の候補（11 章 b）。検定なしの停止に個別の統計的保証はない |
| `protocol_single`・`protocol_spend` | `protocol_v0` の再検定の規則だけを替える（1 回だけ検定して不成立なら全件確認／j 回目を水準 α／2^j で検定） | `single` は再現用、`spend` は v1.15 の規則。どちらも旧境目 50 を保持 |
| `protocol_cumulative` | `protocol_v0` の再検定だけを累積標本に替える | 過去の探索の再現用 |
| `bounds_<c1>_<c2>` | c1＝0.002・0.005・0.01 × c2＝0.02・0.05・0.1（既定 0.005・0.05 を除く 8 構成） | 10.1 の境界グリッドの v0 仮置き。10.2 の戦略は同じ |
| `audit_100`・`audit_500` | 監査標本数を各層 100・500 件に替える | 9.2 step 4 の v0 仮置き。10.2 の戦略は同じ |
| `protocol_v115` | `spend`、`hybrid_cut=19`（抜き取り 100） | v1.15 の既定（10.2・11章 b） |
| `protocol_spend_exact`・`protocol_v115_exact` | `spend_exact`、境目はそれぞれ 50・19 | 10.2 の外の参考比較（実験計画 5 節） |
| `protocol_confseq`・`protocol_v115_confseq` | `confseq`、境目はそれぞれ 50・19 | 10.2 の外の参考比較（実験計画 6 節・付録 B） |

`protocol_v0` とほかの既存構成名は、以前の数値を再現できるよう、再検定と境目を v1.15 より前の値に固定している。`runner` の既存グリッド・`optimize`・`stoperror` は共通の `BASE`（`redraw`・50）を保持し、`questions stoprule` の既存規則名も旧構成を参照する。

`--se-range LO,HI` で LLM 感度の範囲だけを替えた集合を作れる（$N$・$R$ の並びは変わらない）。LLM の感度に頼る手順の成績はこの仮定でほぼ決まるので、`llm_spot_fixed`・`hybrid_fixed` の数値を読むときは必ず範囲を併記する。使った範囲は `manifest.json` の `prior` に残る。

**採点**：`summarize` は構成×アーム×$R$ の層（全体、1–18、19–49、50–99、100–199、200 以上）ごとに次を出す。

- (a) `pi95`・`pi95_lcl`：$Y=I(Se\ge0.95)$ の割合と片側 95% Clopper–Pearson 下限。**プロトコルの主要基準（12.1）はこれだけ。**
- (b) `pooled_sensitivity`・`pooled_lcl`：全レビューを束ねた感度（$\sum TP/\sum R$）と、レビュー単位 bootstrap（2,000 回）の 5 パーセンタイル。参考。12.1 は主要基準が束ねた感度の下限ではないと明記している。
- (c) `pi90`・`pi90_lcl`：$I(Se\ge0.90)$ の割合と下限。参考。
- 作業量：`mean_workload`（レビュー平均）、`weighted_workload`（文献数で重み付け）、`mean_floor`（理論下限 $(R+m_{\min}(N-R,K_0))/N$：完全な順位付けで適格を全部見つけ、検定が 1 回で通る場合）、`mean_excess`（下限との差）。
- `guaranteed_rate`：`hybrid_fixed` で保証する側に進んだレビューの割合（ほかのアームは空欄）。

**対照アームとの対応比較（`pairs`）**：15.5 の「同一レビュー・同一条件の対応のある比較、推定重視」に合わせ、構成ごとに各アームを対照アーム（既定 `all_human`）と比べる。優越性の検定や p 値は出さない。出力 `pairs.csv` は構成×アーム×$R$ の層ごとに次を持つ。

- `diff_workload`：作業量割合のレビュー単位の差（アーム−対照）の平均と、レビュー単位 bootstrap（2,000 回）の両側 95% 区間（`_lo`・`_hi`）。
- `records_saved`：対照より減った人手確認件数の平均と区間。割合だけでなく絶対件数でも読むための列。
- `diff_sensitivity`：感度の差（アーム−対照）の平均と区間。
- `pi95`・`pi90`・`pooled_sensitivity`（とその下限）：`summary.csv` と同じ値。`miss_rate90`：感度 90% 未満のレビューの割合。

合成データでは 1 レビュー 1 反復なので、再抽出の単位はレビューである（15.2 の本番解析は review-family 単位）。
出力：`set.csv`（凍結した集合）、`manifest.json`（k・倍率・seed・事前分布の範囲・構成・アーム・集計ファイルの sha256、実行ごとの git revision と版。`prior` を持たない古い出力先への追記は拒否する）、`runs.csv`（1 行＝構成×レビュー×アーム。逐次追記し、同じ出力先で再実行すると欠けている分だけ足す。集合や構成が違う再実行は拒否する）、`summary.csv`、`pairs.csv`。

## 2 種類のラベルと、人のスクリーニングを模したアーム

**2 種類のラベル**（プロトコル v1.9、D-25）：レコードごとに、スクリーニング判定ラベル（戦略の実行中に人手確認が返す「全文確認に進めるか」。`labels`、件数 `r`＝$R^{TA}$）と、参照基準ラベル（最終組み入れ。`final`、件数 `r_final`＝$R$）を持つ。戦略は従来どおりスクリーニング判定ラベルだけを見る。採点（`compare summarize`・`pairs` の `pi95`・`pi90`・`pooled_sensitivity`・`mean_sensitivity`、$R$ の層別）は参照基準ラベルで行い、スクリーニング判定ラベルでの値は `pi95_ta`・`pooled_sensitivity_ta` に出す（15.7 の 8 の感度分析に対応）。

- 合成データ：`--inc-share`（既定 1.0）で、スクリーニング判定ラベルで陽性の文献のうち最終組み入れとなる割合を指定する（14.2 のグリッドは 0.2・0.33・0.5・1.0）。`--se-final` で、最終組み入れ文献に対する LLM 感度だけを変えられる。既定（1.0）では 2 つのラベルは一致し、従来の結果と同じになる。
- `advanced_share`：全文確認に回る文献の割合（アームが「進める」とした件数／$N$）。タイトル・抄録段階の作業量には入らない後工程の負担を見るための列。
- `mean_floor` はスクリーニング判定ラベルの件数で計算する（停止検定がそのラベルで動くため）。

**人のスクリーニングを模したアーム**（`tiab_sim/human_arms.py`。**プロトコル外の参考アーム**）：既存のアームは、人手確認が記録済みの判定をそのまま返す（判定誤りが無い）。次の 4 アームは、査読者が自分で判定して誤りうるものとしてモデル化する。

| アーム | 全文確認に進める文献 | 人の判定の延べ件数 |
|---|---|---|
| `single_human` | 査読者 1 が「進める」とした文献 | $N$ |
| `dual_human` | 2 人のどちらかが「進める」とした文献 | $2N$ |
| `human_llm_union` | 査読者 1 または LLM が positive とした文献 | $N$ |
| `human_llm_adjudicated` | 査読者 1 が進めた文献と、LLM が positive で査読者 1 が除外した文献のうち査読者 2 が進めた文献 | $N$＋食い違いの件数 |

- **作業量の単位**：`workload_fraction`＝人の判定の延べ件数／$2N$。「2 人で全件を判定する」が 1.0 になる。既存のアームの値は、人手確認 1 件を 2 人の合議として数えた場合と一致する。
- **査読者の判定**（`HumanParams`。14.2）：1 人の査読者が「進める」と判定する確率を、最終組み入れ文献 `h_se`（既定 0.87）、スクリーニング判定ラベルのみ陽性の文献 `h_se_ta`（14.2 は `h_se` と同じ値に固定。既定 0.87）、それ以外 `1 - h_sp`（既定 `h_sp`＝0.80）とする。既定値は 14.2 の base case で、0.87 と 0.80 は Gartlehner et al. 2020（J Clin Epidemiol 121:20-28）の単独スクリーニングの感度 86.6%・特異度 79.2% に基づく（原文との照合は `docs/factcheck-single-reviewer-20261001.md`）。査読者と LLM の誤りの相関 `rho_hl`、査読者どうしの相関 `rho_hh` は、ガウスコピュラの潜在相関として与える（14.2 の「相関あり」は 0.5・0.25）。2026-10-01 の v1.11 対応より前の結果は `h_sp`＝0.95 で作ったものである。
- `dual_human` は `all_human` と異なる。`all_human` は記録済みの合議後判定を返すので、定義上感度 1 になる。
- 指定は `compare run`・`compare replay` の `--h-se`・`--h-se-ta`・`--h-sp`・`--rho-hl`・`--rho-hh`。`--h-se-ta` は省略すると `--h-se` と同じ値になる（違う値を指定すると 14.2 のグリッドの外になる）。値は `set.csv` と `manifest.json` に残り、違う値での再開は拒否する。

## 較正標本つきフィルター（`tiab_sim/calibrated_arms.py`）

**プロトコル外の参考アーム**（10.2 に対応する規則は無い。標本件数・追加規則・しきい値の決め方・判定誤りの入れ方はすべて v0 の仮置き）。レビューごとに無作為標本を人が判定し、その結果でモデルのスコアのしきい値を決め、しきい値未満の文献を誰も読まずに除外する手順を模す。

1. **較正標本**：文献を無作為な順に並べ、先頭 `calib_batch` 件（既定 500。$N$ がそれ以下なら全件）を人が判定して標本のラベルを作る。標本に適格が 1 件も無ければ、同じ順のまま `calib_batch` 件ずつ足し、適格が出るか全件を読み終えるまで続ける。
2. **しきい値**：標本の適格のうち最小のスコア（標本内の感度が 100% になる最大のしきい値）。
3. **絞り込み**：標本に入らなかった文献のうち、スコアがしきい値未満のものを除外する。
4. **残りの判定**：しきい値以上の文献を、査読者 1 人と LLM（`llm_positive`。再生では `--threshold` 以上）で判定する。

アーム名は `calib_<較正の方法>_<標本ラベル>_<残りの読み方>` で、2×2×2 の 8 通り。

| 部分 | 値 | 内容 | 人の判定の延べ件数 |
|---|---|---|---|
| 較正の方法 | `dual` | 査読者 2 人が標本を判定。どちらかが「進める」とすれば適格 | 標本 1 件につき 2 |
| | `llm` | 査読者 1 人と LLM が標本を判定。査読者 1 が進めた文献と、LLM が positive で査読者 1 が除外した文献のうち査読者 2 が進めた文献を適格とする（`human_llm_adjudicated` と同じ規則） | 標本 1 件につき 1 ＋食い違いの件数 |
| 標本ラベル | `exact` | 標本の判定に誤りが無い（査読者の判定＝スクリーニング判定ラベル） | |
| | `noisy` | 標本の判定に `HumanParams` の判定誤りを入れる | |
| 残りの読み方 | `adj` | 査読者 1 が進めた文献と、LLM が positive で査読者 1 が除外した文献のうち査読者 2 が進めた文献を全文確認へ | 残り 1 件につき 1 ＋食い違いの件数 |
| | `union` | 査読者 1 または LLM が positive とした文献を全文確認へ | 残り 1 件につき 1 |

- 残りの判定には、標本ラベルが `exact` のアームでも `HumanParams` の判定誤りを入れる。`exact` では標本内の文献に限って査読者 1・2 の判定をラベルそのものに置き換えるので、`exact` と `noisy` の差には、しきい値への影響に加えて、標本内の文献を誤りなく拾う効果と、標本内で裁定に回る件数の違いが含まれる。
- 標本内の文献は、標本のラベルで適格とされたものを全文確認へ進める。
- 作業量は人のスクリーニングを模したアームと同じ単位（人の判定の延べ件数／$2N$。較正標本と食い違いの解決を含む）。
- 同じ反復の 8 アームは同じ無作為順を使う（追加が起きた標本は、起きなかった標本を延長したもの）。この乱数列は master seed・シナリオ ID・反復番号から別系統で導出し、既存アームの乱数列は変えていない。
- 追加の出力列：`calib_n`（標本件数）、`calib_pos`（標本内で適格とされた件数）、`calib_threshold`（しきい値。標本に適格が無いまま全件を読んだ場合は空欄）、`filtered_share`（読まずに除外した文献の割合）、`filter_sensitivity_final`（最終組み入れ文献のうち、標本に入ったかしきい値以上だったものの割合。査読者の誤りと無関係に、絞り込みが残す感度の上限）。
- `noisy` では、標本内の非適格を誤って「進める」とした文献が 1 件でもあると、その文献のスコアがしきい値になる。既定の特異度 0.95 では 500 件の標本にそうした文献が数十件入るので、しきい値はほぼ最小のスコアまで下がる。結果を読むときは `--h-sp` の値を併記する。
- 合成データでは、スコア（`auc` で指定）と LLM 判定（`se`・`sp` で指定）をラベルごとに独立に生成している。再生では両方が同じモデル出力から決まる。
- 再生では、しきい値の決定と絞り込みに、モデルが返した確率そのもの（`Dataset.filter_score`）を使う。順位付け用のスコアには同点を崩す微小な乱数が足してあるので、それで切ると、しきい値と同じ確率の文献が偶然で除外される。しきい値と同じ確率の文献はすべて残す。
- 指定は `compare run`・`compare replay` の `--calib-batch`。値は `set.csv` と `manifest.json` に残る。

**1 レビューあたり複数回の反復（`--reps`、`compare reps`）**：無作為標本の引き直しによる変動を見るために、`compare run`・`compare replay` に `--reps K` を付けると、反復 0〜K−1 を同じ `runs.csv` に書く（再生では反復ごとに同点の崩し方と査読者の判定を引き直す）。反復数は `manifest.json` に残り、違う反復数での再開は拒否する。複数反復の出力は `summarize`・`pairs` では集計できない（1 レビュー 1 反復を前提にしているため）。代わりに `compare reps` を使う。

```bash
cd simulation
PYTHONUTF8=1 python -m tiab_sim.compare replay --scores <スコアファイル.jsonl.gz> --threshold 0.3 --reps 200 --configs protocol_v0 \
  --arms all_human,llm_only_fixed,single_human,dual_human,human_llm_union,human_llm_adjudicated,calib_dual_exact_adj,calib_dual_exact_union,calib_dual_noisy_adj,calib_dual_noisy_union,calib_llm_exact_adj,calib_llm_exact_union,calib_llm_noisy_adj,calib_llm_noisy_union \
  --out results/calib_jev
PYTHONUTF8=1 python -m tiab_sim.compare reps results/calib_jev --markdown
```

`reps.csv` は構成×アームごとに 1 行。単位はレビューで、反復はレビュー内で平均してから扱う。優越性の検定や p 値は出さない（15.5）。プロトコルの主要基準（12.1）による採点ではなく、参考の集計である。

- `mean_workload`・`mean_sensitivity`：レビュー内平均のレビュー間平均。`_lo`・`_hi` はレビュー単位 bootstrap（2,000 回）の両側 95% 区間。感度は最終組み入れに対する値。
- `pooled_sensitivity`：全 run を束ねた感度（$\sum TP/\sum R$）。`miss_rate95`・`miss_rate90`：感度が 95%・90% に届かなかった run の割合（レビュー内の割合のレビュー間平均）。`advanced_share`：全文確認に回る文献の割合。
- `mean_calib_n`・`median_calib_threshold`・`mean_filtered_share`・`mean_filter_sensitivity`：較正の列の run 単位の平均（しきい値は中央値）。`no_filter_rate`：1 件も除外しなかった run の割合。

## 実データの再生（`tiab_sim/replay.py`、`compare replay`）

合成データの代わりに、**実レビューのレコード・最終組み入れラベル・実モデルの出力**を再生してアームを走らせる。モデルが返した組み入れ確率を、LLM 判定（しきい値以上を positive）と優先順位付けの順位の両方に使う。同点は乱数で崩す（確率が 2 桁で、ファイルの並び順に元の検索の情報が残りうるため）。

```bash
cd simulation
PYTHONUTF8=1 python -m tiab_sim.compare replay --scores <スコアファイル.jsonl.gz> --threshold 0.3 --out results/replay_jev   # 全構成×全アーム
PYTHONUTF8=1 python -m tiab_sim.compare summarize results/replay_jev --markdown
PYTHONUTF8=1 python -m tiab_sim.compare pairs results/replay_jev --reference all_human --markdown
```

- **入力**：gzip の JSON Lines。1 行 1 レコードで `id`（一意の文字列）・`review`（文字列）・`label`（最終組み入れなら 1、他は 0）・`p`（組み入れ確率 0〜1 または JSON `null`）・`has_abstract`（真偽値）を持つ。任意の `label_ta`（0/1）は全文確認に進める判定で、全行にあるか全行に無いかを統一する。`label=1, label_ta=0` はエラー。`status` は情報用で無視する。NaN・Infinity・文字列・範囲外の `p` はエラー。ファイルは同梱せず、パスで渡す。
- **最初の入力**：`titan-sr-jev-replication` の `scores/jev-1.13.0_v1.jsonl.gz`（TypeSafe `jev-1.13.0`。Chan et al. 2025 の再検索 22 レビュー、142,504 レコード、最終組み入れ 768 件）。この 22 レビューは Chan 由来なので開発データである（D-21）。
- **ラベル**：`label_ta` があれば人手確認はこの判定を返し、最終組み入れ `label` は採点だけに使う。無ければ両方を `label` とする（従来の入力との互換）。
- **抄録の無いレコード**：既定（`--missing as_is`）ではタイトルのみのモデル判定をそのまま使う（v1.15、18 章の 1）。`--missing forced` は人手確認対象とする感度分析（15.7 の 7。LLM-positive とし、絞り込みでは除外しない）。2026-10-01 の v1.11 対応より前の結果は `as_is` 相当である。`--reps` を付けない実行は 1 レビュー 1 反復で、アルゴリズム側の乱数（監査・停止検定の標本）による変動を平均していない。22 レビューでは、全レビュー成功でも π の片側 95% 下限は 0.873 にとどまる（$0.05^{1/22}$）。
- **有効な出力の無いレコード**：`p=null` は除外せず、両方の `--missing` モードで強制人手確認対象とする（18章の2〜4）。順位・フィルター用には 1.0 を代入し、しきい値の学習から除く。モデルの記述指標 `se`・`sp`（スクリーニング判定）、`se_final`・`auc`（最終組み入れ）は有効出力だけで計算する。
- **強制人手層と監査**：`adaptive_stratified`・`adaptive_srs` は強制人手層を先に全件確認し、その陽性数を悉皆値として推定に加える（9.2 steps 1–3）。監査は残りのレコードだけから抽出し、`audit_n`・`audit_census` に強制人手層を含めない。全体の分母は全レコード数のままで、作業量には強制確認も一度ずつ数える。
- **感度が定義できないレビュー**：最終組み入れが 0 件なら最終ラベルの感度・成功指標は空欄、スクリーニング陽性が 0 件ならそのラベルの指標も空欄とする。集計の感度・成功率・信頼下限には評価可能なレビューだけを使い、作業量には全レビューを使う。`reviews` は全件数、`reviews_final` は最終組み入れが 1 件以上の件数、`summary.csv` の `reviews_ta` はスクリーニング陽性が 1 件以上の件数。最終組み入れ 0 件は `all` 層だけに入る。空層ではこれら追加件数欄も空欄。
- **確認済み ID の保存・集計**：`compare replay --save-checked` は `LabelView` で確認したスコアファイルの ID を `checked.jsonl.gz` に、レビュー別の全 ID を `checked_reviews.json` に保存する（既定は保存しない）。乱数列は変えない。人手誤り・校正アームは `LabelView` を使わないため記録しない。再開時に保存の有無は変更できない。`python -m tiab_sim.questions checked --runs <再生出力先> --ids <ID配列.json> --markdown` は構成・アーム別、ハイブリッドではさらに経路別に、対象・確認済み・未確認の件数と該当レビュー数を出す。複数反復の文献数は各 run の延べ件数、レビュー数は重複なし。対象レビューにない ID は `not in this run` として別に表示する。
- **レビューの選択**：`--reviews-file PATH` で 1 行 1 レビュー ID の UTF-8 ファイルを渡せる（空行は無視）。スコアファイルの初出順で対象だけを再生し、存在しない ID はエラー。`manifest.json` はスコアファイル名・sha256・しきい値・レビュー数・レコード数に加え、`reviews_file`（ファイル名）・`reviews_file_sha256`（未指定なら両方 null）、`label_ta`（入力にあるか）、`records_no_output`（対象レビューの null 出力件数）を記録する。
- **以前の出力との互換性**：manifest のキーが増えたため、この変更より前に作った出力ディレクトリへの再開はできない。新しい出力先を使う。`--missing forced` の `adaptive_stratified`・`adaptive_srs` は強制人手層を監査から分けたため、以前の結果と異なる。

## 停止検定を繰り返す手順の誤り（`tiab_sim/stoperror.py`）

PROTOCOL.md 10.2 の 1 は v1.15 で、レビュー内の t 回目の検定を水準 α／2^t とする `spend` に固定した。旧規則の合成データでの誤停止率の探索も再現できるように残す。

**再検定の規則**（`StrategyParams.retest`。`spend` が v1.15 の既定、旧規則は過去の探索の再現用、新規則は参考比較）：

| `retest` | 内容 |
|---|---|
| `redraw`（再現用） | 検定が不成立なら確認を続け、次の検定で新しい標本を水準 α で引き直す |
| `cumulative` | 1 つの無作為順列を延長していく（`stopping.cumulative_test`） |
| `single` | 検定は 1 回だけ。不成立なら残りを全件確認する |
| `spend`（既定） | j 回目の検定を水準 α／2^j で行う（水準の和が α 未満になる配分） |
| `spend_exact`（参考） | `spend` と同じ標本数・水準配分で、超幾何分布の上側限界を使い、標本に陽性があっても停止できる（10.2 の外） |
| `confseq`（参考） | 起点の未確認集合に対する信頼列を水準 α で 1 回だけ開始し、再開しない（10.2 の外） |

`confseq` の事前分布 beta-binomial(1, M0)、水準 α（既定 0.05）、確認間隔 `max(50, ceil(M0/100))`（起点 0 件と最終 M0 件でも確認）は、`docs/experiment_plan_read_depth.md` 付録 B に基づく固定設定で、調整しない。全件確認は検定による停止と区別する。

`compare` の構成 `protocol_single`・`protocol_spend` でも使える。`ranked_window` では `single`・`spend` は `redraw` と同じ動きになる。

```bash
cd simulation
PYTHONUTF8=1 python -m tiab_sim.stoperror --reps 2500 --out results/stoperr     # 約 70 分（1 プロセス）
PYTHONUTF8=1 python -m tiab_sim.stoperror summarize results/stoperr --markdown
```

- **グリッド**（v0 の仮置き。14.2 のストレステストの一部）：総文献数 10,000、適格数 R は 20・50・100・300、順位付けの AUC は 0.55・0.75・0.90、LLM 感度は 0.80・0.95、LLM 特異度 0.90 の 24 条件。アームは `priority_fixed` と `low_fixed`。同じ条件・同じ反復では、再検定の規則が違ってもデータセットは同じ。
- **指標**：`premature_rate`＝検定で停止し、かつスクリーニング判定ラベルに対する感度が 0.95 未満だった run の割合（検定が制御しようとしている量。最終組み入れに対する感度ではない）。`premature_mcse` はそのモンテカルロ標準誤差。`mean_workload_fraction` は作業量。`scope=maximum` の行は、アーム×規則ごとの条件間の最大値。
- 再開できる（`runs.csv` に 1 run ずつ追記。読むときはキーの最終行を採る）。

**2026-10-01 の結果**（24 条件×4 規則×2,500 反復×2 アーム＝480,000 run、master seed 20260719、コード fa65af3。`results/stoperr-20261001/`）：

| アーム | 規則 | 誤って止める割合の最大（標準誤差） | 最大になった条件 | 24 条件の平均 | 作業量の平均 |
|---|---|---|---|---:|---:|
| `low_fixed` | `redraw` | 0.059（0.005） | R=300、AUC 0.90、LLM 感度 0.80 | 0.017 | 0.862 |
| `low_fixed` | `cumulative` | 0.052（0.004） | R=50、AUC 0.55、LLM 感度 0.80 | 0.020 | 0.811 |
| `low_fixed` | `single` | 0.019（0.003） | R=300、AUC 0.55、LLM 感度 0.95 | 0.004 | 0.964 |
| `low_fixed` | `spend` | 0.008（0.002） | R=50、AUC 0.90、LLM 感度 0.95 | 0.003 | 0.934 |
| `priority_fixed` | `redraw` | 0.014（0.002） | R=50、AUC 0.90、LLM 感度 0.95 | 0.003 | 0.965 |
| `priority_fixed` | `cumulative` | 0.042（0.004） | R=50、AUC 0.75、LLM 感度 0.80 | 0.012 | 0.937 |
| `priority_fixed` | `single` | 0.014（0.002） | R=50、AUC 0.90、LLM 感度 0.95 | 0.002 | 0.979 |
| `priority_fixed` | `spend` | 0.007（0.002） | R=50、AUC 0.90、LLM 感度 0.95 | 0.001 | 0.974 |

- `redraw`（v0 の既定）は、`low_fixed` で R=300・LLM 感度 0.80 の 3 条件で 0.052〜0.059 になった（1 run あたり平均 11 回検定している条件）。標準誤差（約 0.005）を考えると 5% を大きく超えてはいないが、5% 以下に保たれているとは言えない。同じアームのほかの 21 条件は 0.025 以下、`priority_fixed` は全条件で 0.014 以下。
- `cumulative` は最大 0.052 で、5% 前後の条件がある。
- `single` と `spend` はどの条件でも 0.02 未満だが、作業量が増える（`low_fixed` の平均で `redraw` 0.862 に対し `spend` 0.934、`single` 0.964）。
- 限界：合成データの 24 条件だけの結果で、最悪の場合を網羅した保証ではない。チェックポイントの間隔（5%）と plateau のきっかけは v0 の仮置きのまま。優先順位付けは固定の順位。


## 今後（v0 の範囲外）

複数 LLM 構成と FN 相関（ガウスコピュラ）、ランキングの early-recall 形状と LLM 誤りとの依存、再抽出規則の代替案、欠損・強制人手層、nested CV の外側 fold による探索手続きの評価、実データ（14.1）への接続。

## 実出力の再生に対する問いの集計

`questions` は推定のみを行う（PROTOCOL.md 15.5）。検定・p 値は追加しない。
入力のスコアは `compare replay` と同じ gzip JSONL（`id`, `review`, `label`,
`p`, `has_abstract`、任意の `label_ta`）。`p=null` は出力なしを表す。
`label` は最終組み入れ、`label_ta` はスクリーニング判定で、省略時は `label` を兼用する。

```bash
PYTHONUTF8=1 python -m tiab_sim.questions stoprule run --scores results/scores/model.jsonl.gz --out results/questions --reps 1000 --missing forced --chunk 50 --workers 2
PYTHONUTF8=1 python -m tiab_sim.questions stoprule summarize results/questions --markdown
PYTHONUTF8=1 python -m tiab_sim.questions prevalence results/replay --markdown
PYTHONUTF8=1 python -m tiab_sim.questions labels --runs results/replay --scores results/scores/model.jsonl.gz --threshold 0.3 --markdown
PYTHONUTF8=1 python -m tiab_sim.compare summarize results/replay --strata final20 --markdown
PYTHONUTF8=1 python -m tiab_sim.compare pairs results/replay --strata ta --markdown
```

### 停止規則（問い 2）

`stoprule run` の必須引数は `--scores`, `--out`, `--reps`, `--missing {as_is,forced}`。
任意引数は `--threshold`（0.3）、`--reviews-file`（レビュー ID を 1 行ずつ記載）、
`--chunk`（50）、`--workers`（1）、`--master-seed`（20260719）、`--draws`（10000）。
`forced` は抄録欠損も人手確認対象とし、`as_is` はその強制を行わない。出力なしは両方で人手確認する。
`redraw`, `cumulative`, `single`, `spend` はそれぞれ `protocol_v0`,
`protocol_cumulative`, `protocol_single`, `protocol_spend` を使う。
`--rules spend,spend_exact,confseq` で比較対象を選べる（省略時は従来の 4 規則・同じ順序）。追加の 2 規則は `protocol_spend_exact`・`protocol_confseq` を使う。manifest には選択した規則だけを保存し、集計もそれに従う。
再検定規則は `spend` が PROTOCOL.md 10.2 item 1（v1.15）の固定規則、旧規則は過去の探索の再現用、`spend_exact`・`confseq` は 10.2 の外の参考比較。
対象アームは `low_fixed`, `priority_fixed`, `adaptive_stratified`。
各レビュー・反復のデータと乱数列は `compare replay` と同じで、チャンクやワーカー数によらない。

レビュー×連続反復のチャンクを 1 作業単位とし、完了順に親プロセスだけが `cells.csv` へ
12 行を追記して flush する。12 行が揃う単位は再開時に飛ばす。同じキーは最終行を採用し、
改行のない末尾の途切れた行は通知して破棄する。進捗は完了作業単位数で表示する。
チャンクが異なれば行の区切りも異なるため、比較は経過時間を除くレビュー×規則×アームの合計で行う。

`cells.csv` の全列：

| 列 | 意味 |
|---|---|
| `review`, `rule`, `arm` | レビュー ID、規則、アーム |
| `chunk_start`, `chunk_reps` | 0 起算の開始反復番号、チャンクの反復数 |
| `n`, `r`, `r_final` | 文献数、スクリーニング陽性数、最終組み入れ数 |
| `reps` | 集計した全反復数 |
| `stopped` | 検定で停止した反復数 |
| `premature` | 検定停止かつスクリーニング感度 0.95 未満の反復数（`r=0` は空欄） |
| `premature_final` | 最終組み入れ感度での同じ件数（参考、`r_final=0` は空欄） |
| `exhausted` | 全件確認で終了した反復数 |
| `sum_workload` | 人手確認割合の合計 |
| `sum_unique_human` | 重複を除いた人手確認件数の合計 |
| `sum_n_tests` | 停止検定回数の合計 |
| `elapsed_s` | 作業単位全体の秒数（12 行に同じ値、合計しない） |

`manifest.json` は `scores_file`, `scores_sha256`、`threshold`, `missing`, `reps`,
`chunk`, `master_seed`, `draws`, `rules`（規則→構成名）, `configs`（構成の上書き値）, `arms`,
`reviews_file`, `reviews_file_sha256`（指定なしは null）, `reviews`（レビュー数）, `records`
（文献数）, `review_ids` を固定する。変更した条件での再開は拒否する。
`invocations` は呼出しごとの `git_revision`, `versions`（Python/numpy/scipy）, `workers`,
UTC の `start_time`, `end_time` を記録する。

`stoprule summarize DIR` は全レビューの K 反復を要求する。`--allow-partial` では揃った反復だけを
使えるが、レビュー内の 4 規則×3 アームで反復集合が同一でなければエラー。
全出力の `status` に `complete` または `partial: only present replications used` を記す。
`--markdown` は CSV と同じ表をコンソールにも出す。

`cells_summary.csv` は `r>=1` のレビュー×アーム×規則について、全列が
`rule`, `review`, `arm`, `n`, `r`, `r_final`, `reps`, `stopped`, `premature`,
`premature_rate`（`premature/reps`、分母は停止数ではなく全反復数）、`upper`
（片側 98.75% Clopper–Pearson 上限）、`over`（上限が 0.05 を超えると 1）、
`mean_workload`（人手確認割合の平均）、`mean_n_tests`（検定回数の平均）、`status`。

`rules.csv` は規則ごとに以下を出す。

| 列 | 意味 |
|---|---|
| `rule`, `cells`, `cells_over`, `qualifies` | 規則、セル数、上限が 0.05 超のセル数、超過セルが 0 なら 1 |
| `maximum`, `mean`, `median`, `p90` | セルの `premature_rate` の最大・平均・中央値・90 パーセンタイル |
| `{arm}_maximum`, `{arm}_mean`, `{arm}_median`, `{arm}_p90` | 3 アームそれぞれについて同じ分布統計 |
| `workload_adaptive` | `adaptive_stratified` のレビュー別平均作業割合の全レビュー等重み平均（`r=0` も含む） |
| `workload_low_fixed`, `workload_priority_fixed` | 他 2 アームの同じ平均 |
| `theory` | single は水準 α の 1 回、spend は水準 α/2^j の和が α 未満、他 2 規則は手順全体が α を保つ証明なし |
| `status` | 完全／部分集計の表示 |

`recommendation.json` は結果を見る前に固定した実験計画 7.1 の機械的選択を実装する。
`recommended` は全セルを満たす規則のうち `workload_adaptive` 最小（同点なら全セルの
`premature_rate` 平均が小さいもの）。両方同点なら列挙順を保つ。
条件を満たす規則がない場合は null、`reason` は
`no rule keeps every cell's upper limit at or below 0.05`、選べた場合は null。
`reps` は完全集計なら K、部分集計ならレビュー ID→実反復数、`cells` は規則あたりのセル数、
`confidence` は 0.9875、`rules` は規則ごとの `rule`, `cells_over`, `qualifies`,
`workload_adaptive`, `mean`、`status` は完全／部分集計の表示。
陽性レビューが 0 件ならセル条件は空集合で成立し、平均誤停止率は未定義のまま、作業量で選ぶ。
これは機械的規則による結果であり、誤停止率の証拠を意味しない。

### 有病割合（問い 3）

入力は再生ディレクトリの `runs.csv`。`prevalence.csv` の `config`, `arm`, `stratum` は
構成・推定アーム（`adaptive_stratified`, `adaptive_srs`）・層（`all`, `0`, `1`, `2`）。
推定値を持つ run を対象に、真値 `r/n` で PROTOCOL.md 9.3 の以下だけを計算する。

| 列 | 意味 |
|---|---|
| `runs` | 対象 run 数 |
| `bias`, `mae`, `rmse` | 推定中央値−真値の平均、絶対値平均、二乗平均平方根 |
| `coverage` | 推定区間が真値を含む割合（両端を含む） |
| `mean_width`, `median_width` | 区間幅の平均・中央値 |
| `category_accuracy` | run の c1/c2 で推定中央値を分類したカテゴリーの正分類率 |
| `agreement` | 選択カテゴリーと真のカテゴリーの一致率 |
| `danger_rate` | 選択が 0/1/2 で真のカテゴリーより大きい割合 |
| `safe_side_rate` | 選択が 3 または真のカテゴリーより小さい割合 |
| `fallback_rate` | 選択が 3 の割合 |
| `mean_workload` | 人手確認割合の平均 |
| `extra_workload` | 同じ構成・レビュー・反復の adaptive_oracle との差の平均（oracle が入力にない場合は空欄） |

oracle が一部だけ存在して対応相手が欠ける場合はエラーにする。

### 2 種類のラベル（問い 4）

`labels --runs DIR --scores FILE [--threshold 0.3]` は PROTOCOL.md 7、15.7 item 8 の集計。
レビューごとに反復が 1 つでなければエラー。manifest に `reviews_file` の記録があるとき、
モデルの集計対象も `runs.csv` の scenario ID に含まれるレビューに限定する。

- `labels_arms.csv`: `config`, `arm`, `reviews`（`r_final>=1` のレビュー数）、
  `mean`, `median`, `minimum`, `maximum`, `p10`, `p25`, `p75`, `p90` は
  スクリーニング感度−最終組み入れ感度の分布。
  `recall_ok_final_miss` は前者 95% 以上・後者未満のレビュー数、
  `final_ok_recall_miss` は逆のレビュー数。
- `labels_model.csv`: `review` はレビュー ID、`pooled`（合算）、`review_mean`（レビュー平均）。
  `final_n`, `final_positive`, `final_share` は有効な出力のある最終組み入れ文献数、
  そのうち p がしきい値以上の数、割合。`excluded_n`, `excluded_positive`, `excluded_share` は
  スクリーニング陽性かつ最終除外の文献について同じ量。null の p は分母にも含めない。
  `review_mean` の件数列もレビュー平均、割合列は定義できるレビューの割合の等重み平均。
- `labels_ratio.csv`: `r>=1` のレビューについて `r_final/r` を 1 回ずつ数える。
  `count`, `minimum`, `p10`, `p25`, `p50`, `p75`, `p90`, `maximum` は件数と分布。
  `share_le_0.2`, `share_le_0.33`, `share_le_0.5` は各境界以下のレビュー割合、
  `share_eq_1` は 1 と等しい割合（PROTOCOL.md 14.2 のグリッド）。

未定義の比率・平均・分位点はすべて CSV/Markdown の空欄とし、0 に置き換えない。
空の層は件数 0、指標は空欄。反復の重複キーは最後の行を採る。

### 問い 1 の層

`compare summarize` と `compare pairs` に `--strata {final,final20,ta}` を指定できる。
既定の `final` は既存の最終組み入れ数による層・出力を保つ。
`final20` は `all`, `<20`, `>=20`（最終組み入れ数、PROTOCOL.md 15.6）、
`ta` は `all`, `1-18`, `19-49`, `50-99`, `>=100`（スクリーニング陽性数）。
層に使う陽性数が 0 のレビューは `all` だけに入る。
列の定義は既存の summary/pairs と同じで、出力名だけを `summary_final20.csv`,
`pairs_ta.csv` などに変え、既定ファイルを上書きしない。bootstrap の添字抽出は列挙順に層ごとに 1 回。
