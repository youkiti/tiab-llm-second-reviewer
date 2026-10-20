# MECIR と Cochrane Handbook の該当箇所（含意の節の出典、2026-10-21）

研究責任者の提案（2026-10-21）「MECIR や Cochrane Handbook の組み入れ基準のところに、RCT の二次解析の扱いと、対象者（P）や介入（I）の一部に当たる研究を組み入れるかを、より操作的に書くべきである」の前提として、現行の指針を原文で確かめた。

## 取得と照合の方法

- 調べもの：codex CLI（`gpt-6.1-sol`、`--search`、読み取り専用）に、主張ごとに出典と逐語の引用を組で返させた（指示書と回答は Spark の `~/tmp/mecir/`）。
- 原文：Claude が Spark から 2026-10-21 に取得した HTML（同じフォルダ）。下の表の引用は、すべて HTML から取り出した本文と、verify-citations の `vc_common.normalize` で正規化して部分一致を確かめた（落ち0）。
- 照合が示すのは引用の実在まで。主張を支えるかは、前後の文脈を読んで Claude が判断した（下の「読み方」）。

| 出典 | 版 | 取得した HTML の SHA-256（先頭12桁） |
|---|---|---|
| [MECIR, Selecting studies to include in the review (C39–C42)](https://www.cochrane.org/authors/handbooks-and-manuals/mecir-manual/standards-conduct-new-cochrane-intervention-reviews-c1-c75/performing-review-c24-c75/selecting-studies-include-review-c39-c42) | Version August 2023 | 9c68aac01399 |
| [MECIR, Setting eligibility criteria for including studies in the review (C5–C13)](https://www.cochrane.org/authors/handbooks-and-manuals/mecir-manual/standards-conduct-new-cochrane-intervention-reviews-c1-c75/developing-protocol-review-c1-c23/setting-eligibility-criteria-including-studies-review-c5-c13) | Version August 2023 | 0dc4881211bd |
| [Cochrane Handbook, Chapter 3](https://www.cochrane.org/authors/handbooks-and-manuals/handbook/current/chapter-03) | current（章内表記 v6.5） | 29ec61d75884 |
| [Cochrane Handbook, Chapter 4](https://www.cochrane.org/authors/handbooks-and-manuals/handbook/current/chapter-04) | current（章内表記 v6.5.1） | 813ef2234d76 |
| [Cochrane Handbook, Chapter 5](https://www.cochrane.org/authors/handbooks-and-manuals/handbook/current/chapter-05) | current（章内表記 v6.5） | 1bf28ab185f4 |
| [Handbook: Versions and changes](https://www.cochrane.org/authors/handbooks-and-manuals/handbook/versions-and-changes-handbook) | — | d3619b9b0904 |
| [MECIR manual（トップ）](https://www.cochrane.org/authors/handbooks-and-manuals/mecir-manual) | — | b5f879a7fe84 |

## 引用（照合済み）

| 主張 | 出典の箇所 | 逐語の引用 |
|---|---|---|
| 同じ研究の複数の報告をまとめ、研究を単位にする（必須） | MECIR C42 | "Collate multiple reports of the same study, so that each study, rather than each report, is the unit of interest in the review." |
| 二次的な報告は捨てない | MECIR C42 | "Secondary reports of a study should not be discarded" |
| 抄録の段階では広めに残す | Handbook 4.6.3 | "authors should generally be over-inclusive at this stage" |
| 報告を研究に紐づけるのは全文を取り寄せた後 | Handbook 4.6.3 | "Link together multiple reports of the same study" |
| 適格な参加者が一部だけの研究の扱いを事前に定める（強く望ましい） | MECIR C6 | "Define in advance how studies that include only a subset of relevant participants will be addressed." |
| C6 の想定する状況 | MECIR C6 | "for example when an age cut-off is used in the review’s eligibility criteria" |
| 部分集団の扱いの2つの道 | Handbook 3.2.1 | "limiting the scope of the review to exclude certain subpopulations; or maintaining the breadth of the review and addressing subpopulations in the analysis" |
| 参加者の基準を曖昧さなく事前に定義する（必須） | MECIR C5 | "Predefining unambiguous criteria for participants" |

## 読み方（Claude の判断）

- 関連報告は、全文の段階で研究に紐づける手順になっている。二次解析や付随研究の報告を、抄録の段階でどう判定するかの操作的な規則は見つからなかった（codex も「見つからなかった」と回答。見つからないことは、無いことの証明ではない）。
- MECIR C6 が扱うのは、1つの研究に適格な参加者と不適格な参加者が混ざる場合で、参加者全員がレビューの対象の一部に限られる研究（この研究の部分集団型）は直接には扱っていない。Handbook 3.2.1 は、部分集団をレビューの範囲の問題として扱っている。
