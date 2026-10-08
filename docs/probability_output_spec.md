# 確率出力型の構成の実行仕様

PROTOCOL.md 8.2「確率出力型モデルの扱い」が参照する仕様（v1.12、D-29）。8.3 の構成 7（Jev）と構成 8（Qwen3.8 27B、DeepSeek V4.1 Flash）の、入力・要求・出力値の求め方を固定する。**この仕様は開発データで調整しない。** 変える場合は、新しい決定（D-##）と版の改訂として行う。

作成日：2026-10-01。開発段階の試算（`docs/pre_registration_exploration.md`）で用いた実装を基礎とし、出力値の範囲外の応答の扱い（2）と再試行の回数（3）は PROTOCOL.md 18 章に合わせて改めた。v1.13（D-30）で、指示文に「情報が足りないことだけを理由に除外しない」旨の 1 文を加えた（1 の `Do not exclude a record only because ...` の文。研究責任者の指示による、システマティックレビューの原則に基づく変更で、モデルの結果を見て調整したものではない）。

## 1. 入力（3 モデル共通）

スクリーニングの指示文（以下「指示文」）は次のテンプレートで作る。`{{CRITERIA}}` には、レビューの研究目的・組み入れ基準・除外基準（PROTOCOL.md 8.2 の 1〜3）を記した文章を入れる。レビュー名・著者名・雑誌名は入れない。

```text
You are a screener for a systematic review.
Sensitivity is paramount in systematic reviews to avoid missing relevant studies.
If you are unsure or if the full text is required to make a definitive decision, you MUST include the study.
Do not exclude a record only because information is missing (for example, no abstract, or outcomes not reported). Exclude only when the available text shows that the study does not meet the criteria.

## Inclusion Criteria
{{CRITERIA}}

Include studies that meet the inclusion criteria.
Exclude studies that do not meet the criteria or are clearly irrelevant.
```

文献ごとにタイトルと抄録を、切り詰めずに与える。抄録が無い文献は、抄録の位置に `(no abstract)` と入れて送る。抄録の無い文献も、出力値をそのまま判定に用いる（v1.15、D-32。v1.14 までは、出力値にかかわらず PROTOCOL.md 18 章の人手確認対象としていた。この扱いは 15.7 の 7 の感度分析に用いる（15.7 の 7 は v2.0 で削除した。D-35））。タイトルも無い文献は送らず、18 章の人手確認対象とする。

公表されたレビューから再構成したデータセットでは、`{{CRITERIA}}` に、レビュー本文の Objectives と、Types of studies・Types of participants・Types of interventions の節を、この順に機械的に並べたものを入れ、手で直さない（v1.15、D-32。PROTOCOL.md 8.2）。レビューを特定できる情報だけは、事前に固定した規則で除く。指定した節が原文に無い場合は、欠落を記録して残りの節を用いる。原スクリーニング記録のあるレビューでは、スクリーニングに使われた適格基準の文書を入れる。開発段階の試算（22 レビュー）では、`{{CRITERIA}}` に Chan et al. 2025 のデータセットの `selection_criteria`（Cochrane レビューの抄録の Selection criteria の欄）をそのまま入れた。この試算の指示文には、v1.13 で加えた 1 文は入っていない。

## 2. Jev（構成 7）

- 提供経路：提供者の直接 API。`POST https://api.typesafe.ai/v1/systemone`
- モデル：`jev-1.13.0`（エイリアス `jev-latest`・`jev-preview` は使わない）
- 要求：`state` に `title` と `abstract`、`questions` に次の 1 問だけを置く。種類は `noul`、`instructions.screening_prompt` に指示文、`instructions.question` に次の文
  > Based on `screening_prompt`, should this record be included at the title/abstract screening stage?
- 出力値：応答の `answers.include.noul`。有限の数値で 0 以上 1 以下であること。そうでない応答は無効とし、下の 3 と同じ再試行の規則による（範囲外の値を 0 や 1 に丸めて使わない。開発段階の試算に用いた実装は範囲外の値を丸めていた）。応答の `model` を記録する
- temperature・seed は API の仕様に指定項目が無いため指定しない

## 3. オープンウェイトの LLM（構成 8）

- モデル：Qwen3.8 27B（OpenRouter ID `qwen/qwen3.8-27b`）、DeepSeek V4.1 Flash（`deepseek/deepseek-v4.1-flash`）
- 提供経路：OpenRouter の chat completions。提供者を 1 つに固定し（`provider.order` に 1 つ、`allow_fallbacks: false`、`require_parameters: true`）、量子化設定とともに記録する。試算ではどちらも CoreWeave（fp8）
- 要求：system に指示文、user に次の文。`temperature` 0、推論（reasoning）は無効、`logprobs` を有効にして `top_logprobs` 10、出力トークンの上限 16
  ```text
  Title: {title}

  Abstract: {abstract}

  Should this record be included at the title/abstract screening stage? Answer with exactly one word: include or exclude.
  ```
- **出力値の求め方**：
  1. 応答の出力トークン列を先頭から見て、英字を 1 文字も含まないトークン（空白・記号だけのトークン）を飛ばし、最初に現れた英字を含むトークンを「最初の回答トークン」とする
  2. トークンの読み方：英字以外を除いて小文字にした文字列が、(a) 3 文字以上で `include` の先頭部分と一致する、または `incl` で始まる → include 側。(b) 2 文字以上で `exclude` の先頭部分と一致する、または `excl` で始まる → exclude 側。どちらでもない → どちらにも数えない
  3. 最初の回答トークンそのものが include 側か exclude 側であること（そうでなければ「読み取れない」）
  4. その位置の上位 10 候補（`top_logprobs`）について、include 側の候補の確率（対数確率の指数）の和を $P_{inc}$、exclude 側の候補の和を $P_{exc}$ とする。上位 10 候補に現れない候補は 0 と数える
  5. $P_{inc} + P_{exc} \geq 0.5$ であること（そうでなければ「読み取れない」）
  6. 出力値 $= P_{inc} / (P_{inc} + P_{exc})$。これは temperature を適用する前の、モデルが返した対数確率から求めた値である
- 再試行は PROTOCOL.md 18 章による：通信の失敗・API エラーは同一入力で最大 3 回再試行（指数バックオフ。v2.0 の外部検証では、D-30 の探索と同じ最大 4 回とする。PROTOCOL.md 18 章の 3）、「読み取れない」応答（18 章の形式逸脱に当たる）は 1 回再試行。それでも出力値を得られない文献は、出力値なしとして人手確認対象（Include 相当）とする。再試行は LLM 反復（8.1 の実行設定 4）として数えない。開発段階の試算に用いた実装は合計 5 回まで試行していた（Qwen3.8 27B は全件 1 回、DeepSeek V4.1 Flash は 14,941 件中 23 件が 2 回以上）

## 4. 判定

出力値がしきい値 **0.3** 以上なら positive、未満なら negative（3 モデル共通）。PROTOCOL.md 18 章の人手確認対象（タイトルの無い文献、再試行しても出力値を得られない文献）は positive として扱う。抄録が無いことは、v1.15 から人手確認対象とする理由にしない（抄録が無く、かつタイトルの欠損や処理の失敗が重なる文献は、人手確認対象のままである）。

## 5. 試算で用いた実装

リポジトリ管理外（`simulation/results/oss-pilot-20261001/`）。この仕様の 3 は `run_openrouter.py` の実装を基礎とする（再試行の回数だけが異なる）。

| ファイル | SHA-256 |
|---|---|
| `run_openrouter.py`（要求と出力値の算出） | `63c0f8501f3cc20a036fb0baee0d043e7f91db540f0feaa69d28c37a1fbe311a` |
| `make_subset.py`（試算用の抽出） | `2aafcd1aa4da3138127fe95f286768dc4c19e884131ac7d58ca333ed02c7613e` |
| `compare_design.py`（Jev との比較の集計） | `4a4d74d8807be57c355f20f3d1d371197206e8921e9539cee40d9f60579ecd5e` |

Jev の要求は `titan-sr-jev-replication` リポジトリの `src/typesafe.ts` と `config.json` による。
