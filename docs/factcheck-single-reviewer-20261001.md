# 1 人スクリーニング精度の出典照合（2026-10-01）

- 対象ドキュメント: memory/single-reviewer-screening-accuracy-sources.md（tiab-screening-simulation のプロジェクトメモ）
- 確認ページ: https://claude.ai/artifact/LsaTFHpUBUCk6wv83bdfBv
- 確認ページのデータベースには各行の最新の判断だけが残り、変更履歴は残らない。そのためこの Markdown を記録の正とする。
- 原文取得の方法: chrome-headless: 12件、requests: 7件
- 「AI の読み」は引用抽出を担当したサブエージェントの判定であり、「確認者」列が最終判断である。

## 要修正と反映

| ID | セクション | ラベル | タグ | 記載 | メモ | 反映 |
| --- | --- | --- | --- | --- | --- | --- |

## 全行の判断

| ID | セクション | ラベル | タグ | 記載 | AI の読み | 確認者 | メモ |
| --- | --- | --- | --- | --- | --- | --- | --- |
| gart-single@GART2020 | Gartlehner ら 2020（J Clin Epidemiol 121:20-28） | 1 人の精度 | 数値 | 1 人の抄録スクリーニングは感度 86.6%（95% CI 80.6〜91.2）、特異度 79.2%（77.4〜80.9）。適格文献の 13% を見落とす。 | 一致 | OK |  |
| gart-dual@GART2020 | Gartlehner ら 2020（J Clin Epidemiol 121:20-28） | 2 人の精度 | 数値 | 2 人の抄録スクリーニングは感度 97.5%（95% CI 95.1〜98.8）、特異度 68.7%（66.4〜71.0）。見落としは 3%。 | 一致 | OK |  |
| gart-design@GART2020 | Gartlehner ら 2020（J Clin Epidemiol 121:20-28） | デザインと規模 | 方法 | Cochrane Crowd を使ったランダム化比較試験。280 人が 2,000 抄録に対して 24,942 件の判定を行った（1 抄録あたり平均 12 回）。 | 一致 | OK |  |
| gart-reference@GART2020 | Gartlehner ら 2020（J Clin Epidemiol 121:20-28） | 参照基準（正解） | 方法 | 正解は、公表済みの 2 本の系統的レビューの判定（タイトル・抄録段階の合議後の判定ではなく、レビューの組み入れ結果）。 | 一致 | OK |  |
| waff-n@WAFF2019 | Waffenschmidt ら 2019（BMC Med Res Methodol 19:132） | 対象 | 方法 | 4 つの評価研究、23 回の 1 人スクリーニング（12 のスクリーニング課題、査読者 9 人）を対象にした。 | 一致 | OK |  |
| waff-median@WAFF2019 | Waffenschmidt ら 2019（BMC Med Res Methodol 19:132） | 見落とし割合 | 数値 | 1 人スクリーニングで見落とした研究の割合は中央値 5%（範囲 0〜58%）。 | 一致 | OK |  |
| waff-experience@WAFF2019 | Waffenschmidt ら 2019（BMC Med Res Methodol 19:132） | 経験による差 | 数値 | 経験者 6 人では見落としの中央値 3%（範囲 0〜21%）、経験の浅い 3 人では 13%（範囲 0〜58%）。 | 一致 | OK |  |
| waff-reference@WAFF2019 | Waffenschmidt ら 2019（BMC Med Res Methodol 19:132） | 参照基準（正解） | 方法 | 正解は 2 人による通常のスクリーニングの結果（最終的に組み入れられた研究）。 | 一部一致 | OK |  |
| nama-n@NAMA2021 | Nama ら 2021（Syst Rev 10:98） | 対象 | 方法 | 24 本の系統的レビュー。適格 930 件、不適格 27,390 件の文献を含む。 | 一致 | OK |  |
| nama-loss@NAMA2021 | Nama ら 2021（Syst Rev 10:98） | 1 人で除外した場合 | 数値 | 1 人の判定だけで除外すると、感度が平均 8.6% 低下する（95% CI 6.0〜12.1）。 | 一致 | OK |  |
| nama-two@NAMA2021 | Nama ら 2021（Syst Rev 10:98） | 除外理由 2 つ以上 | 数値 | 除外理由が 2 つ以上ある文献だけを 1 人で除外するなら、感度の低下は平均 1.2%（95% CI 0.5〜3.1）。 | 一致 | OK |  |
| nama-reference@NAMA2021 | Nama ら 2021（Syst Rev 10:98） | 参照基準（正解） | 方法 | 正解は、2 人スクリーニングで行われた元のレビューにおける適格判定（最終的な適格文献）。 | 一致 | OK |  |
| wang-rate@WANG2020 | Wang ら 2020（PLoS One 15(1):e0227742） | 誤り率 | 数値 | 抄録スクリーニングでの人の誤り率は 10.76%（95% CI 7.43〜14.09）。 | 一致 | OK |  |
| wang-n@WANG2020 | Wang ら 2020（PLoS One 15(1):e0227742） | 対象 | 方法 | 25 本の系統的レビュー、139,467 文献、329,332 件の判定（うち抄録段階 278,934 件）。 | 一部一致 | OK |  |
| wang-inclusion@WANG2020 | Wang ら 2020（PLoS One 15(1):e0227742） | 組み入れ率 | 数値 | 抄録段階の組み入れ率は 18.07%、全文確認後の最終組み入れ率は 5.48%。 | 一致 | OK |  |
| wang-definition@WANG2020 | Wang ら 2020（PLoS One 15(1):e0227742） | 誤りの定義 | 方法 | 誤りは「1 人の抄録判定が、最終的な組み入れリストと食い違ったもの」で、誤って含めた分と誤って除外した分の合計。分母は抄録判定の総数（文献数×2）。 | 一致 | OK |  |
| wang-no-breakdown@WANG2020 | Wang ら 2020（PLoS One 15(1):e0227742） | 感度は出せない | 解釈 | 誤って含めた割合と誤って除外した割合の内訳は本文に報告されておらず、1 人の感度（見落とし割合）はこの論文からは分からない。 | 一致 | OK |  |
| wang-limit@WANG2020 | Wang ら 2020（PLoS One 15(1):e0227742） | 限界 | 方法 | 2 人とも誤って除外した文献は評価できない（著者自身が限界として挙げている）。 | 一致 | OK |  |
| wang-pairing@WANG2020 | Wang ら 2020（PLoS One 15(1):e0227742） | 著者の示唆 | 解釈 | 著者は、自動化ツールを 1 人の査読者として、もう 1 人の人間の査読者と組ませることができると述べている。 | 一致 | OK |  |

## 引用した原文

### gart-single@GART2020 1 人の精度（数値）

- 出典: https://www.jclinepi.com/article/S0895-4356(19)30982-5/fulltext
- 注意: 引用の冒頭がページ内に複数回出ます。最初の出現に飛びます
- AI の読み（一致）: 感度 86.6%（80.6〜91.2）・特異度 79.2%（77.4〜80.9）は本文の結果と一致。見落としは抄録・表題では 13%、本文の結果では 13.4%（メモは丸めた値）。
- > 13.4% of relevant studies (sensitivity: 86.6%; 95% confidence interval [CI], 80.6%–91.2%)  
  [原文でハイライト](https://www.jclinepi.com/article/S0895-4356(19)30982-5/fulltext#:~:text=13.4%25%20of%20relevant%20studies%20%28sensitivity%3A%2086.6%25%3B%2095%25%20confidence%20interval%20%5BCI%5D%2C%2080.6%25%E2%80%9391.2%25%29)
- > Corresponding specificities were 79.2% (95% CI, 77.4%–80.9%) for single-reviewer screening and 68.7% (95% CI, 66.4%–71.0%) for dual-reviewer screening  
  [原文でハイライト](https://www.jclinepi.com/article/S0895-4356(19)30982-5/fulltext#:~:text=Corresponding%20specificities%20were%2079.2%25%20%2895%25%20CI%2C%2077.4%25%E2%80%9380.9%25%29,68.7%25%20%2895%25%20CI%2C%2066.4%25%E2%80%9371.0%25%29%20for%20dual%2Dreviewer%20screening)

### gart-dual@GART2020 2 人の精度（数値）

- 出典: https://www.jclinepi.com/article/S0895-4356(19)30982-5/fulltext
- 注意: 引用の冒頭がページ内に複数回出ます。最初の出現に飛びます
- AI の読み（一致）: 感度 97.5%（95.1〜98.8）・特異度 68.7%（66.4〜71.0）は本文と一致。見落としは抄録では 3%、本文の結果では 2.5%（メモは抄録の丸めた値）。
- > 2.5% of relevant studies (sensitivity: 97.5%; 95% CI, 95.1%–98.8%)  
  [原文でハイライト](https://www.jclinepi.com/article/S0895-4356(19)30982-5/fulltext#:~:text=2.5%25%20of%20relevant%20studies%20%28sensitivity%3A%2097.5%25%3B%2095%25%20CI%2C%2095.1%25%E2%80%9398.8%25%29)
- > Corresponding specificities were 79.2% (95% CI, 77.4%–80.9%) for single-reviewer screening and 68.7% (95% CI, 66.4%–71.0%) for dual-reviewer screening  
  [原文でハイライト](https://www.jclinepi.com/article/S0895-4356(19)30982-5/fulltext#:~:text=Corresponding%20specificities%20were%2079.2%25%20%2895%25%20CI%2C%2077.4%25%E2%80%9380.9%25%29,68.7%25%20%2895%25%20CI%2C%2066.4%25%E2%80%9371.0%25%29%20for%20dual%2Dreviewer%20screening)

### gart-design@GART2020 デザインと規模（方法）

- 出典: https://www.jclinepi.com/article/S0895-4356(19)30982-5/fulltext
- AI の読み（一致）: 280 人・24,942 件・2,000 抄録・平均 12 回（範囲 5〜22 回）はすべて原文どおり。Cochrane Crowd 上の並行群ランダム化比較試験であることも表題・方法に明記されている。
- > Two hundred and eighty participants made 24,942 screening decisions on 2,000 randomly selected abstracts from the reference standard reviews.  
  [原文でハイライト](https://www.jclinepi.com/article/S0895-4356(19)30982-5/fulltext#:~:text=Two%20hundred%20and%20eighty%20participants%20made%2024%2C942,selected%20abstracts%20from%20the%20reference%20standard%20reviews.)
- > On average, each of the 2,000 randomly selected abstracts was screened 12 times (range 5 to 22 times).  
  [原文でハイライト](https://www.jclinepi.com/article/S0895-4356(19)30982-5/fulltext#:~:text=On%20average%2C%20each%20of%20the%202%2C000%20randomly,12%20times%20%28range%205%20to%2022%20times%29.)

### gart-reference@GART2020 参照基準（正解）（方法）

- 出典: https://www.jclinepi.com/article/S0895-4356(19)30982-5/fulltext
- AI の読み（一致）: 主解析の参照基準は 2 本のレビューの「最終的な組み入れ・除外の判定」（全文確認後の組み入れ結果）で、抄録段階の判定ではない。抄録段階の判定との一致は副次評価項目として別に報告されている。
- > Decisions about inclusions and exclusions of studies in the two selected systematic reviews (i.e., the final decisions about inclusions or exclusions of publications) served as reference standards.  
  [原文でハイライト](https://www.jclinepi.com/article/S0895-4356(19)30982-5/fulltext#:~:text=Decisions%20about%20inclusions%20and%20exclusions%20of%20studies,exclusions%20of%20publications%29%20served%20as%20reference%20standards.)
- > each set of 100 abstracts contained at least 15% of abstracts coded as “Includes” and at least 4% of abstracts of studies that were included in the reference standard systematic reviews  
  [原文でハイライト](https://www.jclinepi.com/article/S0895-4356(19)30982-5/fulltext#:~:text=each%20set%20of%20100%20abstracts%20contained%20at,included%20in%20the%20reference%20standard%20systematic%20reviews)

### waff-n@WAFF2019 対象（方法）

- 出典: https://link.springer.com/article/10.1186/s12874-019-0782-0
- AI の読み（一致）: 4 つの評価研究、23 回の 1 人スクリーニング、12 のスクリーニング課題、査読者 9 人は本文の結果と一致。
- > The 4 evaluations investigated a total of 23 single screenings (12 sets for screening conducted by 9 reviewers).  
  [原文でハイライト](https://bmcmedresmethodol.biomedcentral.com/articles/10.1186/s12874-019-0782-0#:~:text=The%204%20evaluations%20investigated%20a%20total%20of,sets%20for%20screening%20conducted%20by%209%20reviewers%29.)

### waff-median@WAFF2019 見落とし割合（数値）

- 出典: https://link.springer.com/article/10.1186/s12874-019-0782-0
- AI の読み（一致）: 中央値 5%（範囲 0〜58%）は本文の結果と一致（23 回・41,730 文献での値）。
- > In 23 screenings conducted by 9 reviewers, 41,730 references were screened; the median proportion of missed studies was 5% (range 0 to 58%).  
  [原文でハイライト](https://bmcmedresmethodol.biomedcentral.com/articles/10.1186/s12874-019-0782-0#:~:text=In%2023%20screenings%20conducted%20by%209%20reviewers%2C,studies%20was%205%25%20%28range%200%20to%2058%25%29.)

### waff-experience@WAFF2019 経験による差（数値）

- 出典: https://link.springer.com/article/10.1186/s12874-019-0782-0
- AI の読み（一致）: 経験者 6 人で中央値 3%（0〜21%）、残る 3 人で 13%（0〜58%）は本文と一致。事後のサブグループ解析であり、経験者 15 回・経験の浅い人 8 回の判定に基づく。
- > proportion of missed studies for the experienced reviewers was 3% (range: 0 to 21%) and 13% for the 3 other reviewers (range: 0 to 58%)  
  [原文でハイライト](https://bmcmedresmethodol.biomedcentral.com/articles/10.1186/s12874-019-0782-0#:~:text=proportion%20of%20missed%20studies%20for%20the%20experienced,3%20other%20reviewers%20%28range%3A%200%20to%2058%25%29)
- > 15 of the 23 screenings were conducted by 6 experienced reviewers and 8 by the 3 reviewers with less experience  
  [原文でハイライト](https://bmcmedresmethodol.biomedcentral.com/articles/10.1186/s12874-019-0782-0#:~:text=15%20of%20the%2023%20screenings%20were%20conducted,by%20the%203%20reviewers%20with%20less%20experience)

### waff-reference@WAFF2019 参照基準（正解）（方法）

- 出典: https://link.springer.com/article/10.1186/s12874-019-0782-0
- AI の読み（一部一致）: 参照基準が 2 人スクリーニングであることは本文で確認できる。「最終的に組み入れられた研究」に対して測ったかどうかは、各評価研究の定義を載せた Table 1 が取得テキストに含まれず確認できない（本文は評価対象がタイトル・抄録段階のみと述べるだけ）。
- > We expected the most frequent comparison to be single versus double screening (i.e. the gold standard applied in the evaluations; see Table 1 for definitions).  
  [原文でハイライト](https://bmcmedresmethodol.biomedcentral.com/articles/10.1186/s12874-019-0782-0#:~:text=We%20expected%20the%20most%20frequent%20comparison%20to,the%20evaluations%3B%20see%20Table%201%20for%20definitions%29.)
- > All evaluations only examined title and abstract screening.  
  [原文でハイライト](https://bmcmedresmethodol.biomedcentral.com/articles/10.1186/s12874-019-0782-0#:~:text=All%20evaluations%20only%20examined%20title%20and%20abstract%20screening.)

### nama-n@NAMA2021 対象（方法）

- 出典: https://link.springer.com/article/10.1186/s13643-021-01632-6
- AI の読み（一致）: 930 件・27,390 件は抄録の記載と一致（本文は導出群 325/8,661、検証群 605/18,729 と分けて報告し、合計は一致）。24 本のうち 3 本は scoping review。
- > The 24 SRs included 930 eligible and 27390 ineligible citations.  
  [原文でハイライト](https://systematicreviewsjournal.biomedcentral.com/articles/10.1186/s13643-021-01632-6#:~:text=The%2024%20SRs%20included%20930%20eligible%20and%2027390%20ineligible%20citations.)
- > In total, 24 reviews were evaluated in this study (Table 2, Additional table 3) including 21 systematic reviews (14 of which involved a meta-analysis) and 3 scoping reviews.  
  [原文でハイライト](https://systematicreviewsjournal.biomedcentral.com/articles/10.1186/s13643-021-01632-6#:~:text=In%20total%2C%2024%20reviews%20were%20evaluated%20in,involved%20a%20meta%2Danalysis%29%20and%203%20scoping%20reviews.)

### nama-loss@NAMA2021 1 人で除外した場合（数値）

- 出典: https://link.springer.com/article/10.1186/s13643-021-01632-6
- 注意: 引用の冒頭がページ内に複数回出ます。最初の出現に飛びます
- AI の読み（一致）: 8.6%（6.0〜12.1）は一致。ただし 24 本全体ではなく導出群（10 本、適格 325 件）だけの値。2 人のどちらかが除外した適格文献は 17.2% で、8.6% は 1 人目を無作為に選んだときの平均。
- > The average loss of sensitivity for single-review assessment was calculated to be 8.6% (95%CI, 6.0–12.1%).  
  [原文でハイライト](https://systematicreviewsjournal.biomedcentral.com/articles/10.1186/s13643-021-01632-6#:~:text=The%20average%20loss%20of%20sensitivity%20for%20single%2Dreview,was%20calculated%20to%20be%208.6%25%20%2895%25CI%2C%206.0%E2%80%9312.1%25%29.)
- > In the derivation set, 56 (17.2%) of the 325 true positives (eligible) citations were excluded by one reviewer (false negative).  
  [原文でハイライト](https://systematicreviewsjournal.biomedcentral.com/articles/10.1186/s13643-021-01632-6#:~:text=In%20the%20derivation%20set%2C%2056%20%2817.2%25%29%20of,were%20excluded%20by%20one%20reviewer%20%28false%20negative%29.)

### nama-two@NAMA2021 除外理由 2 つ以上（数値）

- 出典: https://link.springer.com/article/10.1186/s13643-021-01632-6
- AI の読み（一致）: 1.2%（0.5〜3.1）は一致。これも導出群（10 本）での値で、8.6% の低下のうち除外理由 2 つ以上の文献が占める分として報告されている。
- > For the 3674 citations with ≥2 exclusion criteria selected, they accounted for 1.2% (95%CI, 0.5–3.1%) of the loss in sensitivity  
  [原文でハイライト](https://systematicreviewsjournal.biomedcentral.com/articles/10.1186/s13643-021-01632-6#:~:text=For%20the%203674%20citations%20with%20%E2%89%A52%20exclusion,%2895%25CI%2C%200.5%E2%80%933.1%25%29%20of%20the%20loss%20in%20sensitivity)
- > Excluding citations with ≥2 exclusion criteria led to 1.2% average loss of sensitivity (95%CI, 0.5–3.1%).  
  [原文でハイライト](https://systematicreviewsjournal.biomedcentral.com/articles/10.1186/s13643-021-01632-6#:~:text=Excluding%20citations%20with%20%E2%89%A52%20exclusion%20criteria%20led,1.2%25%20average%20loss%20of%20sensitivity%20%2895%25CI%2C%200.5%E2%80%933.1%25%29.)

### nama-reference@NAMA2021 参照基準（正解）（方法）

- 出典: https://link.springer.com/article/10.1186/s13643-021-01632-6
- AI の読み（一致）: 適格は、2 人が独立に判定した元のレビューの最終的な適格文献リスト（true positives）。抄録（中央値 555）と全文（中央値 119.5）の後に残った文献（中央値 26）なので全文確認後の判定だが、「全文確認後」と明記した文は無い。
- > the final list of citations determined to be eligible by the expert reviewers (true positives)  
  [原文でハイライト](https://systematicreviewsjournal.biomedcentral.com/articles/10.1186/s13643-021-01632-6#:~:text=the%20final%20list%20of%20citations%20determined%20to%20be%20eligible%20by%20the%20expert%20reviewers%20%28true%20positives%29)
- > Reviews screened a median of 555 abstracts (range: 232–9648) and 119.5 full-texts (range: 15–453), and identified a median of 26 eligible citations (range: 2–159).  
  [原文でハイライト](https://systematicreviewsjournal.biomedcentral.com/articles/10.1186/s13643-021-01632-6#:~:text=Reviews%20screened%20a%20median%20of%20555%20abstracts,median%20of%2026%20eligible%20citations%20%28range%3A%202%E2%80%93159%29.)

### wang-rate@WANG2020 誤り率（数値）

- 出典: https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0227742
- AI の読み（一致）: 誤り率 10.76%（95% CI 7.43〜14.09）は本文の結果と一致。
- > The total error rate was 10.76% (95% CI: 7.43% to 14.09%).  
  [原文でハイライト](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0227742#:~:text=The%20total%20error%20rate%20was%2010.76%25%20%2895%25%20CI%3A%207.43%25%20to%2014.09%25%29.)

### wang-n@WANG2020 対象（方法）

- 出典: https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0227742
- AI の読み（一部一致）: 25 本・139,467 文献・329,332 件は本文と一致。「抄録段階 278,934 件」は本文の文章には無く、Table 1 の Decisions after abstract screening の行にある（PMC 版全文 PMC6959565 で確認）。出版社ページでは表が画像のため、この数値は引用での照合ができていない。なお査読者数は抄録 86 人、本文と Table 1 は 85 人で食い違う。
- > These systematic reviews included 139,467 citations, representing 329,332 inclusion and exclusion decisions from 85 unique reviewers.  
  [原文でハイライト](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0227742#:~:text=These%20systematic%20reviews%20included%20139%2C467%20citations%2C%20representing,and%20exclusion%20decisions%20from%2085%20unique%20reviewers.)
- > This study of 329,332 abstract screening decisions made by a large, diverse group of systematic reviewers  
  [原文でハイライト](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0227742#:~:text=This%20study%20of%20329%2C332%20abstract%20screening%20decisions,a%20large%2C%20diverse%20group%20of%20systematic%20reviewers)

### wang-inclusion@WANG2020 組み入れ率（数値）

- 出典: https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0227742
- AI の読み（一致）: 抄録段階の組み入れ率 18.07%（12.65〜23.48）、全文確認後の最終組み入れ率 5.48%（2.38〜8.58）は本文と一致。
- > Abstract screening inclusion rate was 18.07% (95% CI: 12.65% to 23.48%) of the citations identified through literature search.  
  [原文でハイライト](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0227742#:~:text=Abstract%20screening%20inclusion%20rate%20was%2018.07%25%20%2895%25,of%20the%20citations%20identified%20through%20literature%20search.)
- > Final inclusion rate after full text screening was 5.48% of the citations identified through literature search included in the systematic review (95% confidence interval (CI): 2.38% to 8.58%).  
  [原文でハイライト](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0227742#:~:text=Final%20inclusion%20rate%20after%20full%20text%20screening,%2895%25%20confidence%20interval%20%28CI%29%3A%202.38%25%20to%208.58%25%29.)

### wang-definition@WANG2020 誤りの定義（方法）

- 出典: https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0227742
- AI の読み（一致）: 誤りの定義（1 人の抄録判定が、全文確認後の最終組み入れリストと食い違うこと。誤った組み入れと誤った除外の両方）と、分母（抄録判定の総数＝文献数×2）は原文どおり。
- > An error was defined as a decision made by a single reviewer in abstract screening that was inconsistent (i.e., false inclusion or false exclusion) with the final included list of studies  
  [原文でハイライト](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0227742#:~:text=An%20error%20was%20defined%20as%20a%20decision,with%20the%20final%20included%20list%20of%20studies)
- > We calculated error rate as the number of errors divided by the total number of screened abstracts (the total number of citations*2).  
  [原文でハイライト](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0227742#:~:text=We%20calculated%20error%20rate%20as%20the%20number,screened%20abstracts%20%28the%20total%20number%20of%20citations%2A2%29.)

### wang-no-breakdown@WANG2020 感度は出せない（解釈）

- 出典: https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0227742
- AI の読み（一致）: false inclusion・false exclusion・false positive/negative・sensitivity・specificity・recall・missed を全文検索したが、内訳の数値も感度の数値も無く、合算の誤り率だけが報告されている。Table 1・2 は画像で、取得テキストに中身が無いため表の中は未確認。
- > The error rate (false inclusion and false exclusion) during abstract screening was 10.76%, which varied from 5.76% to 21.11%, depending on clinical areas and question types.  
  [原文でハイライト](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0227742#:~:text=The%20error%20rate%20%28false%20inclusion%20and%20false,depending%20on%20clinical%20areas%20and%20question%20types.)
- > Table 2. Error and inclusion rates by topic area and type of review questions.  
  [原文でハイライト](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0227742#:~:text=Table%202.%20Error%20and%20inclusion%20rates%20by%20topic%20area%20and%20type%20of%20review%20questions.)

### wang-limit@WANG2020 限界（方法）

- 出典: https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0227742
- AI の読み（一致）: 考察の限界の段落に、2 人とも除外した抄録は工程から消えるので 2 人そろっての誤除外は評価できないと書かれている。
- > When both reviewers agree on excluding an abstract, this abstract disappears from the process; thus, a dual erroneous exclusion cannot be assessed.  
  [原文でハイライト](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0227742#:~:text=When%20both%20reviewers%20agree%20on%20excluding%20an,a%20dual%20erroneous%20exclusion%20cannot%20be%20assessed.)

### wang-pairing@WANG2020 著者の示唆（解釈）

- 出典: https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0227742
- AI の読み（一致）: 原文どおり。ただし「人と同程度の誤り率に達すれば十分かもしれない。そうであれば」という条件付きの記述で、無条件に組ませられると述べているわけではない。
- > If this is the case, then these tools can serve as a single reviewer that gets paired with a second human reviewer.  
  [原文でハイライト](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0227742#:~:text=If%20this%20is%20the%20case%2C%20then%20these,gets%20paired%20with%20a%20second%20human%20reviewer.)
- > Thus, when developing and refining an automation tool, achieving error rates similar to humans may be adequate.  
  [原文でハイライト](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0227742#:~:text=Thus%2C%20when%20developing%20and%20refining%20an%20automation,rates%20similar%20to%20humans%20may%20be%20adequate.)

