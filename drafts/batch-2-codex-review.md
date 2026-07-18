# バッチ2 codexレビュー結果（TBD-09/02/10/11/31）

実行日：2026-07-18／モデル：gpt-5.6-sol（xhigh）／sandbox: read-only

---

結論：最も妥当なのは「修正版のTBD-09案A、TBD-02案A、条件付きTBD-10/11案A、TBD-31案A」です。ただし現案のままでは、反復、候補選択、欠損レコードの有病率推定上の扱いが未規定です。

## 1. 各案の評価

| TBD | 評価 | 推奨 |
|---|---|---|
| TBD-09 A | 条件付きで妥当。異事業者2モデルは有用だが、低いFN相関は仮説にすぎない。また「中位1モデル」としながら2候補なのでプールは未固定。 | 修正版A。2軽量モデルのsnapshotを固定し、中位モデルは事前に1つ固定するか、両方を正式な候補として列挙する。 |
| TBD-09 B | 費用面では妥当だが、研究目的を単一モデル評価に狭め、union・異モデル相関・裁定比較を失う。 | 予算不足時の縮小案に限定。 |
| TBD-09 C | 単体性能向上は期待できるが、全件反復の費用対効果は未証明。 | 全件主軸ではなく、層別サンプルでのbenchmarkまたは不一致裁定用。 |
| TBD-02 A | 最も妥当。日付基準に必要で、識別子による汚染も抑えられる。 | 主解析はA、Bを入力ablation感度分析にする。年の定義（電子出版年か冊子年か）も固定する。 |
| TBD-02 B | 汚染には強いが、日付適格基準を正しく適用できない。 | 感度分析用。 |
| TBD-02 C | DOI・著者・雑誌は記憶照合、威信・出版形式のshortcutを誘発する。 | 非推奨。必要性を示す個別基準がある場合だけ探索的に評価。 |
| TBD-10/11 A | 条件付きで妥当。ただし「確率」を追加すること自体がプロンプトを変え、3区分判定にも影響しうる。 | 「未較正の自己申告score」と呼び、用途をさらに閉じる。 |
| TBD-10/11 B | 最も堅牢で解析自由度が小さい。 | TBD-13までに校正解析を固定できないなら、AではなくBを推奨。 |
| TBD-10/11 C | 区分とscoreが冗長で、恣意的な閾値探索を増やす。 | 非推奨。 |
| TBD-31 A | 原則妥当。安全性を保ち、実運用上の作業量を反映する。 | 修正して採用。欠損を全下流処理で独立した「強制人手層」とする。 |
| TBD-31 B | MNARが疑われる欠損を除外するため、感度・一般化可能性とも歪む。 | 採用不可。 |

TBD-31では、`abstract_missing`はLLMに自己申告させず、入力パイプラインで生成すべきです。また「タイトル欠損・抄録あり」「両方欠損」も別々に規定してください。

## 2. 候補プールとwinner’s curse

「開発データで選択し、外部検証を完全にロックする」という二段構え自体は妥当です。しかし、現状は事前規定として不十分です。[候補モデル](</C:/Users/youki/codes/tiab-screening-simulation/drafts/batch-2-proposals.md:24>)に加え、以下を検証データ閲覧前に固定する必要があります。

- 全候補構成：単回、多数決、union、Unclearの写像、不一致の定義、裁定規則
- reasoning effortの候補と「不十分なら引き上げる」の定量的条件
- review-family単位のCV分割、評価量、同点時の優先順位
- 安全性制約と作業量の双方をout-of-fold予測だけで計算する規則
- 候補追加・削除を禁止する時点

通常のCVで候補を比較し、その同じCV値を性能推定として報告するだけではwinner’s curseは残ります。[PROTOCOL 10.3](</C:/Users/youki/codes/tiab-screening-simulation/PROTOCOL.md:309>)の「CVを行う」より、review-family単位のnested CV、またはbootstrap optimism correctionが必要です。開発レビュー約33件ではnested CVも不安定なので、候補数を抑え、選択頻度・順位不確実性を報告すべきです。外部検証で一度だけ判定する限り、最終的なconfirmatory結論はwinner’s curseから保護されます。

## 3. 3反復と外部検証

3回は多数決を構成する最小回数ですが、統計的安定性評価としては不足です。

- 数十万レコードをpoolすれば平均不一致率は精密でも、レコード別・レビュー別の不安定性やICCは3回では粗い。
- 同一の固定seedを3回使う規定は矛盾する。反復用には事前固定した異なるseed列を使い、seed非対応モデルではcall indexを保存する。
- API再試行は反復ではない。失敗後のretryを有効な第2判定として数えない。
- LLM反復 \(k\) とASReview・監査のsimulation run \(j\) を別添字で定義する必要がある。

外部検証の穴は、最終構成に従うだけで「LLM乱数を何回再生成するか」が未定な点です。[主要estimand](</C:/Users/youki/codes/tiab-screening-simulation/PROTOCOL.md:341>)がLLM生成変動にも周辺化するなら、外部でも独立したend-to-end構成を反復すべきです。単回方針なら少なくとも3個の独立call、3票多数決なら複数の非重複tripletが必要です。反対にLLM出力を1回固定するなら、estimandを「当該固定出力に条件付けた性能」と明記し、LLM再生成は感度分析に分離してください。反復を独立レビュー数として数えてはいけません。

## 4. 適格scoreの用途限定

現状の記載は不十分です。[TBD-13](</C:/Users/youki/codes/tiab-screening-simulation/PROTOCOL.md:247>)では校正モデルがまだ主候補群に残り、「検討材料」「併用検討」も範囲が開いています。

少なくとも次を明記すべきです。

- scoreはTBD-12のモデル選択、主要有病率推定、カテゴリー割当、停止、主要成功判定に使用しない。
- 校正モデルを感度分析に使う場合は、モデル形式・学習単位・閾値を外部検証前に固定し、review単位でcross-fitする。
- scoreを用いた解析で成功基準を満たしてもconfirmatory成功とはしない。
- その他の使用はpost hoc exploratoryと表示する。
- scoreとInclude/Excludeが矛盾した場合、主解析では区分を優先する。

用途をここまで固定できないなら、TBD-10/11は案Bの方が安全です。

## 5. 抄録欠損とWSS

WSS低下は「歪み」というより、安全側運用の実際のコストです。欠損率を \(m\) とすると、強制人手確認により最大で概ね \(m\) 相当のwork-savingが失われ、欠損率の高いレビューほど戦略差も圧縮されます。

報告は以下が必要です。

- 全レコードを含むoperational WSSを主解析とする。
- 人手作業量を「欠損による強制確認／有病率監査／通常スクリーニング／停止後追加確認」に分解する。
- 欠損率別の事前規定サブグループと、非欠損レコード限定WSSを副次的に報告する。
- タイトルのみ判定を採用するcounterfactual感度分析を併記する。
- 強制人手レコードをLLM-negative層に残さない。別層とし、人手確認後にラベルが判明する時点もシミュレーションで守る。

「全文取得不能」は人手でも判定不能なので、単純な人手側デフォルトでは不十分です。データファイル欠損なのか、実運用上の取得不能なのかを分け、後者は検索・著者照会等を含む未解決状態として扱う必要があります。

## 6. 費用仮定

$1,000–1,600は楽観的です。提示仮定をそのまま使っても、GPT-5 miniは約$70–173/パス、Haiku 4.5は約$250–600/パスで、2モデル×3回は約$960–2,318です。さらに現行のOpenAI公式モデルページはGPT-5 miniの「Batch API price」を$0.25/$2と表示しており、案の$0.125/$1は再確認が必要です。[OpenAI GPT-5 mini](https://developers.openai.com/api/docs/models/gpt-5-mini) AnthropicのHaiku 4.5 Batch $0.50/$2.50は公式表と一致します。[Anthropic Batch pricing](https://platform.claude.com/docs/en/about-claude/pricing)

主な過小評価要因は以下です。

- 全文段階の数千～数万token/文献が見積もりにない。
- JSON Schema、適格基準、system prompt、hidden reasoning tokenを十分に含めていない。
- 「不一致10%未満」は根拠がなく、Unclearを含めると高くなりうる。
- retry、pilot、再実行、地域処理料金を含めていない。
- キャッシュは保証されない。OpenAIは原則1,024 token以上の完全一致prefixが必要で、Anthropic Batchのcache hitは非同期並列処理のためbest effortです。[OpenAI prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching)、[Anthropic Batch caching](https://platform.claude.com/docs/en/build-with-claude/batch-processing)

実データの1～2%でtoken・cache hit・不一致・エラー率のp50/p90を測定し、全文を別建てにした上で30～50%の予備費を置くべきです。

## 7. その他の重要論点

- プロンプトキャッシュは出力そのものを再利用しないため直ちに反復を無効化しないが、固定seed・同一入力・同一batchを独立試行とはみなせない。cache hit、batch ID、時刻、call IDを保存する。
- Batch結果は入力順と一致しない。永続的な`custom_id`、欠落・重複監査、retry lineageが必須。[Anthropic Batch仕様](https://platform.claude.com/docs/en/build-with-claude/batch-processing)
- Batchは「学習不使用」と「無保持」が別問題。Anthropic Batchは入出力を最大29日保存するため、D-10の同意条件と照合し、取得後削除を記録する。OpenAIもendpoint別保持条件を固定時に保存する。[OpenAI data controls](https://platform.openai.com/docs/models/default-usage-policies-by-endpoint)
- prompt cacheの有無、Batch/synchronous、地域endpointをretry時にも混在させない。
- モデル廃止時の代替規則が必要。無断置換せず、外部ラベル閲覧前なら改訂・開発再実行、部分的外部検証後なら元のconfirmatory解析は未完了として、代替モデルを新規検証扱いにする。
- 中位モデルによる不一致裁定は、軽量2モデルが一致して見逃した文献を救えない。したがって「裁定あり」でも共有FN相関のストレステストは必須。
- API refusal、文脈長超過、OCR失敗、非英語token化は非ランダムな欠損として、通常の通信エラーと分けて報告する。
- 同一文献が異なるレビューをまたいで開発・外部に現れる可能性をDOI等で監査し、重複除外または感度分析を行う。

ファイルへの変更は行っていません。

