# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## リポジトリの性質

システマティックレビューのタイトル・抄録スクリーニングで、LLM（判定モデル Jev）を人とどう組み合わせるかの4戦略を、シミュレーションで外部検証する研究の**プロトコルリポジトリ**。プロトコルは**現行 v2.0（2026-10-08）**（D-35で、v1.17までの「有病割合推定に基づく適応型戦略を開発データで選び、100レビュー以上で検証する」設計から、「設定を固定した4戦略を、探索に用いていない検索式ベースの61レビューに1回だけ当てはめる外部検証」に作り替えた。章の番号はv1.17のままで、削った章・節は欠番。全37 TBD処理済み。研究者情報のみOSF登録直前に記入。v1.1で対象をタイトル・抄録段階のみに限定＝D-20、全文段階は対象外。v1.9で感度の参照基準を最終組み入れに変更＝D-25）。中身はほぼ全てMarkdownドキュメント。実行可能なコードは、`scripts/` の2本（`sample_size_power.py`＝サンプルサイズ・検出力、`generate_study_flowchart.py`＝v1.17までのPROTOCOL.md冒頭にあった研究の流れ図。matplotlibで`docs/figures/study_flowchart.png`/`.svg`を生成。v2.0の本文はこの図を参照しておらず、v2.0の図は未作成）と、`simulation/` の合成データ v0 シミュレータ（2026-10-01着手。実データ・実LLM・ASReviewは未接続。設計と仮置きの一覧は `simulation/README.md`）。策定過程の決定案・外部レビュー（codex）・選択結果は `drafts/` に監査証跡として保存されている。

ドキュメントは日本語で書かれている。編集も日本語で行うこと（数式・統計用語は原文の表記に従う）。

## コマンド

```bash
pip install scipy
python scripts/sample_size_power.py   # サンプルサイズ・検出力の表を再現

pip install matplotlib
python scripts/generate_study_flowchart.py   # v1.17までの図1（研究の流れ）を再生成（v2.0の本文は参照していない）
```

`sample_size_power.py` の出力は `docs/statistical_appendix.md` の表、および `PROTOCOL.md` 16章の数値の唯一の根拠。**どれか一つを変更したら三者すべての整合を取ること。**

```bash
cd simulation
PYTHONUTF8=1 python -m pytest tests -q -p no:cacheprovider                         # シミュレータのテスト
PYTHONUTF8=1 python -m tiab_sim.runner --grid smoke --reps 20 --out results/runs.csv  # 動作確認
PYTHONUTF8=1 python -m tiab_sim.summarize results/runs.csv --markdown              # 集計
pip install optuna                                                                  # 探索にだけ必要
PYTHONUTF8=1 python -m tiab_sim.optimize --k 200 --trials 200 --holdout 0.3 --out results/optuna  # 仮置きパラメータの探索（既定：グリッド無作為順）
PYTHONUTF8=1 python -m tiab_sim.optimize --k 200 --trials 200 --holdout 0.3 --out results/optuna_tpe --sampler tpe  # 同、多目的 TPE
PYTHONUTF8=1 python -m tiab_sim.compare run --k 200 --r-multiplier 1 --out results/compare_m1   # 停止規則の構成を現実寄りの集合で対応比較
PYTHONUTF8=1 python -m tiab_sim.compare summarize results/compare_m1 --markdown                 # R の層別・3 基準で集計
PYTHONUTF8=1 python -m tiab_sim.questions stoprule run --scores results/scores/model.jsonl.gz --out results/questions --reps 1000 --missing forced  # 停止規則の反復
PYTHONUTF8=1 python -m tiab_sim.questions stoprule summarize results/questions --markdown  # 誤停止率と機械的推奨
PYTHONUTF8=1 python -m tiab_sim.questions prevalence results/replay --markdown  # 有病割合の推定指標
PYTHONUTF8=1 python -m tiab_sim.questions labels --runs results/replay --scores results/scores/model.jsonl.gz --markdown  # 2 ラベルのずれ
PYTHONUTF8=1 python -m tiab_sim.readdepth freeze --scores results/scores/old.jsonl.gz --reviews-file results/reviews189.txt --out results/readdepth/a --criteria-lengths results/readdepth/criteria_lengths.csv --rules results/external61/rules.json  # 戦略 3 の作成済みの式 3 本を保存
PYTHONUTF8=1 python -m tiab_sim.readdepth apply --rules results/external61/rules.json --scores results/scores/new.jsonl.gz --criteria-lengths results/external61/criteria_lengths.csv --out results/external61/readdepth --markdown  # 保存した式を別のレビューに当てる
PYTHONUTF8=1 python -m tiab_sim.validation table --runs-independent results/external61/replay-ind --runs-dependent results/external61/replay-dep --readdepth results/external61/readdepth/reviews.csv --scores-a results/scores/jev.jsonl.gz --scores-b results/scores/qwen.jsonl.gz --review-list ../docs/external61_reviews.csv --out results/external61/table --markdown  # 外部検証の判定の表
```

```bash
python scripts/make_external_list.py --bench-root /data/Cochrane-bench --exclude docs/searchbench_reviews.csv --drop-pmcid PMC10687884 --out docs/external61_reviews.csv   # 外部検証の 61 レビューの一覧
```

```bash
cd experiments
PYTHONUTF8=1 python -m pytest tests -q -p no:cacheprovider
PYTHONUTF8=1 python -m tiab_exp.adapters.searchbench --bench-root /data/Cochrane-bench --review-list ../docs/searchbench_reviews.csv --chan-dir /data/Cochrane-bench/data/chen/processed --out ../simulation/results/datasets/searchbench
PYTHONUTF8=1 python -m tiab_exp.adapters.chan_manual --input /data/manual_search.jsonl --out ../simulation/results/datasets/chan_manual
PYTHONUTF8=1 python -m tiab_exp.adapters.humanvotes --bench ../simulation/results/humanvotes/bench/vembye2025 --out ../simulation/results/datasets/humanvotes-vembye10
PYTHONUTF8=1 python -m tiab_exp.subset --dataset ../simulation/results/datasets/searchbench --name comparison30 --k 30
PYTHONUTF8=1 python -m tiab_exp.probe --dataset ../simulation/results/datasets/searchbench --model qwen3.8-27b --criteria long --subset comparison30 --n 40 --out ../simulation/results/probes/trial1 --env-file /secrets/api-keys.txt --max-cost 1
PYTHONUTF8=1 python -m tiab_exp.run --dataset ../simulation/results/datasets/searchbench --model jev-1.13.0 --criteria short,long --subset comparison30 --out ../simulation/results/experiments --env-file /secrets/api-keys.txt --max-cost 20 --max-error-retries 4
PYTHONUTF8=1 python -m tiab_exp.export --run ../simulation/results/experiments/searchbench/jev-1.13.0/direct/long --dataset ../simulation/results/datasets/searchbench --out ../simulation/results/scores/searchbench_jev_long.jsonl.gz
PYTHONUTF8=1 python -m tiab_exp.carry --from-run ../simulation/results/experiments/searchbench/jev-1.13.0/direct/long --from-dataset ../simulation/results/datasets/searchbench --to-dataset ../simulation/results/datasets/searchbench_corrected --out ../simulation/results/experiments --model jev-1.13.0
PYTHONUTF8=1 python -m tiab_exp.contrast --a /data/short.jsonl.gz --b /data/long.jsonl.gz --label-a short --label-b long --out /data/contrast
PYTHONUTF8=1 python -m tiab_exp.humanvotes.fetch --source all --out ../simulation/results/humanvotes/raw
PYTHONUTF8=1 python -m tiab_exp.humanvotes.build --source all --raw ../simulation/results/humanvotes/raw --out ../simulation/results/humanvotes/bench
PYTHONUTF8=1 python -m tiab_exp.humanvotes.combine --bench ../simulation/results/humanvotes/bench/vembye2025 --scores jev=/data/jev.jsonl.gz --scores qwen=/data/qwen.jsonl.gz --out ../simulation/results/humanvotes/combine --markdown
PYTHONUTF8=1 python -m tiab_exp.humanvotes.accuracy --bench ../simulation/results/humanvotes/bench/vembye2025 --out ../simulation/results/humanvotes/accuracy --markdown
PYTHONUTF8=1 python -m tiab_exp.humanvotes.audit_overlay --bench ../simulation/results/humanvotes/bench/vembye2025 --out ../simulation/results/humanvotes/accuracy_audit --markdown  # 監査の結果を重ねた、計画の後に足した表（ベンチは書き換えない）
PYTHONUTF8=1 python -m tiab_exp.humanvotes.overlap --bench ../simulation/results/humanvotes/bench/vembye2025 --scores jev=/data/jev.jsonl.gz --scores qwen=/data/qwen.jsonl.gz --out ../simulation/results/humanvotes/overlap --markdown  # ヒトの票と AI の判定の重なり（計画の後に足した表）
```

このマシンのコンソールは cp932 なので、Python は常に `PYTHONUTF8=1` を付けて起動する。

## experiments/ の編集ルール

- 要求仕様は `docs/probability_output_spec.md` に固定されており、ここでは調整しない。
- データと出力は git 管理外の `simulation/results/` に置く。
- API キーは環境変数ファイルから読み、ログに出さない。
- 要求の失敗を陰性として保存しない。有効な値、読み取り不能、失敗、未送信を区別する。
- モデル ID を固定し、latest・preview などの別名を使わない。

## simulation/ の編集ルール

- `simulation/` はプロトコルの実装であってプロトコルの改訂ではない。ここを変えても PROTOCOL.md・DECISIONS.md・CHANGELOG.md は変更しない。逆に、プロトコルの規則を実装するときは docstring に該当節（例：`PROTOCOL.md 9.2 step 3`）を書く
- v2.0（D-35）は、開発データでの選択をやめ、外部検証で使う値を固定した（戦略2bの監査標本数は各200件、カテゴリー境界は0.5％・5％、安全順序、検定に入る時点。PROTOCOL.md 9.2・10.1・10.2、`docs/experiment_plan_external61.md` 3節）。外部検証の再生では、これらの値と構成 `protocol_v115` を変えない。以下は、v1.17までの探索を再現するための規定として残す：v1.17までのプロトコルが「開発データで確定する」としていた規則（監査標本数・カテゴリー境界・安全順序・チェックポイント・停止検定の標本サイズなど。再抽出規則は v1.15＝D-32 で水準の配分に固定したので、候補選択の対象にしない。以前の規則は、過去の探索を再現するために区別して残す）は、決め打ちせずパラメータにし、docstring に「v0 placeholder」と該当節を明記する。一覧は `simulation/README.md` の表で管理する
- 戦略コードは人手判定のラベルを `LabelView.reveal()` 経由でしか読めない（PROTOCOL.md 14.1 の event-log 型設計）。v1.9（D-25）では、開示されるのはスクリーニング判定ラベル（抄録段階の判定）で、感度の正解である最終組み入れは戦略に開示しない。実データの再生は、入力に label_ta があればこの 2 種類を区別する（無ければ 1 種類として扱う）。`strategies.py`・`arms.py` に `labels`・`Oracle`・`evaluate(` を書かない（テストで検査している）
- プロトコル 10.2 の外にある停止規則・アーム（`ranked_window`、目標を緩めた検定、`llm_spot_fixed`）は参考の比較対象で、docstring に「reference rule outside PROTOCOL.md 10.2」と書く。プロトコルの基準（12.1）以外の採点（束ねた感度、感度 90%）も参考と明記する。v2.0 で検証の対象になった手順（戦略1＝`human_llm_union`、戦略3＝`run_read_depth`、戦略4）は、PROTOCOL.md 10.5〜10.7 に定義がある。既存の docstring の「outside PROTOCOL.md 10.2」は、10.2 の停止検定の外にあるという意味では今も正しいが、新しく書く docstring では 10.5〜10.7 の該当節を書く
- 外部検証（`docs/experiment_plan_external61.md`）のコードは、61レビューの出力を取得する前に固定する。固定した後は、61レビューの結果を見て戦略の設定・集計の方法を変えない。結果を見た後に足す集計は、計画どおりの結果と分けて、そう明記する
- アームを足すときは `ARMS` の末尾に足す（アームごとの乱数列が並び順で決まるため、途中に入れると既存アームの結果が変わる）
- 乱数は master seed 20260719（19章）から `SeedSequence` で導出する。ライブラリ関数は `rng` を引数で受け取り、内部で seed を切らない
- `simulation/results/` は git 管理外。数値を報告するときは、使ったグリッド・反復数・master seed・コミットを数値と一緒に示す
- パラメータ探索（`optimize.py`）の探索空間は PROTOCOL.md 10.1 の事前登録グリッドと v0 の仮置きに限る。グリッド外の境界値を候補に加えない。探索の結果を実データの選択に使うなら、探索法を外部検証前に固定して記録する（17章）
- `simulation/toy/` は 2026-10-01 の試算の記録として固定する（パッケージのテストが参照する）

## ドキュメント体系と編集ルール

ファイル間には厳密な役割分担と参照関係がある：

- **PROTOCOL.md** — プロトコル本体（現行 v2.0）。未解決の `[TBD-##]` マーカーは残っていない。章の番号は v1.17 のまま保ってあり、「（v2.0で削除。D-35）」とある章・節は欠番。
- **TBD.md** — TBD処理記録（ID・節・優先度・解決したD-##）。新たな未確定事項が生じた場合はここに行を追加して管理する。
- **DECISIONS.md** — 確定済み設計判断のログ（D-01〜）。日付・決定内容・根拠を記録。**ここに記録された決定の変更はプロトコル逸脱（PROTOCOL.md 23章）として扱われる**ため、安易に書き換えない。
- **CHANGELOG.md** — プロトコルのバージョン単位の改訂履歴。
- **docs/statistical_appendix.md** — サンプルサイズ・検出力の導出。`scripts/sample_size_power.py` で再現可能であること。
- **docs/data_submission_guide.md** — 協力者向けデータ提出ガイド（all-comers原則が核）。
- **docs/pre_registration_exploration.md** — 初回登録前に実施した探索（閲覧したレビュー・試用したモデル・試算）の記録（PROTOCOL.md 21章が参照）。登録までに探索を追加したら追記する。
- **docs/abstract_undecidable_sop.md** — 「抄録のみでは判断できない組み入れが起こっているレビュー」の判定手順（D-31。PROTOCOL.md 6.2・15.7の9が参照）。外部検証では、該当したレビューを除いた集合での解析を副次解析とする。主要解析は全レビューのまま。手順書のうち、開発データの選択からの除外（v1.17までの10.4）に関する部分は、v2.0では用いない（手順書の本文は v1.14 のまま）。
- **docs/experiment_plan_external61.md** — 外部検証の実行計画（D-35。v2.0）。対象（検索式ベースの61レビュー。一覧は `docs/external61_reviews.csv`）、4戦略の固定内容、判定（8行）、実行の手順、モデル実行時の規則、結果の使い方。この計画書とプロトコル v2.0 をマージしたコミットが「結果を見る前の版」で、対象・設定・判定・結果の使い方（2〜8節と13節）は実施後に書き換えない。
- **docs/experiment_plan_vega.md** — オープンウェイトの判定モデル Decision 2.0 Vega 27B（inference.sh 経由）と Jev の対比の計画（2026-10-08。登録前の探索）。開発データの固定済み 30 レビュー（`random30`）の全レコードで、Qwen・DeepSeek のときと同じ集計をする。合否の目安は置かない。外部検証の 61 レビューとプロトコル v2.0 の 4 戦略には触れない。対象・要求・集計・結果の読み方（2〜6 節）は、本番の実行を始めた後は書き換えない。
- **docs/experiment_plan_humanvotes.md** — 実際のヒトの票（Vembye 2025 の公開データのうち、適格基準と最終組み入れを付けた 10 レビュー）と AI の判定を組み合わせる追加検証の計画（2026-10-08。Issue #48。登録前の探索）。Jev と Qwen を全 90,593 レコードに流し、ヒト 2 人の和集合とヒト 1 人＋AI を最終組み入れで比べる。合否の目安は置かない。外部検証の 61 レビューとプロトコル v2.0 の 4 戦略には触れない。対象・要求・集計・結果の読み方（2・3・5・6 節）は、本番の実行を始めた後は書き換えない。
- **docs/vembye_data_audit.md** — Vembye の公開データの監査のまとめ（Issue #48 の作業 1。2026-10-09）。件数や列の役割がどのファイルにあるか、使える範囲、既存の 252 レビューとの重複が無いこと、公表時期、研究責任者の判断（未確認の完全一致は追加の目視をしない、拡張は行わない）。
- **docs/experiment_plan_read_depth.md** — 検索式ベースの実験の続きとして計画した追加実験（必要読了量のレビュー単位校正、陰性にした文献の救済、停止検定の改良）。評価の基準と結果の使い方（7・9節）は結果を見る前に固定したもので、実施後に書き換えない。登録前の探索としての位置づけは D-33（v1.16）、非劣性の許容差は D-34（v1.17）。
- **docs/experiment_plan_searchbench.md** — 検索式ベースのデータ（`Cochrane-bench`、191レビュー。一覧は `docs/searchbench_reviews.csv`）による登録前の実験の計画（D-30）。結果の使い方（7節）は結果を見る前に固定したもので、実施後に書き換えない。Chanに無い62レビューは外部検証に回りうるので、探索に使わない（計画書の当時の記載。v2.0＝D-35で、このうちChanに含まれていた1件を除いた61レビューを外部検証の対象にした。61レビューは引き続き探索に使わない）。
- **docs/reference.docx**：原稿と supplement を docx にするときの pandoc のひな形（`scripts/build_final_docx.py` が使う）。writing_with_ai_for_KATAOKA の `templates/reference.docx`（見出しは黒の Arial、本文は Times New Roman で 1.5 行）を土台に、表の `Compact` を 8pt・1 行に、用紙を A4・余白 2.54cm にした。共著者に回す版は既定の `--spacing 1.5`、arXiv 用は `--spacing 1`（シングル）で作り、arXiv の PDF は Word の「名前を付けて保存」で書き出す（`python scripts/tripod_pages.py export-pdf --docx <docx>` でも書き出せる。Windows で Word と PowerShell 7 があり、Word を起動していないときだけ動く）。`docs/tripod_llm_checklist.md` の頁番号は版ごとの列で持つ手入力の値なので、本文やレイアウトを変えたら Word の PDF で引き直す。引き直しを忘れると `build_final_docx.py` が止まる（本文・ひな形・図の大きさ・`to_docx` のコード・頁番号の列の指紋を `docs/tripod_llm_checklist_pages.json` の記録と比べる。下書きは `--allow-stale-pages`）。引き直すときは `python scripts/tripod_pages.py compare --pdf-1.5 <PDF> --pdf-1 <PDF>` で頁の表を見てチェックリストを直し、`python scripts/tripod_pages.py record --spacing <1.5|1> --pdf <PDF>` で記録を更新する（テストは `python -m pytest scripts/tests -q -p no:cacheprovider`）。
- **docs/manuscript_outline.md**：論文の骨組みの正本（2026-10-20）。bottom line、問い、方法の要点、結果（計算・開発189・外部61・Vembye の順）、bottom line への点検、図表の案、考察のメモ、限界、先行研究との差別化。Claude Doc の2つ（論文の骨子、結果の提示順）は写しで、直すときはこの文書を先に直す。数字は結果の記録・探索の記録から引き、出所を節ごとに書く。

### プロトコルを変更するときの手順（v1.0以降）

1. 変更が既存のD-##に触れる場合はプロトコル逸脱（23章）に該当しうる。安易に書き換えず、まず研究責任者に確認する
2. 設計判断を伴う変更は DECISIONS.md に新しい D-## として根拠つきで追記し、本文から参照する（既存D-##の本文は書き換えない）
3. CHANGELOG.md にバージョンを切って記録し、コミットする
4. OSF登録後の変更は、OSF側のupdate/amendmentにも反映する（21章）

### 変更してはならない確定事項（DECISIONS.md に根拠あり）

- 主要成功基準：L95%(π) > 0.90（**片側**95%下側信頼限界）。感度目標95%は不変（D-01, D-02）
- 外部検証は、検索式ベースの61レビューに固定（D-35。v2.0で、D-07の「100レビュー以上目標」と開発・外部検証への割り付けを改めた）。同じレビューを設計と検証の両方に使わない。対象のレビュー・4戦略の設定・戦略3の式・判定の基準は、61レビューの出力を取得する前に固定し、結果を見て変えない。判定は戦略ごと（8行）で、多重性の補正はせず、基準を満たした中から1つを選ばない
- R<20のレビューは除外せず R≥20/R<20 で層別（D-05）
- 参照基準の誤分類は許容・再判定なし（D-03）、学習データ汚染はlimitation扱い（D-04）
- 感度の参照基準は最終組み入れ（D-25。v1.9でD-24の主要定義と入れ替え）。戦略の実行中に人手確認が返すのはタイトル・抄録段階の判定（スクリーニング判定ラベル）で、有病割合と停止検定はこちらで動く。R は感度の分母（最終組み入れ数）、R^TA は抄録段階の陽性数
- 対象はタイトル・抄録スクリーニングのみ。全文段階は対象外（D-20。v1.1で確定）

### その他の整合性ルール

- 参考文献は本文出現順に付番されている（D-08で不整合を修正済み）。引用を追加・削除したら番号の整合を確認する
- π・q・L95%・U95% などの数式表記はLaTeX（`$$...$$`）で統一されている
- レビュー＝クラスタ単位。「run数を増やしてもレビュー数不足は補えない」が設計全体を貫く前提
- 割合の要約は「レビュー中央値の推定値（変量効果モデル）」と呼び、作業量（人の労力）は中央値と四分位範囲で示す（PROTOCOL.md 12.3・15.2）
