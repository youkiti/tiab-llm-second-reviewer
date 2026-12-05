# 原稿の引用照合の記録（2026-11-02）

- 対象ドキュメント: docs/manuscript_draft.md
- 確認ページ: https://claude.ai/artifact/ArwqpvsQy53ywYVSdTE4Vg
- 確認ページのデータベースには各行の最新の判断だけが残り、変更履歴は残らない。そのためこの Markdown を記録の正とする。
- 原文取得の方法: chrome-headless: 8件、pymupdf: 10件、requests: 14件、wayback: 1件
- 「AI の読み」は引用抽出を担当したサブエージェントの判定であり、「確認者」列が最終判断である。

## 要修正と反映

| ID | セクション | ラベル | タグ | 記載 | メモ | 反映 |
| --- | --- | --- | --- | --- | --- | --- |
| i-mostly@VEMB | Introduction | LLM evaluations |  | evaluations on completed reviews report that they find most eligible studies | human screenersは用語のブレじゃない？ reviewers | Introduction: studies selected by reviewers |
| i-choices@WANG | Introduction | Choices with answers in hand |  | The reported figures also rest on choices made with the answers in hand, such as the cutoff at which recall was measured or prompts and thresholds tuned on the reviews being evaluated | 案どおりに | Introduction: recall read at fixed ranks in a candidate set seeded with the known included studies |
| i-half@VEMB | Introduction | Second screener |  | One option, evaluated so far on completed reviews, keeps a human on every record and lets an LLM replace the second screener. The human and the LLM each read every record, and a record that either selects proceeds to full-text assessment. This gives half the human title-and-abstract decisions by design |  | Introduction: One proposal ... Disagreements are resolved or, if specificity is very high, a record that either selects proceeds |
| d-nowak@NOWA | Discussion | Nowak |  | A replay of AI-assisted single screening in 160 Cochrane reviews found recall below 90% when human and model errors were highly correlated |  | Discussion: simulation sentence states 160 reviews, 100 held out, non-LLM classifier, stress test |
| d-fage1@FAGE | Discussion | Fagerberg design |  | Fagerberg and colleagues let two LLMs exclude records that no human then read, and reported a mean review-level sensitivity of 98.0% across 419 Cochrane reviews |  | Discussion: 361 of 419 Cochrane reviews with at least one inclusion, and first-pass exclusion with a sampled audit |
| d-wang@WANG | Discussion | Ranking tools |  | Ranking tools face the same limit (a high average sensitivity does not guarantee that every review reaches its target) | 追加の文献検索をcodexに | Discussion: replaced with Howard 2020 after a codex literature search (median recall 99%, three of 26 datasets below 95%) |
| d-guid@HAN4 | Discussion | Guidance |  | Guidance expects such refinement (review teams refine their eligibility criteria as they read records) | とはいえ、ヒトが読まないといけない、ということだよね　で、何件くらい読めばいいか、は今後の研究課題 | Discussion: Each of these steps needs a human reading records. Added: How many records a human needs to read for this is an open question |
| d-guid@HAN3 | Discussion | Guidance |  | Guidance expects such refinement (review teams refine their eligibility criteria as they read records) | accepts justified changes | Discussion: Guidance ... accepts justified changes later |
| d-guid@MACD | Discussion | Guidance |  | Guidance expects such refinement (review teams refine their eligibility criteria as they read records) |  | Discussion: guidance sentence reworded to piloting and updating during screening |
| d-pattern@LEE2 | Discussion | LLM screening studies |  | Studies of LLM screening report the same pattern (criteria refined as records are read, criteria fixed in a prompt do not follow) |  | Discussion: reviewers applied eligibility considerations not specified in the prompt [Lee 2026] |
| m-vdata@VEMB | Methods and data availability | Data of external validation 2 |  | real dual-screening votes in 10 reviews from published data, mostly in social science and education |  | Methods: the 10 reviews sentence for external validation 2 corrected |

## 全行の判断

| ID | セクション | ラベル | タグ | 記載 | AI の読み | 確認者 | メモ |
| --- | --- | --- | --- | --- | --- | --- | --- |
| i-single@GART | Introduction | Single screening |  | Screening by one person misses more studies. | 一致 | OK |  |
| i-single@WAFF | Introduction | Single screening |  | Screening by one person misses more studies. | 一致 | OK |  |
| i-minutes@OAMI | Introduction | Time per record |  | at a median of 17.2 minutes per 100 records for each reviewer | 一部一致 | OK |  |
| i-mostly@WANG | Introduction | LLM evaluations |  | evaluations on completed reviews report that they find most eligible studies | 一致 | OK |  |
| i-mostly@FAGE | Introduction | LLM evaluations |  | evaluations on completed reviews report that they find most eligible studies | 一致 | OK |  |
| i-mostly@VEMB | Introduction | LLM evaluations |  | evaluations on completed reviews report that they find most eligible studies | 一部一致 | **要修正** | human screenersは用語のブレじゃない？ reviewers |
| i-uneven@FAGE | Introduction | Variation |  | Sensitivity is uneven across reviews, and what matters to a review team is whether its own review reaches the target | 一部一致 | OK |  |
| i-uneven@CLAR | Introduction | Variation |  | Sensitivity is uneven across reviews, and what matters to a review team is whether its own review reaches the target | 一部一致 | OK | 評価研究間のぶれは、その中でのSRごとの感度のブレで、ロジカルに問題なし！ |
| i-choices@WANG | Introduction | Choices with answers in hand |  | The reported figures also rest on choices made with the answers in hand, such as the cutoff at which recall was measured or prompts and thresholds tuned on the reviews being evaluated | 一部一致 | **要修正** | 案どおりに |
| i-choices@VEMB | Introduction | Choices with answers in hand |  | The reported figures also rest on choices made with the answers in hand, such as the cutoff at which recall was measured or prompts and thresholds tuned on the reviews being evaluated | 一致 | OK |  |
| i-choices@CLAR | Introduction | Choices with answers in hand |  | The reported figures also rest on choices made with the answers in hand, such as the cutoff at which recall was measured or prompts and thresholds tuned on the reviews being evaluated | 一部一致 | OK |  |
| i-half@VEMB | Introduction | Second screener |  | One option, evaluated so far on completed reviews, keeps a human on every record and lets an LLM replace the second screener. The human and the LLM each read every record, and a record that either selects proceeds to full-text assessment. This gives half the human title-and-abstract decisions by design | 一部一致 | **要修正** |  |
| r-spec@VEMB | Results | Human specificity |  | human specificity of 0.98, close to that observed in published data (the outline records 0.977 to 0.988) | 一致 | OK |  |
| d-nowak@NOWA | Discussion | Nowak |  | A replay of AI-assisted single screening in 160 Cochrane reviews found recall below 90% when human and model errors were highly correlated | 一部一致 | **要修正** |  |
| d-fage1@FAGE | Discussion | Fagerberg design |  | Fagerberg and colleagues let two LLMs exclude records that no human then read, and reported a mean review-level sensitivity of 98.0% across 419 Cochrane reviews | 一部一致 | **要修正** |  |
| d-fage2@FAGE | Discussion | Fagerberg misses |  | Yet 56 of 361 reviews still missed at least one inclusion. | 一致 | OK |  |
| d-wang@WANG | Discussion | Ranking tools |  | Ranking tools face the same limit (a high average sensitivity does not guarantee that every review reaches its target) | 一部一致 | **要修正** | 追加の文献検索をcodexに |
| d-guid@HAN4 | Discussion | Guidance |  | Guidance expects such refinement (review teams refine their eligibility criteria as they read records) | 一部一致 | **要修正** | とはいえ、ヒトが読まないといけない、ということだよね　で、何件くらい読めばいいか、は今後の研究課題 |
| d-guid@HAN3 | Discussion | Guidance |  | Guidance expects such refinement (review teams refine their eligibility criteria as they read records) | 一部一致 | **要修正** | accepts justified changes |
| d-guid@MACD | Discussion | Guidance |  | Guidance expects such refinement (review teams refine their eligibility criteria as they read records) | 一部一致 | **要修正** |  |
| d-change@SILA | Discussion | Changes after registration |  | published reviews often change their criteria after registration | 一部一致 | OK |  |
| d-change@SAND | Discussion | Changes after registration |  | published reviews often change their criteria after registration | 一致 | OK |  |
| d-change@HU21 | Discussion | Changes after registration |  | published reviews often change their criteria after registration | 一致 | OK |  |
| d-pattern@HOMI | Discussion | LLM screening studies |  | Studies of LLM screening report the same pattern (criteria refined as records are read, criteria fixed in a prompt do not follow) | 根拠なし | OK |  |
| d-pattern@LEE2 | Discussion | LLM screening studies |  | Studies of LLM screening report the same pattern (criteria refined as records are read, criteria fixed in a prompt do not follow) | 一部一致 | **要修正** |  |
| d-vemb@VEMB | Discussion | Vembye proposal |  | Vembye and colleagues proposed one human with GPT as the second screener | 一致 | OK |  |
| m-vdata@VEMB | Methods and data availability | Data of external validation 2 |  | real dual-screening votes in 10 reviews from published data, mostly in social science and education | 一部一致 | **要修正** |  |
| m-tripod@GALL | Methods and data availability | TRIPOD-LLM |  | TRIPOD-LLM for the evaluation and classification items | 一致 | OK |  |
| m-raise@THOM | Methods and data availability | RAISE 2 |  | the reporting items of RAISE 2 (draft for consultation, version 4, 25 August 2026) | 一致 | OK |  |
| m-flem@FLEM | Methods and data availability | Position statement |  | the position statement on AI use in evidence synthesis | 一致 | OK |  |
| m-asr@VDSC | Methods and data availability | ASReview |  | Active learning (ASReview) | 一致 | OK |  |
| m-gart@GART | Methods and data availability | Human assumptions |  | A human screener has sensitivity 0.87 and specificity 0.80. These values come from the single-screening arm of a randomised trial | 一部一致 | OK | 現状で良い |
| m-repo@VEMB | Methods and data availability | Repository |  | The screening data used in external validation 2 are available from the original authors' repository. | 一致 | OK |  |

## 引用した原文

### i-single@GART Single screening

- 出典: https://www.jclinepi.com/article/S0895-4356(19)30982-5/fulltext
- 注意: 引用の冒頭がページ内に複数回出ます。最初の出現に飛びます
- AI の読み（一致）: 1人のスクリーニングは2人より見落としが多い（13.4% 対 2.5%）。主張は比較の方向だけを述べており、原文が明確に支える。
- > Single-reviewer abstract screening missed 13.4% of relevant studies; by comparison, dual-reviewer abstract screening missed 2.5% of relevant studies.  
  [原文でハイライト](https://doi.org/10.1016/j.jclinepi.2020.01.005#:~:text=Single%2Dreviewer%20abstract%20screening%20missed%2013.4%25%20of%20relevant,abstract%20screening%20missed%202.5%25%20of%20relevant%20studies.)

### i-single@WAFF Single screening

- 出典: https://link.springer.com/article/10.1186/s12874-019-0782-0
- 注意: 引用の冒頭がページ内に複数回出ます。最初の出現に飛びます
- AI の読み（一致）: 系統的レビューの結論が主張をそのまま支える。ただし見落としの中央値は5%（範囲0〜58%）で、著者は経験者なら迅速レビューの近道になりうるとも述べる（主張の方向は変わらない）。
- > Single screening of the titles and abstracts of studies retrieved in bibliographic searches is not equivalent to double screening, as substantially more studies are missed.  
  [原文でハイライト](https://bmcmedresmethodol.biomedcentral.com/articles/10.1186/s12874-019-0782-0#:~:text=Single%20screening%20of%20the%20titles%20and%20abstracts,screening%2C%20as%20substantially%20more%20studies%20are%20missed.)

### i-minutes@OAMI Time per record

- 出典: https://www.jstage.jst.go.jp/article/jea/34/8/34_JE20230227/_pdf
- 注意: PDF はハイライトされません。リンクで該当ページを開き、引用を探してください
- 注意: 引用の冒頭がページ内に複数回出ます。最初の出現に飛びます
- AI の読み（一部一致）: 17.2分は実在するが、原文は「overall processing time for 100 studies」で、5つのCQ単位の値の中央値（P=0.008 は各群5点と整合）と読め、「for each reviewer」とは書いていない。「each individual」と明記された値はCQごとの中央値11.7〜16.3分で、その中央値は14.7分（IQR 11.8〜16.05）となり、17.2（14.2〜18.6）を再現しない。一方、半自動側の1.3（1.0〜2.5）は同じ計算で再現するので、従来法の17.2の成り立ちは本文から不明（eTable 3 は未取得）。算術：3,000件÷100×17.2分×2人÷60＝17.2人時で「about 17 person-hours」は正しいが、17.2が1人あたりである前提に依存する（14.7分なら約15人時）。直し方の案：eTable 3 を確認して1人あたりと確かめる。確かめられなければ「for each reviewer」を外して「at a median of 17.2 minutes per 100 records with conventional screening across five clinical questions」とし、人時の文は「assuming that time applies to each reviewer」と明示するか、14.7分・約15人時に替える。なお対象の査読者の80%は系統的レビューの経験がなく、題材はJ-SSCGの5つのCQに限られる。
- > we found a signiﬁcantly shorter overall processing time for 100 studies associated with the semi-automated screening method (1.3; IQR, 1.0–2.5 min) than with the conventional screening method (17.2; IQR, 14.2–18.6 min)  
  [PDF の p.5 を開く](https://www.jstage.jst.go.jp/article/jea/34/8/34_JE20230227/_pdf#page=5)
- > The median screening time per 100 studies for each individual during the ﬁrst screening was 14.7 minutes (minimum, 13.1; maximum, 18.7 min) for CQ1, 11.9 minutes  
  [PDF の p.4 を開く](https://www.jstage.jst.go.jp/article/jea/34/8/34_JE20230227/_pdf#page=4)

### i-mostly@WANG LLM evaluations

- 出典: https://www.nature.com/articles/s41746-025-01840-7
- AI の読み（一致）: 公表済み100レビュー（がん領域）で、最終組み入れ研究を混ぜた候補2000件の順位づけで K=100 なら8割超と明記され、主張を支える。ただし「most」は順位の切り方に依存する（上位50件では平均43%。本文の話題別 Recall@50 は0.654〜0.713で、原文内の数字も揃っていない）ので、次の文の cutoff の議論と併せて読む必要がある。修正は不要。
- > We found TrialMind can capture most of the target studies (over 80%) when K = 100.  
  [原文でハイライト](https://www.nature.com/articles/s41746-025-01840-7#:~:text=We%20found%20TrialMind%20can%20capture%20most%20of%20the%20target%20studies%20%28over%2080%25%29%20when%20K%20%3D%20100.)
- > Despite the challenge of selecting from a large pool of candidates (n = 2, 000) where candidates were very similar, TrialMind identified an average of 43% of target studies within the top 50.  
  [原文でハイライト](https://www.nature.com/articles/s41746-025-01840-7#:~:text=Despite%20the%20challenge%20of%20selecting%20from%20a,of%20target%20studies%20within%20the%20top%2050.)

### i-mostly@FAGE LLM evaluations

- 出典: https://www.medrxiv.org/content/10.64898/2026.06.02.26354724v1.full
- AI の読み（一致）: 完了済みの Cochrane レビューで最終組み入れに対する平均感度98.0%と報告しており、主張を支える。外部の話題一致の検証は96.7%。査読前の medRxiv である点だけ注意。
- > Gemini-3-flash plus GPT-5.1, achieved a mean review-level sensitivity of 98.0% (95% review-clustered bootstrap interval, 97.3-98.7) across 361 reviews containing at least one included study  
  [原文でハイライト](https://www.medrxiv.org/content/10.64898/2026.06.02.26354724v1.full#:~:text=Gemini%2D3%2Dflash%20plus%20GPT%2D5.1%2C%20achieved%20a%20mean%20review%2Dlevel,reviews%20containing%20at%20least%20one%20included%20study)

### i-mostly@VEMB LLM evaluations

- 出典: C:/tmp/tiab-verify/tmp/vembye.pdf
- 注意: 手元のファイルです。パスをコピーして開き、該当ページを見てください
- AI の読み（一部一致）: GPT-4 の recall は .80〜.984 で「大半を見つける」は支えられるが、正解は最終組み入れでなく抄録段階の人の合意なので eligible studies は言い過ぎで、3実験のうち2つは ongoing のレビュー（公表済みの完了レビューは FFT のみ、ただし人手のスクリーニングは3つとも済み）。案：evaluations on reviews whose screening is already complete report that they find most studies selected by human screeners（他の2出典との整合は親が確認）。
- > Across all experiments, we show that the GPT API models can perform on par with and in some cases even better than typical human screening performance in terms of detecting relevant studies  
  p.3（出典のファイル）
- > Human inclusion at this first level of screening did not necessarily imply that study records were relevant for the final review  
  p.29（出典のファイル）

### i-uneven@FAGE Variation

- 出典: https://www.medrxiv.org/content/10.64898/2026.06.02.26354724v1.full
- AI の読み（一部一致）: 取得文は「見落としのないレビュー305/361」とレビュー単位の見落としが残りうることまでで、感度のばらつきの幅（最小値や分布の数値）は Extended Data Fig. 6 の図にしかなく、本文に記述が無い。「own review が目標に届くかが重要」は原稿の立論で、Fagerberg は言っていない。案：前半は『Fagerberg では 56/361 レビューに見落としがあった』のように事実で書き、後半は引用を外して原稿自身の主張にする。
- > In total, the selected ensemble missed 82 final inclusions pooled across reviews (Extended Data Fig. 6). No included records were missed in 305 of 361 reviews (Extended Data Fig. 6).  
  [原文でハイライト](https://www.medrxiv.org/content/10.64898/2026.06.02.26354724v1.full#:~:text=In%20total%2C%20the%20selected%20ensemble%20missed%2082,of%20361%20reviews%20%28Extended%20Data%20Fig.%206%29.)
- > and above 0.5% in the pooled 600-record AI-excluded audit (one-sided exact 95% upper bound, Clopper-Pearson), but does not exclude review-local misses below those rates  
  [原文でハイライト](https://www.medrxiv.org/content/10.64898/2026.06.02.26354724v1.full#:~:text=and%20above%200.5%25%20in%20the%20pooled%20600%2Drecord,not%20exclude%20review%2Dlocal%20misses%20below%20those%20rates)

### i-uneven@CLAR Variation

- 出典: https://www.cambridge.org/core/journals/research-synthesis-methods/article/generative-artificial-intelligence-use-in-evidence-synthesis-a-systematic-review/2DACF6D129AA6E46CB8A8740A03D0675
- AI の読み（一部一致）: 幅は19件の評価研究の間のもので、単位がレビューではなく研究（ツール・プロンプト・課題が異なる）であり、「同じ手順でもレビューごとに感度がむらになる」ことの根拠にならない。レビューチームにとって自分のレビューが目標に届くかという論点も無い。案：Clark をこの文から外すか、『evaluations differ widely in the share of eligible records wrongly excluded (1% to 83%)』と、評価研究間の差として別に書く。
- > (2) screening made incorrect inclusion decisions ranging from 0% to 29% (median = 10%); and incorrect exclusion decisions ranging from 1% to 83% (median = 28%)  
  [原文でハイライト](https://doi.org/10.1017/rsm.2025.16#:~:text=%282%29%20screening%20made%20incorrect%20inclusion%20decisions%20ranging,from%201%25%20to%2083%25%20%28median%20%3D%2028%25%29)
- > The number of articles screened ranged from 100 to 24,844, while the error rate (records incorrectly included or excluded) ranged from 8% to 71% with a median of 34% (Table 2).  
  [原文でハイライト](https://doi.org/10.1017/rsm.2025.16#:~:text=The%20number%20of%20articles%20screened%20ranged%20from,with%20a%20median%20of%2034%25%20%28Table%202%29.)

### i-choices@WANG Choices with answers in hand

- 出典: https://www.nature.com/articles/s41746-025-01840-7
- AI の読み（一部一致）: recall を k で切って測ったことは確かだが、k を答えを見て選んだとは書かれておらず（20・50・10〜200の固定の指標）、「答えを見た上での選択」は原稿の解釈。評価するレビューでプロンプトや閾値を調整した記述は、スクリーニングについては無い（閾値は無く順位づけ。結果の抽出で分析を見て手順を改良した記述はあるが別の工程）。答えに依存するのは、正解を候補に混ぜた設計と、実地では分からない k の位置。案：Wang は『recall read at fixed ranks in a candidate set seeded with the known included studies』の例としてだけ引き、prompts and thresholds の引用先から外す。
- > To assess the model’s performance, we compute Recall@k: the recall value indicating how many of the ground truth studies appear in the top k ranked candidates.  
  [原文でハイライト](https://www.nature.com/articles/s41746-025-01840-7#:~:text=To%20assess%20the%20model%E2%80%99s%20performance%2C%20we%20compute,appear%20in%20the%20top%20k%20ranked%20candidates.)
- > We then ensured all target papers were included in the candidate set to maintain the integrity of our ground truth data.  
  [原文でハイライト](https://www.nature.com/articles/s41746-025-01840-7#:~:text=We%20then%20ensured%20all%20target%20papers%20were,the%20integrity%20of%20our%20ground%20truth%20data.)

### i-choices@VEMB Choices with answers in hand

- 出典: C:/tmp/tiab-verify/tmp/vembye.pdf
- 注意: 手元のファイルです。パスをコピーして開き、該当ページを見てください
- AI の読み（一致）: プロンプトと採用しきい値を、評価する同じレビューのラベル付き部分集合で調整しており、後半の prompts and thresholds tuned を明確に支える（Table 3 の分母から、調整に使った記録も全件の評価に含まれる）。前半の cutoff at which recall was measured はこの文献の話ではなく、他の出典の担当。
- > Before initiating each classification experiment, we tested and refined our prompts on a subset of the title and abstract records.  
  p.28（出典のファイル）
- > During the test phase in our multi-prompt screening on the TF review, we found that the best screening performances yielded by coding studies as relevant if they were included in at least five of the six prompts  
  p.29（出典のファイル）

### i-choices@CLAR Choices with answers in hand

- 出典: https://www.cambridge.org/core/journals/research-synthesis-methods/article/generative-artificial-intelligence-use-in-evidence-synthesis-a-systematic-review/2DACF6D129AA6E46CB8A8740A03D0675
- AI の読み（一部一致）: 「答えを知った上で」と「評価の段階でプロンプトを調整」は、原稿の中心の主張を明確に支える（19件の多くが高リスクまたは不明とされた領域の理由）。一方、閾値と recall の cutoff の記述は無く（threshold・cutoff の語は取得文に無い）、対象もスクリーニングに限らない。案：Clark は prompts の根拠として残し、thresholds は Vembye で支えられるか確かめ、支えられなければ削る。
- > Domain 2A: GenAI conduct mostly due to the fact study authors already knew the results of the tasks they were asking GenAI to do, or they modified prompts during an evaluation phase to maximise GenAI performance  
  [原文でハイライト](https://doi.org/10.1017/rsm.2025.16#:~:text=Domain%202A%3A%20GenAI%20conduct%20mostly%20due%20to,an%20evaluation%20phase%20to%20maximise%20GenAI%20performance)

### i-half@VEMB Second screener

- 出典: C:/tmp/tiab-verify/tmp/vembye.pdf
- 注意: 手元のファイルです。パスをコピーして開き、該当ページを見てください
- AI の読み（一部一致）: 和集合の規則は Vembye の既定の手順ではない。既定は不一致の解消（Table 5 の step 9）で、和集合は LLM の特異度が高い場合（例 >99%）に限る任意の選択肢であり、既定では不一致の分だけ人の判定が増えるので「half」は和集合のときだけ成り立つ（half は文献に書かれていない算術）。また Vembye が実験したのは GPT 単独と人の合意の比較で、人＋LLM の手順そのものは評価していない。案：One proposal keeps a human on every record and lets an LLM replace the second screener; disagreements are resolved, or, if the LLM's specificity is very high, records that either selects proceed to full text. The latter gives half the human title-and-abstract decisions by design.（本研究の union rule は著者らの条件なしの適用だと分かる書き方にする）
- > When all study records have been screened by both the human and auto-mated screener, reviewers should investigate and solve disagreements.  
  p.39（出典のファイル）
- > If the specificity performance of the GPT screener is high (e.g. > 99%), the reviewers can consider just letting all study records that have been included by either human or GPT enter the full-text screening stage  
  p.39（出典のファイル）

### r-spec@VEMB Human specificity

- 出典: C:/tmp/tiab-verify/tmp/vembye.pdf
- 注意: 手元のファイルです。パスをコピーして開き、該当ページを見てください
- AI の読み（一致）: 本文の観測値は Campbell の assistant .980、author .988、NIPH の研究者 .977 で、0.977〜0.988 と桁まで一致し、0.98 は「近い」でよい。これは抄録段階の値で、基準は各判定者の判定と2人以上の最終判定の比較（本人の判定が基準に入るので高めに出うる）。最終組み入れに対する値ではない。
- > The overall average specificity for assistant screeners was .980, 95% CI[.966, .990], and for review authors .988, 95% CI[.980, .995].  
  p.19（出典のファイル）
- > The overall average specificity value of the NIPH researchers was .977, 95% CI[.955, .992], with only minor non-substantial true variation  
  p.20（出典のファイル）

### d-nowak@NOWA Nowak

- 出典: https://www.valueinhealthjournal.com/article/S1098-3015(26)01714-6/fulltext?_returnURL=https%3A%2F%2Flinkinghub.elsevier.com%2Fretrieve%2Fpii%2FS1098301526017146%3Fshowall%3Dtrue
- AI の読み（一部一致）: 90%未満と高い相関の条件は合うが、(1) 160件のうち60件は調整用で評価は留保の100件と読める、(2) 人の誤りは実測でなくシミュレーションのストレステストなので「replay」は強い、(3) 非LLMの弱いモデルを意図的に使っている、(4) 学会抄録である。直し方の案：「A simulation of AI-assisted single screening on Cochrane reviews (160 reviews, 100 held out for evaluation), using a deliberately weaker non-LLM classifier, found recall below 90% in a stress test with highly correlated human and model errors」。
- > We simulated screening on 160 Cochrane reviews, tuning strategy parameters on 60 and evaluating on a held-out test set of 100 reviews.  
  [原文でハイライト](https://doi.org/10.1016/j.jval.2026.03.1576#:~:text=We%20simulated%20screening%20on%20160%20Cochrane%20reviews%2C,a%20held%2Dout%20test%20set%20of%20100%20reviews.)
- > In contrast, under automation bias, recall dropped sharply (<90%) while both conflict and abstention stayed low, indicating a high-risk regime where agreement can mask systematic misses.  
  [原文でハイライト](https://doi.org/10.1016/j.jval.2026.03.1576#:~:text=In%20contrast%2C%20under%20automation%20bias%2C%20recall%20dropped,regime%20where%20agreement%20can%20mask%20systematic%20misses.)

### d-fage1@FAGE Fagerberg design

- 出典: https://www.medrxiv.org/content/10.64898/2026.06.02.26354724v1.full
- AI の読み（一部一致）: 98.0%の分母は419ではなく、組み入れが1件以上ある361レビュー（419は benchmark 全体）。また「no human then read」は言い過ぎで、除外された群から600件を人が監査しており、98.0%は人を外した設計の成績ではなく後ろ向きの選択用 benchmark の値（著者も選択に条件づくと明記）。案：『let two LLMs exclude records from first-pass human screening, auditing a sample of them, and reported a mean review-level sensitivity of 98.0% across the 361 of 419 Cochrane reviews with at least one inclusion』。
- > Gemini-3-flash plus GPT-5.1, achieved a mean review-level sensitivity of 98.0% (95% review-clustered bootstrap interval, 97.3-98.7) across 361 reviews containing at least one included study  
  [原文でハイライト](https://www.medrxiv.org/content/10.64898/2026.06.02.26354724v1.full#:~:text=Gemini%2D3%2Dflash%20plus%20GPT%2D5.1%2C%20achieved%20a%20mean%20review%2Dlevel,reviews%20containing%20at%20least%20one%20included%20study)
- > The primary prospective endpoint was the false negative proportion in the AI-excluded stratum: records receiving E from all four runs and therefore not sent to first-pass human screening.  
  [原文でハイライト](https://www.medrxiv.org/content/10.64898/2026.06.02.26354724v1.full#:~:text=The%20primary%20prospective%20endpoint%20was%20the%20false,therefore%20not%20sent%20to%20first%2Dpass%20human%20screening.)

### d-fage2@FAGE Fagerberg misses

- 出典: https://www.medrxiv.org/content/10.64898/2026.06.02.26354724v1.full
- AI の読み（一致）: 56という数は取得文に無いが、本文 Results の「305 of 361」からの引き算 361-305=56 で一致する（記録の「補足表から」ではなく本文の数値で足りる）。見落としは記録単位で、Cochrane のラベルには同一研究の関連報告も含まれると著者が注記しているので、「inclusion」は研究でなくレコード。
- > No included records were missed in 305 of 361 reviews (Extended Data Fig. 6).  
  [原文でハイライト](https://www.medrxiv.org/content/10.64898/2026.06.02.26354724v1.full#:~:text=No%20included%20records%20were%20missed%20in%20305%20of%20361%20reviews%20%28Extended%20Data%20Fig.%206%29.)
- > For 419-SR this corresponds to 361 sensitivity-eligible reviews of 419 and 419 specificity-eligible reviews; for the combined external validation, 112 sensitivity-eligible reviews of 133.  
  [原文でハイライト](https://www.medrxiv.org/content/10.64898/2026.06.02.26354724v1.full#:~:text=For%20419%2DSR%20this%20corresponds%20to%20361%20sensitivity%2Deligible,external%20validation%2C%20112%20sensitivity%2Deligible%20reviews%20of%20133.)

### d-wang@WANG Ranking tools

- 出典: https://www.nature.com/articles/s41746-025-01840-7
- AI の読み（一部一致）: TrialMind のスクリーニングが順位づけであることは支える（基準ごとの LLM 判定を合算して順位にする）。しかし順位づけの成績は話題別・領域別の平均で、レビューごとのばらつきの記述は無く（レビュー単位の散布図は検索の課題のみ）、高い平均が各レビューの目標を保証しないとも述べていない。この「same limit」は原稿の推論。案：文を『Ranking tools are reported the same way, as averages by topic [Wang 2025]』と事実に寄せるか、レビュー単位の結果を示す別の文献に替える。
- > The model being tested ranks these citations based on the likelihood that each citation should be included in the systematic review.  
  [原文でハイライト](https://www.nature.com/articles/s41746-025-01840-7#:~:text=The%20model%20being%20tested%20ranks%20these%20citations,should%20be%20included%20in%20the%20systematic%20review.)
- > For instance, for the Hormone Therapy topic, TrialMind obtained Recall@20 = 0.431 and Recall@50 = 0.674.  
  [原文でハイライト](https://www.nature.com/articles/s41746-025-01840-7#:~:text=For%20instance%2C%20for%20the%20Hormone%20Therapy%20topic%2C,Recall%4020%20%3D%200.431%20and%20Recall%4050%20%3D%200.674.)

### d-guid@HAN4 Guidance

- 出典: https://www.cochrane.org/authors/handbooks-and-manuals/handbook/current/chapter-04
- AI の読み（一部一致）: 第4章が述べるのは、選定の開始時に6〜8件の報告で行うパイロットでの精緻化で、全件を読み進めながら基準を直すことは述べておらず、「読みながらの精緻化を想定する」は言い過ぎ。案: 'Guidance expects criteria to be piloted and clarified before screening and accepts justified changes later' のように段階を分ける。版の確認: 取得ページの引用表記は 'version 6.5.1 Cochrane, 2025'（第4章 last updated March 2025）、編者は 'Higgins JP, Thomas J, Chandler J, Cumpston M, Li T, Page MJ, et al'（6人の後は et al でページに全員の名前なし）。原稿の version 6.5, 2024 とは第4章だけ合わないので、判断事項: 文献を章ごとに分けて第4章を 6.5.1（2025）にするか、取得日を添えて版を統一するか。
- > For most reviews it will be worthwhile to pilot test the eligibility criteria on a sample of reports  
  [原文でハイライト](https://www.cochrane.org/authors/handbooks-and-manuals/handbook/current/chapter-04#:~:text=For%20most%20reviews%20it%20will%20be%20worthwhile%20to%20pilot%20test%20the%20eligibility%20criteria%20on%20a%20sample%20of%20reports)
- > The pilot test can be used to refine and clarify the eligibility criteria, train the people who will be applying them  
  [原文でハイライト](https://www.cochrane.org/authors/handbooks-and-manuals/handbook/current/chapter-04#:~:text=The%20pilot%20test%20can%20be%20used%20to,the%20people%20who%20will%20be%20applying%20them)

### d-guid@HAN3 Guidance

- 出典: https://www.cochrane.org/authors/handbooks-and-manuals/handbook/current/chapter-03
- AI の読み（一部一致）: 第3章（MECIR C13）の基調は事前規定の遵守で、変更は想定外の事態への例外として正当化と記録を求めている。「想定する（expects）」は言い過ぎで、'accepts justified changes' が原文に近く、結果を見た変更は禁じている（Changes to the protocol must not be made on the basis of the findings）。案は HAN4 の note と同じ。版の確認: 取得ページの引用表記は 'version 6.5. Cochrane, 2024'（第3章 last updated August 2023）、編者は HAN4 と同じ 'Higgins JP, Thomas J, Chandler J, Cumpston M, Li T, Page MJ, et al' で、原稿の version 6.5, 2024 と一致。
- > Following pre-specified eligibility criteria is a fundamental attribute of a systematic review. However, unanticipated issues may arise.  
  [原文でハイライト](https://www.cochrane.org/authors/handbooks-and-manuals/handbook/current/chapter-03#:~:text=Following%20pre%2Dspecified%20eligibility%20criteria%20is%20a%20fundamental,systematic%20review.%20However%2C%20unanticipated%20issues%20may%20arise.)
- > Justify any changes to eligibility criteria or outcomes studied.  
  [原文でハイライト](https://www.cochrane.org/authors/handbooks-and-manuals/handbook/current/chapter-03#:~:text=Justify%20any%20changes%20to%20eligibility%20criteria%20or%20outcomes%20studied.)

### d-guid@MACD Guidance

- 出典: https://onlinelibrary.wiley.com/doi/full/10.1002/cl2.1433
- AI の読み（一部一致）: 3つの出典で最も主張に近いが、スクリーニング中に更新できるのは基準そのものでなく「基準の適用に関する追加の指針」で、実質的な変更は避けるよう書いている。案: 'guidance on applying the criteria is updated during screening, while substantive changes are to be avoided and reported' の趣旨に弱める。なお本文の 'Guidance expects such refinement' は、Review teams refine their eligibility criteria という段落冒頭の無引用の一文も受けている。
- > Review teams typically develop additional guidance on applying the criteria, which can be updated for clarity and consistency through the screening process.  
  [原文でハイライト](https://onlinelibrary.wiley.com/doi/full/10.1002/cl2.1433#:~:text=Review%20teams%20typically%20develop%20additional%20guidance%20on,clarity%20and%20consistency%20through%20the%20screening%20process.)
- > Substantive changes that deviate from the protocol should be avoided throughout the review itself.  
  [原文でハイライト](https://onlinelibrary.wiley.com/doi/full/10.1002/cl2.1433#:~:text=Substantive%20changes%20that%20deviate%20from%20the%20protocol%20should%20be%20avoided%20throughout%20the%20review%20itself.)

### d-change@SILA Changes after registration

- 出典: https://doi.org/10.1001/jama.287.21.2831（照合は Web Archive: https://web.archive.org/web/20261013053445/https://doi.org/10.1001/jama.287.21.2831）
- 注意: 本体を自動取得できず、Web Archive（2026-10-13）の本文で照合
- AI の読み（一部一致）: 適格基準に当たる節の大きな変更は多い（47件中、研究の型15件、参加者16件、介入23件、アウトカム22件）が、比較の相手は登録でなくCochrane Libraryに公表されたプロトコルで、対象は2000年の新規Cochraneレビューのみ。冒頭の43件は全9節のどれかの変更で、適格基準に限らない。直し方の案：「after registration」を「from their registered or published protocols」とする。
- > Of the 66 new Cochrane reviews, we identified a previously published protocol for 47 reviews. Of these, 43 reviews had at least 1 section that had undergone a major change compared with the most recently published protocol.  
  [Web Archive 版でハイライト](https://web.archive.org/web/20261013053445/https://doi.org/10.1001/jama.287.21.2831#:~:text=Of%20the%2066%20new%20Cochrane%20reviews%2C%20we,compared%20with%20the%20most%20recently%20published%20protocol.)
- > Sixteen reviews made major changes to the types of participants included in the review.  
  [Web Archive 版でハイライト](https://web.archive.org/web/20261013053445/https://doi.org/10.1001/jama.287.21.2831#:~:text=Sixteen%20reviews%20made%20major%20changes%20to%20the%20types%20of%20participants%20included%20in%20the%20review.)

### d-change@SAND Changes after registration

- 出典: https://journals.sagepub.com/doi/full/10.1177/25152459241300113
- AI の読み（一致）: 事前登録された100件のメタアナリシスの53%で適格基準に逸脱があり、主に変更（modification）である。対象は2021年の心理学のメタアナリシスで、医学に限らない点だけ留意。
- > search strategies (57%; 95% CI = [47%, 66%]), sources to retrieve the primary studies (56%; 95% CI = [46%, 65%]), and eligibility criteria (53%; 95% CI = [43%, 62%]).  
  [原文でハイライト](https://journals.sagepub.com/doi/full/10.1177/25152459241300113#:~:text=search%20strategies%20%2857%25%3B%2095%25%20CI%20%3D%20%5B47%25%2C,criteria%20%2853%25%3B%2095%25%20CI%20%3D%20%5B43%25%2C%2062%25%5D%29.)
- > In the case of additional analyses, eligibility criteria, sources, information to be extracted, and summary measures, these deviations were mainly because information was present in both protocol and final article but with modifications  
  [原文でハイライト](https://journals.sagepub.com/doi/full/10.1177/25152459241300113#:~:text=In%20the%20case%20of%20additional%20analyses%2C%20eligibility,protocol%20and%20final%20article%20but%20with%20modifications)

### d-change@HU21 Changes after registration

- 出典: https://onlinelibrary.wiley.com/doi/abs/10.1002/jrsm.1476
- AI の読み（一致）: PROSPERO登録の非Cochrane系統的レビュー100件の90%で適格基準が登録と異なる（抄録のみで確認、本文は未取得）。研究では「outcome(s)」も適格基準の要素に数えており、差が最大なのはこの要素（61%）。
- > A total of 90% of included SRs exhibited differences in study eligibility criteria, and 59/90 altered in no less than two key components.  
  [原文でハイライト](https://onlinelibrary.wiley.com/doi/full/10.1002/jrsm.1476#:~:text=A%20total%20of%2090%25%20of%20included%20SRs,in%20no%20less%20than%20two%20key%20components.)

### d-pattern@HOMI LLM screening studies

- 出典: https://mentalhealth.bmj.com/content/28/1/e301762
- AI の読み（根拠なし）: 取得本文に、レビュー中に適格基準が精緻化された、または固定プロンプトがそれに追随しなかったという記述は無い。精緻化されたのは適格基準でなくプロンプトで、固定後のプロンプトは2回の更新でも最終組み入れの感度 100% を保った（抄録段階の感度は 58〜100%）ので、むしろ「固定プロンプトは追随しない」の例にならない。補足資料 appendix D は未取得で、そこに記述がある可能性は残る。案: 'the same pattern' をやめ、'prompts had to be refined iteratively against human decisions [Homiar 2025]' と事実に合わせる。
- > The Population, Intervention, Comparator, Outcome (PICO) framework from the LSR was used to create prompts  
  [原文でハイライト](https://mentalhealth.bmj.com/content/28/1/e301762#:~:text=The%20Population%2C%20Intervention%2C%20Comparator%2C%20Outcome%20%28PICO%29%20framework,the%20LSR%20was%20used%20to%20create%20prompts)
- > Prompts guiding the LLM’s eligibility assessments were refined using the development set and evaluated on the test set  
  [原文でハイライト](https://mentalhealth.bmj.com/content/28/1/e301762#:~:text=Prompts%20guiding%20the%20LLM%E2%80%99s%20eligibility%20assessments%20were,set%20and%20evaluated%20on%20the%20test%20set)

### d-pattern@LEE2 LLM screening studies

- 出典: C:/tmp/tiab-verify/tmp/lee.pdf
- 注意: 手元のファイルです。パスをコピーして開き、該当ページを見てください
- AI の読み（一部一致）: 人の暗黙の基準がプロンプトに無かったことと、人の判断が議論で変わりうることは支えるが、読み進める中で基準が精緻化された過程や、プロンプトが遅れたことは報告していない。暗黙の基準の事例は peripheral データの偽陽性 5 件（18件中、不一致74件の 6.8%）で、人が除外し LLM が残した方向であり、本稿の見落としとは逆向き。案: 'reviewers applied eligibility considerations not specified in the prompt [Lee 2026]' と書き、'the same pattern' は外す。
- > A third pattern reflected implicit reviewer logic, in which human 274 reviewers applied additional eligibility considerations that were not fully specified in the prompt.  
  p.12（出典のファイル）
- > reviewer judgments can evolve through discussion 306 and reconciliation, and eligibility determinations may vary across teams and operational definitions.  
  p.13（出典のファイル）

### d-vemb@VEMB Vembye proposal

- 出典: C:/tmp/tiab-verify/tmp/vembye.pdf
- 注意: 手元のファイルです。パスをコピーして開き、該当ページを見てください
- 注意: 引用の冒頭がページ内に複数回出ます。最初の出現に飛びます
- AI の読み（一致）: 提案の内容は一致する（Table 5 も人が全件を単独スクリーニング＋GPT）。ただし提案には事前の性能確認（recall ≥ .75、specificity ≥ .8）と不一致の解消が付くので、同じ文の続き we tested that proposal against final inclusions は、和集合で試した点で提案そのままではない（i-half 参照）。
- > we evaluated the use of OpenAI’s GPT API models as an alternative to human second screeners of titles and abstracts  
  p.3（出典のファイル）
- > making it possible to substitute one human in the duplicate screening process  
  p.46（出典のファイル）

### m-vdata@VEMB Data of external validation 2

- 出典: C:/tmp/tiab-verify/tmp/vembye.pdf
- 注意: 手元のファイルです。パスをコピーして開き、該当ページを見てください
- AI の読み（一部一致）: 範囲別：二重の票＝一致（22レビュー、独立の二重スクリーニング）。公開＝一致（ただし文献の記述は code and data まで。票の公開はリポジトリの監査 docs/vembye_data_audit.md による）。分野＝文章の記述は無いが Table 1 の題名と Campbell 中心の構成に矛盾なし（健康領域も含み mostly は妥当）。10件＝本研究の選択で文献からは確かめられない。直す点は本文 Methods の the 10 reviews in which real dual-screening votes were available で、文献は22レビュー、監査では票があるのは25レビューなので、10件にしか票が無いように読める。案：the 10 of these reviews for which we could add final inclusions and eligibility criteria。The authors ... did not run GPT on these 10 reviews は、実験の3レビュー（FFT、FRIENDS、TF）が10件に入らず本文と整合。
- > As the empirical basis of our benchmark scheme, we analyzed human screening perfor-mances in 22 high-standard systematic reviews that used independent duplicate human screening.  
  p.13（出典のファイル）
- > Code and data for replicating the investigation behind the benchmark scheme are available at https://github.com/Mik-kelVembye/screen_benchmarks.  
  p.9（出典のファイル）

### m-tripod@GALL TRIPOD-LLM

- 出典: https://www.nature.com/articles/s41591-024-03425-5
- AI の読み（一致）: 評価と分類の区分に絞って報告する形は、モジュール式の TRIPOD-LLM に合う（Nat Med 31:60-69、2025 も一致）。注意が2点: 'evaluation' は原文では intrinsic と dedicated healthcare settings の2区分で、189レビューで開発した部分は prompt-engineering の区分にも当たりうる。また原稿の文献一覧では 'TRIPOD-LLM checklist' が (to be prepared) のままで、本文の 'checklist in the Supplementary Information' はまだ実体が無い。
- > The TRIPOD-LLM checklist workflow starts with 59 reporting items, and the number of required items is reduced based on the selection of research tasks (for example, classification and summarization) and research design (for example, LLM evaluation).  
  [原文でハイライト](https://www.nature.com/articles/s41591-024-03425-5#:~:text=The%20TRIPOD%2DLLM%20checklist%20workflow%20starts%20with%2059,and%20research%20design%20%28for%20example%2C%20LLM%20evaluation%29.)
- > The research design categories are de novo LLM development, LLM methods such as fine-tuning, prompt-engineering techniques and architecture modifications, intrinsic LLM evaluation and LLM evaluation in dedicated healthcare settings and tasks.  
  [原文でハイライト](https://www.nature.com/articles/s41591-024-03425-5#:~:text=The%20research%20design%20categories%20are%20de%20novo,evaluation%20in%20dedicated%20healthcare%20settings%20and%20tasks.)

### m-raise@THOM RAISE 2

- 出典: https://idvyorynw6xy.compat.objectstorage.eu-frankfurt-1.oraclecloud.com/cos-prod-osf-1-files-fra/cda6e07e20e0c2fe6ee285d4d66980414d221976bd2e3c78b6b94422eb76e655?response-content-disposition=attachment%3B+filename%3D%22RAISE+2+-+building+and+evaluating+v.4.pdf%22%3B+filename%2A%3DUTF-8%27%27RAISE%25202%2520-%2520building%2520and%2520evaluating%2520v.4.pdf&X-Amz-Algorithm=AWS4-HMAC-SHA256&X-Amz-Credential=8a1e5869d3122814cba7bd4265a84ad444199855%2F20261102%2Feu-frankfurt-1%2Fs3%2Faws4_request&X-Amz-Date=20261102T051403Z&X-Amz-Expires=60&X-Amz-SignedHeaders=host&X-Amz-Signature=fab24687a84a678bc29034759fdccc4884552d86647fbd8ee2a96c62664f35e8
- 注意: PDF はハイライトされません。リンクで該当ページを開き、引用を探してください
- 注意: 引用の冒頭がページ内に複数回出ます。最初の出現に飛びます
- AI の読み（一致）: 版と日付は全ページの見出しの 'Version 4. 25 August 2026' と一致。報告項目はあり、第4節 'Reporting the building and evaluation of an AI tool' に Introduction から Other information まで見出しつきで並ぶ（番号つきのチェックリストではなく、著者が用途に合わせて調整する枠組み）。文献の題の正しい書き方: 'Responsible use of AI in Evidence Synthesis (RAISE 2026) 2: Living guidance for building and evaluating AI evidence synthesis tools. Draft for consultation and revision, version 4, 25 August 2026.' 原文の表記は 'draft for consultation and revision' で、原稿の 'draft for consultation' は短縮。1ページに著者名は無く（'as per recommendations paper'）、Author contributions の先頭が James Thomas。最初の5語は各ページの見出しなので一意でないが、版を含む題の行として採用した。
- > DRAFT FOR CONSULTATION AND REVISION Version 4. 25 August 2026 1 Responsible use of AI in Evidence Synthesis (RAISE 2026) 2: Living guidance for building and evaluating AI evidence synthesis tools  
  [PDF の p.1 を開く](https://osf.io/download/y26pj/#page=1)
- > Below, we adapt the framework proposed by Kolbinger and colleagues for use in the evidence synthesis context, aligned with recommendations throughout RAISE  
  [PDF の p.24 を開く](https://osf.io/download/y26pj/#page=24)

### m-flem@FLEM Position statement

- 出典: https://link.springer.com/article/10.1186/s13750-025-00374-5
- 注意: 引用の冒頭がページ内に複数回出ます。最初の出現に飛びます
- AI の読み（一致）: 題、Environ Evid 14, 20 (2025)、DOI は原稿の文献と一致。ただしこの声明の宛先は AI を使うエビデンス統合の著者と AI ツールの開発者で、評価研究の報告指針ではない。原稿の 'with reference to' の範囲なら問題ない。4誌に同時掲載で、どの誌を引用してもよいと原文にある。
- > Position statement on artificial intelligence (AI) use in evidence synthesis across Cochrane, the Campbell Collaboration, JBI and the Collaboration for Environmental Evidence 2025  
  [原文でハイライト](https://environmentalevidencejournal.biomedcentral.com/articles/10.1186/s13750-025-00374-5#:~:text=Position%20statement%20on%20artificial%20intelligence%20%28AI%29%20use,and%20the%20Collaboration%20for%20Environmental%20Evidence%202025)
- > Any use of AI or automation that makes or suggests judgements should be fully and transparently reported in the evidence synthesis report.  
  [原文でハイライト](https://environmentalevidencejournal.biomedcentral.com/articles/10.1186/s13750-025-00374-5#:~:text=Any%20use%20of%20AI%20or%20automation%20that,transparently%20reported%20in%20the%20evidence%20synthesis%20report.)

### m-asr@VDSC ASReview

- 出典: https://www.nature.com/articles/s42256-020-00287-7
- AI の読み（一致）: 本文は 'Active learning (ASReview ...) was not used' で、ツールの同定のための引用として適切。Nat Mach Intell 3:125-133 (2021)、DOI も一致。
- > In this paper we present an open source machine learning-aided pipeline with active learning for systematic reviews called ASReview.  
  [原文でハイライト](https://www.nature.com/articles/s42256-020-00287-7#:~:text=In%20this%20paper%20we%20present%20an%20open,active%20learning%20for%20systematic%20reviews%20called%20ASReview.)

### m-gart@GART Human assumptions

- 出典: https://www.jclinepi.com/article/S0895-4356(19)30982-5/fulltext
- 注意: 引用の冒頭がページ内に複数回出ます。最初の出現に飛びます
- AI の読み（一部一致）: 感度0.87は86.6%の丸めで合うが、特異度は79.2%（CI 77.4〜80.9）で丸めれば0.79、0.80は原文に無い。また「single-screening arm」は無い：無作為化は題材（薬理か公衆衛生か）への割り付けで、1人の値は全判定のモデル推定、2人の値は同じ判定の組み合わせから算出している。参照基準は公表レビューの最終判定で、抄録は適格を多めに含むよう層別抽出されている。直し方の案：本文は「These values approximate the overall single-reviewer estimates (sensitivity 86.6%, specificity 79.2%) from a crowd-based randomised trial」とする。解析の仮定を0.79に変えるかは研究結果に効くので親のカードで判断を求める（図2の説明にも0.80がある）。
- > Corresponding specificities were 79.2% (95% CI, 77.4%–80.9%) for single-reviewer screening and 68.7% (95% CI, 66.4%–71.0%) for dual-reviewer screening.  
  [原文でハイライト](https://doi.org/10.1016/j.jclinepi.2020.01.005#:~:text=Corresponding%20specificities%20were%2079.2%25%20%2895%25%20CI%2C%2077.4%25%E2%80%9380.9%25%29,68.7%25%20%2895%25%20CI%2C%2066.4%25%E2%80%9371.0%25%29%20for%20dual%2Dreviewer%20screening.)
- > Our study design was an online, parallel-group RCT with the intention to create two similar groups of screeners, one for a pharmacological and the other for a public health topic.  
  [原文でハイライト](https://doi.org/10.1016/j.jclinepi.2020.01.005#:~:text=Our%20study%20design%20was%20an%20online%2C%20parallel%2Dgroup,the%20other%20for%20a%20public%20health%20topic.)

### m-repo@VEMB Repository

- 出典: C:/tmp/tiab-verify/tmp/vembye.pdf
- 注意: 手元のファイルです。パスをコピーして開き、該当ページを見てください
- AI の読み（一致）: 著者のリポジトリでの公開は確認できる。ただし本研究で足した最終組み入れと適格基準はそこに無いので、screening data という範囲に留まることを意識し、Data availability には URL の明記を勧める。
- > Code and data for replicating the investigation behind the benchmark scheme are available at https://github.com/Mik-kelVembye/screen_benchmarks.  
  p.9（出典のファイル）
- > Supplementary materials for this article are available at OSF https://osf.io/apdfw/ and GitHub https://github.com/MikkelVembye/screen_benchmarks.  
  p.1（出典のファイル）

