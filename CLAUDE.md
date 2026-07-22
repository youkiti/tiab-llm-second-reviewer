# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## リポジトリの性質

システマティックレビューのタイトル・抄録スクリーニングにおける、LLMによる有病率推定に基づく適応型戦略のシミュレーション検証研究の**プロトコルリポジトリ**。プロトコルは**v1.1（登録版）に到達済み**（全37 TBD処理済み。研究者情報のみOSF登録直前に記入。v1.1で対象をタイトル・抄録段階のみに限定＝D-20、全文段階は対象外）。中身はほぼ全てMarkdownドキュメント。解析・シミュレーションコードは未実装。実行可能なコードは `scripts/sample_size_power.py`（サンプルサイズ・検出力）と `scripts/generate_study_flowchart.py`（PROTOCOL.md冒頭の研究の流れ図。matplotlibで`docs/figures/study_flowchart.png`/`.svg`を生成）の2本のみ。策定過程の決定案・外部レビュー（codex）・選択結果は `drafts/` に監査証跡として保存されている。

ドキュメントは日本語で書かれている。編集も日本語で行うこと（数式・統計用語は原文の表記に従う）。

## コマンド

```bash
pip install scipy
python scripts/sample_size_power.py   # サンプルサイズ・検出力の表を再現

pip install matplotlib
python scripts/generate_study_flowchart.py   # PROTOCOL.md冒頭の図1（研究の流れ）を再生成
```

`sample_size_power.py` の出力は `docs/statistical_appendix.md` の表、および `PROTOCOL.md` 16章の数値の唯一の根拠。**どれか一つを変更したら三者すべての整合を取ること。**

## ドキュメント体系と編集ルール

ファイル間には厳密な役割分担と参照関係がある：

- **PROTOCOL.md** — プロトコル本体（v1.1）。未解決の `[TBD-##]` マーカーは残っていない。
- **TBD.md** — TBD処理記録（ID・節・優先度・解決したD-##）。新たな未確定事項が生じた場合はここに行を追加して管理する。
- **DECISIONS.md** — 確定済み設計判断のログ（D-01〜）。日付・決定内容・根拠を記録。**ここに記録された決定の変更はプロトコル逸脱（PROTOCOL.md 23章）として扱われる**ため、安易に書き換えない。
- **CHANGELOG.md** — プロトコルのバージョン単位の改訂履歴。
- **docs/statistical_appendix.md** — サンプルサイズ・検出力の導出。`scripts/sample_size_power.py` で再現可能であること。
- **docs/data_submission_guide.md** — 協力者向けデータ提出ガイド（all-comers原則が核）。

### プロトコルを変更するときの手順（v1.0以降）

1. 変更が既存のD-##に触れる場合はプロトコル逸脱（23章）に該当しうる。安易に書き換えず、まず研究責任者に確認する
2. 設計判断を伴う変更は DECISIONS.md に新しい D-## として根拠つきで追記し、本文から参照する（既存D-##の本文は書き換えない）
3. CHANGELOG.md にバージョンを切って記録し、コミットする
4. OSF登録後の変更は、OSF側のupdate/amendmentにも反映する（21章）

### 変更してはならない確定事項（DECISIONS.md に根拠あり）

- 主要成功基準：L95%(π) > 0.90（**片側**95%下側信頼限界）。感度目標95%は不変（D-01, D-02）
- 外部検証は100レビュー以上目標、レビュー単位でデータ分割、解析開始前に固定（D-07）
- R<20のレビューは除外せず R≥20/R<20 で層別（D-05）
- 参照基準の誤分類は許容・再判定なし（D-03）、学習データ汚染はlimitation扱い（D-04）
- 対象はタイトル・抄録スクリーニングのみ。全文段階は対象外（D-20。v1.1で確定）

### その他の整合性ルール

- 参考文献は本文出現順に付番されている（D-08で不整合を修正済み）。引用を追加・削除したら番号の整合を確認する
- π・q・L95%・U95% などの数式表記はLaTeX（`$$...$$`）で統一されている
- レビュー＝クラスタ単位。「run数を増やしてもレビュー数不足は補えない」が設計全体を貫く前提
