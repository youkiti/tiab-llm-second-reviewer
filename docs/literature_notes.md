# 関連文献メモ

プロトコル本文（PROTOCOL.md）の参考文献とは別に、策定後に目にした関連文献を記録する。ここへの追記はプロトコル変更ではない。本文へ引用を加える場合は CLAUDE.md の手順（D-##・CHANGELOG・参考文献番号の整合）に従う。

---

## Tahmo NB, et al. 2026（J Clin Epidemiol, Journal Pre-proof）

- 書誌: Tahmo NB, Noah A, Odhiambo B, et al. Human-in-the-loop machine learning with community engagement reduces title, abstract and full-text screening workload in knowledge synthesis. *J Clin Epidemiol*. 2026 (in press). doi:10.1016/j.jclinepi.2026.112541
- URL: https://www.jclinepi.com/article/S0895-4356(26)00417-8/fulltext
- 記録日: 2026-09-29
- 性格: 1本のスコーピングレビュー（感染症数理モデルにおけるコミュニティ参加）での適用報告。**ケースレポート的な文献**で、複数レビューにわたる検証ではない。

### 内容の要点

- 検索 16,629件 → 重複除去後 9,846件（R での追加重複除去後 9,841件）をT/Aスクリーニング。
- T/A段階: 人手ラベル 4,485件（包含 2,186／除外 2,299）でランダムフォレスト（TF-IDF、uni/bigram）を学習し、未ラベル 5,356件を分類。70/30 層別分割のテストセットで感度 86.7%（95%CI 84.1–89.4）、特異度 71.8%、AUC 86.4%。T/Aの作業量削減 48.3%。
- 全文段階: 2,786件をキーワードのBoolean（感染症 AND モデル AND 参加）で機械的に選別して1,637件を除外し、残り1,149件のうち313件を人手ラベル（包含65）→ リッジ・ロジスティック回帰で感度 82.6%（95%CI 66.7–95.8）。作業量削減 81.3%。
- 感度の閾値は事前に80%と設定（RAISE は閾値を定めていない、と本文で明記）。ラベル件数は事前に決めていない。

### 本研究（プロトコル）との関係

- **有病率推定への示唆**: T/Aの人手ラベルは Covidence の「Most relevant」順で選ばれており、無作為標本ではない。ラベル集合の包含率は約49%（2,186/4,485）で、全体の包含率とは大きく異なる（著者も limitation で認めている）。優先順位付けで得たラベルから有病率を推定すると偏る実例として使える。
- **感度水準**: 感度80%目標・実測86.7%は、本研究の感度目標95%・主要基準 L95%(π) > 0.90（D-01, D-02）より明らかに低い。実務で「80%」が受け入れられて出版されている事例として、目標水準の議論の対比に使える。
- **評価設計の限界**: 段階ごとに別のラベル集合で評価しており、エンドツーエンドの感度を出せていない（著者自身が limitation と結論で認める）。キーワード選別（1,637件除外）は既知の10本でしか確かめておらず、感度の推定値がない。n=1 レビュー・単一テスト分割であり、「run数を増やしてもレビュー数不足は補えない」という本研究の前提（レビュー＝クラスタ）から見ると、1レビューの結果は一般化の根拠にならない。
- **段階**: 全文段階まで自動化している点は、T/A段階のみを対象とする本研究（D-20）の範囲外。
- 参照基準（人手判定）を誤りのないものとして扱っている点は、本研究の D-03 と同じ立場。

---

## Vembye MH, et al. 2025（Psychological Methods、独立したヒト判定の公開データ）

- 書誌：Vembye MH, Christensen J, Mølgaard AB, Schytt FLW. Generative pretrained transformer models can function as highly reliable second screeners of titles and abstracts in systematic reviews: A proof of concept and common guidelines. *Psychological Methods*. 2025 年オンライン公開。[doi:10.1037/met0000769](https://doi.org/10.1037/met0000769)、[PubMed](https://pubmed.ncbi.nlm.nih.gov/40638273/)。
- データ：[MikkelVembye/screen_benchmarks](https://github.com/MikkelVembye/screen_benchmarks)。調査時に取得した revision は `321aad01b6c2ebe3fcdeb7e069a008c39060869f`。README が引用する 2024 年プレプリントと、2025 年の掲載論文を区別する。
- 記録日：2026-10-08。
- 調査範囲：公開 README、データのファイル構成、元 HTML・RIS の一例、判定再構成用 R コードを確認した。全レビューの適格性監査とモデル性能の再現は未実施。

### データについて確認した点

- README は Campbell 17 件と NIPH 5 件を説明している。Campbell は社会・教育領域を含み、医学領域だけのベンチマークではない。
- HTML coding report、Include/Exclude T&A RIS、R コードから、レコードごとの個人別判定を復元できる候補がある。`single screener data/*_single_perform_dat_2screen.rds` は集約された成績であり、独立票の表としては使わない。
- `NIPH/NIPH data and analysis.R` の `final_human_decision` はタイトル・抄録段階の Include/Exclude RIS に由来する。最終的な全文組み入れの正解とは区別する。
- `NIPH/WHO QES Chronic Pain/` の元 HTML を予備点検すると、数値の ItemId を持つ 988 行中、判定欄に 2 名の名前がある行は 425 行、1 名は 563 行だった。Includes T&A RIS は 187 件。これは予備集計であり、独立性・抽出方法とともにアダプター実装時に再検証する。全件に独立 2 票があるとは仮定できない。
- HTML の `I/E/D/S flag` にある `(I) Included` はライブラリ内の状態で、適格性の include 判定として使わない。
- README では Adult child ratio qualitative と 12-step は独立二重評価ではなく、co-teaching は個人別成績を抽出できないとされている。保存されているフォルダをそのまま適格レビューとして数えない。
- リポジトリの MIT ライセンスだけから、第三者の抄録や全文の再配布まで許されるとは解釈しない。利用する資料ごとに条件を確認する。

### 本研究での使い方

想定する利用場面は、**対象レビューのリファレンススタンダードがない状態から開始する新規レビュー**である（2026-10-08、研究責任者の補足）。Vembye データでの後ろ向き検証でも、対象レビューの参照ラベル・最終組み入れ一覧・真の組み入れ件数をスクリーニング側に渡さず、この開始条件を再現する。参照ラベルは評価側に分離して保持する。手順の進行中に得られるヒト判定は、取得時点以降、事前に定めた手順で利用できる。

新規にヒト 2 名のスクリーニングを実施するリソースがないため、実際の独立票を使う追加検証の第一候補とする。調整前のヒト 2 票を復元し、ヒト 2 名の OR と、各ヒト 1 名＋AI の OR を同じ対象で比較する。

全文段階の参照基準は、元レビューの本文・補足資料との対応を AI が下書きし、研究責任者が目視確認する。タイトル・抄録段階の合意ラベルを最終組み入れで代用せず、元レビューの結論の復元と新しい適格性判断を区別する。

元のヒト判定を経た最終組み入れを参照するため、ヒト側に有利な偏りと、両者が共通して見落とした研究が分からない限界がある。解釈は元レビューの組み入れ研究の保持を中心とし、実測していない時間短縮や前向き運用での安全性は主張しない。

具体的な作業と受け入れ条件は [Issue #48](https://github.com/youkiti/tiab-screening-simulation/issues/48)、研究の問いと将来の購入データを含む議論は [探索記録 5 節](pre_registration_exploration.md) を参照する。現行 v2.0 の 61 レビュー外部検証とは別の準備作業であり、今回の追記ではプロトコルを変更していない。
