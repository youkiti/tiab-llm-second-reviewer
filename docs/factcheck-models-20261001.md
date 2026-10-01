# PROTOCOL.md 8.1（v1.11） 引用確認の記録

- 対象ドキュメント: PROTOCOL.md 8.1（v1.11）
- 確認ページ: https://claude.ai/artifact/ENBhWYsoYQCfdWtwCQNXck
- 確認ページのデータベースには各行の最新の判断だけが残り、変更履歴は残らない。そのためこの Markdown を記録の正とする。
- 原文取得の方法: requests: 22件
- 「AI の読み」は引用抽出を担当したサブエージェントの判定であり、「確認者」列が最終判断である。

## 要修正と反映

| ID | セクション | ラベル | タグ | 記載 | メモ | 反映 |
| --- | --- | --- | --- | --- | --- | --- |

## 全行の判断

| ID | セクション | ラベル | タグ | 記載 | AI の読み | 確認者 | メモ |
| --- | --- | --- | --- | --- | --- | --- | --- |
| luna-id@OAI | 全件判定モデル（8.1 の表） | GPT-5.6 Luna | モデル名・ID | OpenAI のモデル「GPT-5.6 Luna」、モデル ID は gpt-5.6-luna | 一致 | OK |  |
| luna-batch@OAI | 全件判定モデル（8.1 の表） | GPT-5.6 Luna | 提供形態 | API で提供され、Batch API で利用できる | 一部一致 | OK |  |
| haiku-id@ANT_OV | 全件判定モデル（8.1 の表） | Claude Haiku 4.5 | モデル名・ID | Anthropic のモデル「Claude Haiku 4.5」、モデル ID は claude-haiku-4-5-20251001 | 一致 | OK |  |
| haiku-batch@ANT_BATCH | 全件判定モデル（8.1 の表） | Claude Haiku 4.5 | 提供形態 | Message Batches API で利用できる | 一致 | OK |  |
| qwen-name@ALI_MODELS | 全件判定モデル（8.1 の表） | Qwen3.7 Plus | モデル名 | Alibaba Cloud のモデル一覧に Qwen3.7 Plus が掲載されている | 一致 | OK |  |
| qwen-or@OR_QWEN | 全件判定モデル（8.1 の表） | Qwen3.7 Plus | OpenRouter ID | OpenRouter のモデル ID は qwen/qwen3.7-plus | 一致 | OK |  |
| kimi-id@HF_KIMI | 全件判定モデル（8.1 の表） | Kimi K3 | 重み・ID | Moonshot AI のモデル「Kimi K3」。重みは moonshotai/Kimi-K3 として公開されており（open weight）、API ID は kimi-k3 | 一致 | OK |  |
| flashlite-id@G_FL | 全件判定モデル（8.1 の表） | Gemini 3.5 Flash-Lite | モデル名・ID | Google のモデル「Gemini 3.5 Flash-Lite」、モデル ID は gemini-3.5-flash-lite | 一致 | OK |  |
| flashlite-batch@G_FL | 全件判定モデル（8.1 の表） | Gemini 3.5 Flash-Lite | 提供形態 | Batch API で利用できる | 一致 | OK |  |
| sonnet-id@ANT_S55 | 不一致裁定・感度分析限定モデル（8.1 の表） | Claude Sonnet 5.5 | モデル名・ID | Anthropic のモデル「Claude Sonnet 5.5」、モデル ID は claude-sonnet-5-5 | 一致 | OK |  |
| sonnet-id@ANT_OV | 不一致裁定・感度分析限定モデル（8.1 の表） | Claude Sonnet 5.5 | モデル名・ID | Anthropic のモデル「Claude Sonnet 5.5」、モデル ID は claude-sonnet-5-5 | 一致 | OK |  |
| flash38-id@G_38 | 不一致裁定・感度分析限定モデル（8.1 の表） | Gemini 3.8 Flash | モデル名・ID | Google のモデル「Gemini 3.8 Flash」、モデル ID は gemini-3.8-flash | 一致 | OK |  |
| qwen-fixed@ALI_PRICE | 8.1 の表の下の記述 | Qwen3.7 Plus | 固定版 ID | Alibaba Cloud の固定版 ID は qwen3.7-plus-2026-05-26 | 一致 | OK |  |
| qwen-fixed@ALI_MODELS | 8.1 の表の下の記述 | Qwen3.7 Plus | 固定版 ID | Alibaba Cloud の固定版 ID は qwen3.7-plus-2026-05-26 | 根拠なし | OK |  |
| qwen-38@ALI_MODELS | 8.1 の表の下の記述 | Qwen 系列 | 他の系列 | Alibaba Cloud のモデル一覧には Qwen3.8 Max・Qwen3.8 Flash も掲載されている | 一致 | OK |  |
| qwen-notopen@ALI_MODELS | 8.1 の表の下の記述 | Qwen3.7 Plus | open weight | 確認した公式資料では、Qwen3.7 Plus の公開重みの配布先を確認できない（open-weight モデルに分類しない） | 一致 | OK |  |
| sonnet-undated@ANT_IDS | 8.1 の表の下の記述 | Claude Sonnet 5.5 | バージョン固定 | Claude Sonnet 5.5 の claude-sonnet-5-5 のような日付のない ID も固定 ID（固定スナップショット）である | 一致 | OK |  |
| jev-id@TS_MODELS | Jev（8.1・8.2、D-27） | Jev | モデル ID | TypeSafe のモデル Jev のバージョン付きモデル ID は jev-1.13.0。jev-latest などのエイリアスは新しいリリースで指す先が変わる | 一致 | OK |  |
| jev-output@TS_API | Jev（8.1・8.2、D-27） | Jev | 出力値 | Yes/No の質問（Noul）に対して、答えが Yes である確率（0〜1）を返す。temperature・seed の指定項目は API の仕様に無い | 一致 | OK |  |
| jev-api@TS_API | Jev（8.1・8.2、D-27） | Jev | 直接 API | 提供者の直接 API のエンドポイントは https://api.typesafe.ai/v1/systemone | 一致 | OK |  |
| jev-notrain@TS_MCA | Jev（8.1・8.2、D-27） | TypeSafe | 学習不使用 | Master Customer Agreement 4.1 は、顧客の事前同意なしに入力・出力（Customer Data）をモデルの学習用データセットに含めないと定める | 一致 | OK |  |
| jev-telemetry@TS_MCA | Jev（8.1・8.2、D-27） | TypeSafe | Telemetry | 同契約 4.3 は、技術ログ等（Telemetry）をサービス改善に用いることを認めている | 一致 | OK |  |

## 引用した原文

### luna-id@OAI GPT-5.6 Luna（モデル名・ID）

- 出典: https://developers.openai.com/api/docs/models/gpt-5.6-luna
- 注意: 引用の冒頭がページ内に複数回出ます。最初の出現に飛びます
- AI の読み（一致）: ページ題名・見出しが GPT-5.6 Luna で、Snapshots 節に gpt-5.6-luna が文字単位で一致して載る。同じ文字列が3回並ぶだけで日付つきスナップショットは抽出テキストに無く、エイリアスかスナップショットかの区別は読み取れない。
- > Below is a list of all available snapshots and aliases for GPT-5.6 Luna.  
  [原文でハイライト](https://developers.openai.com/api/docs/models/gpt-5.6-luna#:~:text=Below%20is%20a%20list%20of%20all%20available%20snapshots%20and%20aliases%20for%20GPT%2D5.6%20Luna.)
- > gpt-5.6-luna  
  [原文でハイライト](https://developers.openai.com/api/docs/models/gpt-5.6-luna#:~:text=gpt%2D5.6%2Dluna)

### luna-batch@OAI GPT-5.6 Luna（提供形態）

- 出典: https://developers.openai.com/api/docs/models/gpt-5.6-luna
- AI の読み（一部一致）: Endpoints 一覧に Batch（v1/batch）があり、Rate limits 表に Batch queue limit の列と Tier 1〜5 の数値がある（Free は Not supported）。ただし Endpoints 一覧は Embeddings・Moderation など全エンドポイントを対応可否の印なしで並べており（印は抽出テキストに残っていない）、Batch 対応を明言する文は無い。
- > v1/batch  
  [原文でハイライト](https://developers.openai.com/api/docs/models/gpt-5.6-luna#:~:text=v1%2Fbatch)
- > Batch queue limit  
  [原文でハイライト](https://developers.openai.com/api/docs/models/gpt-5.6-luna#:~:text=Batch%20queue%20limit)

### haiku-id@ANT_OV Claude Haiku 4.5（モデル名・ID）

- 出典: https://platform.claude.com/docs/en/models/overview
- AI の読み（一致）: 比較表の「Claude API ID」行の4列目（Claude Haiku 4.5 の列）に claude-haiku-4-5-20251001 が文字単位で一致して載る。ID はこのセルにしか出ない（列の対応は並び順による）。同表の「Claude API alias」行は claude-haiku-4-5。
- > claude-haiku-4-5-20251001  
  [原文でハイライト](https://platform.claude.com/docs/en/models/overview#:~:text=claude%2Dhaiku%2D4%2D5%2D20251001)

### haiku-batch@ANT_BATCH Claude Haiku 4.5（提供形態）

- 出典: https://platform.claude.com/docs/en/build-with-claude/batch-processing
- AI の読み（一致）: Supported models 節が「全ての active なモデルが対応」と述べ、バッチ料金表に Claude Haiku 4.5 の行（$0.50 / $2.50 per MTok）がある。Haiku 4.5 を名指しで「対応」と書いた文は無く、モデル ID もこのページには出ない。
- > All active models support the Message Batches API.  
  [原文でハイライト](https://platform.claude.com/docs/en/build-with-claude/batch-processing#:~:text=All%20active%20models%20support%20the%20Message%20Batches%20API.)
- > Claude Haiku 4.5The fastest model with near-frontier intelligence  
  [原文でハイライト](https://platform.claude.com/docs/en/build-with-claude/batch-processing#:~:text=Claude%20Haiku%204.5The%20fastest%20model%20with%20near%2Dfrontier%20intelligence)

### qwen-name@ALI_MODELS Qwen3.7 Plus（モデル名）

- 出典: https://www.alibabacloud.com/help/en/model-studio/models
- 注意: 引用の冒頭がページ内に複数回出ます。最初の出現に飛びます
- AI の読み（一致）: 「Text generation」の欄に ID「qwen3.7-plus」が載っている。表示名「Qwen3.7 Plus」という綴りはページに無く、ページは全モデル一覧ではなく「Recommended models」（推奨モデル）の一覧である。
- > qwen3.7-plus  
  [原文でハイライト](https://www.alibabacloud.com/help/en/model-studio/models#:~:text=qwen3.7%2Dplus)
- > Alibaba Cloud Model Studio offers Qwen and third-party models for text, image, audio, and video.  
  [原文でハイライト](https://www.alibabacloud.com/help/en/model-studio/models#:~:text=Alibaba%20Cloud%20Model%20Studio%20offers%20Qwen%20and%20third%2Dparty%20models%20for%20text%2C%20image%2C%20audio%2C%20and%20video.)

### qwen-or@OR_QWEN Qwen3.7 Plus（OpenRouter ID）

- 出典: https://openrouter.ai/qwen/qwen3.7-plus
- 注意: 引用の冒頭がページ内に複数回出ます。最初の出現に飛びます
- AI の読み（一致）: モデル ID の欄が「qwen/qwen3.7-plus」で、文書の表記と1文字ずつ一致する。
- > qwen/qwen3.7-plus  
  [原文でハイライト](https://openrouter.ai/qwen/qwen3.7-plus#:~:text=qwen%2Fqwen3.7%2Dplus)
- > Qwen3.7-Plus is a cost-effective model in Alibaba's Qwen3.7 series.  
  [原文でハイライト](https://openrouter.ai/qwen/qwen3.7-plus#:~:text=Qwen3.7%2DPlus%20is%20a%20cost%2Deffective%20model%20in%20Alibaba%27s%20Qwen3.7%20series.)

### kimi-id@HF_KIMI Kimi K3（重み・ID）

- 出典: https://huggingface.co/moonshotai/Kimi-K3
- AI の読み（一致）: リポジトリ名は moonshotai/Kimi-K3、API は「kimi-k3」を選ぶと書かれ、重みは Kimi K3 License のもとで公開と明記されている（独自ライセンスであり、OSI 系のライセンスではない）。
- > You can access Kimi K3's API on https://platform.kimi.ai by selecting kimi-k3, and we provide OpenAI/Anthropic-compatible API for you.  
  [原文でハイライト](https://huggingface.co/moonshotai/Kimi-K3#:~:text=You%20can%20access%20Kimi%20K3%27s%20API%20on,and%20we%20provide%20OpenAI%2FAnthropic%2Dcompatible%20API%20for%20you.)
- > Open Frontier Weights: We release the full Kimi K3 model weights under the Kimi K3 License, making frontier intelligence openly available for research, deployment, and further innovation.  
  [原文でハイライト](https://huggingface.co/moonshotai/Kimi-K3#:~:text=Open%20Frontier%20Weights%3A%20We%20release%20the%20full,available%20for%20research%2C%20deployment%2C%20and%20further%20innovation.)

### flashlite-id@G_FL Gemini 3.5 Flash-Lite（モデル名・ID）

- 出典: https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite
- 注意: 引用の冒頭がページ内に複数回出ます。最初の出現に飛びます
- AI の読み（一致）: ページ題名が Gemini 3.5 Flash-Lite で、Model code のセルと Versions の Stable 行に gemini-3.5-flash-lite が文字単位で一致して載る。
- > Stable: gemini-3.5-flash-lite  
  [原文でハイライト](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite#:~:text=Stable%3A%20gemini%2D3.5%2Dflash%2Dlite)
- > gemini-3.5-flash-lite  
  [原文でハイライト](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite#:~:text=gemini%2D3.5%2Dflash%2Dlite)

### flashlite-batch@G_FL Gemini 3.5 Flash-Lite（提供形態）

- 出典: https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite
- 注意: 引用の冒頭がページ内に複数回出ます。最初の出現に飛びます
- AI の読み（一致）: Consumption options の表で「Batch API」のセルの次のセルが「Supported」。項目名と値が別の行（別セル）なので1つの引用にはできず、項目名のセルだけを引用した（「Supported」は同ページに多数あり単独では特定できない）。
- > Batch API  
  [原文でハイライト](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite#:~:text=Batch%20API)

### sonnet-id@ANT_S55 Claude Sonnet 5.5（モデル名・ID）

- 出典: https://platform.claude.com/docs/en/models/sonnet-5-5/overview
- 注意: 引用の冒頭がページ内に複数回出ます。最初の出現に飛びます
- AI の読み（一致）: ページ題名が Claude Sonnet 5.5 で、題名直下と Specifications の Model IDs 表（Claude API の行）に claude-sonnet-5-5 が文字単位で一致して載る。
- > claude-sonnet-5-5  
  [原文でハイライト](https://platform.claude.com/docs/en/models/sonnet-5-5/overview#:~:text=claude%2Dsonnet%2D5%2D5)
- > Claude Sonnet 5.5 offers the best combination of speed and intelligence.  
  [原文でハイライト](https://platform.claude.com/docs/en/models/sonnet-5-5/overview#:~:text=Claude%20Sonnet%205.5%20offers%20the%20best%20combination%20of%20speed%20and%20intelligence.)

### sonnet-id@ANT_OV Claude Sonnet 5.5（モデル名・ID）

- 出典: https://platform.claude.com/docs/en/models/overview
- 注意: 引用の冒頭がページ内に複数回出ます。最初の出現に飛びます
- AI の読み（一致）: 比較表の「Claude API ID」行の3列目（Claude Sonnet 5.5 の列）に claude-sonnet-5-5 が文字単位で一致して載る。同じ文字列が「Claude API alias」行にも載っている（列の対応は並び順による）。
- > claude-sonnet-5-5  
  [原文でハイライト](https://platform.claude.com/docs/en/models/overview#:~:text=claude%2Dsonnet%2D5%2D5)

### flash38-id@G_38 Gemini 3.8 Flash（モデル名・ID）

- 出典: https://ai.google.dev/gemini-api/docs/models/gemini-3.8-flash
- 注意: 引用の冒頭がページ内に複数回出ます。最初の出現に飛びます
- AI の読み（一致）: ページ題名が Gemini 3.8 Flash で、Model code のセルと Versions の Stable 行に gemini-3.8-flash が文字単位で一致して載る。
- > Stable: gemini-3.8-flash  
  [原文でハイライト](https://ai.google.dev/gemini-api/docs/models/gemini-3.8-flash#:~:text=Stable%3A%20gemini%2D3.8%2Dflash)
- > gemini-3.8-flash  
  [原文でハイライト](https://ai.google.dev/gemini-api/docs/models/gemini-3.8-flash#:~:text=gemini%2D3.8%2Dflash)

### qwen-fixed@ALI_PRICE Qwen3.7 Plus（固定版 ID）

- 出典: https://www.alibabacloud.com/help/en/model-studio/model-pricing
- 注意: 引用の冒頭がページ内に複数回出ます。最初の出現に飛びます
- AI の読み（一致）: 料金表で qwen3.7-plus の行に「Currently equivalent to qwen3.7-plus-2026-05-26」とあり、日付つき ID の行も同じ文字列。同じ文言が表ごとに7回出るため、先頭5語が一意の引用は取れない。
- > Currently equivalent to qwen3.7-plus-2026-05-26  
  [原文でハイライト](https://www.alibabacloud.com/help/en/model-studio/model-pricing#:~:text=Currently%20equivalent%20to%20qwen3.7%2Dplus%2D2026%2D05%2D26)
- > qwen3.7-plus-2026-05-26  
  [原文でハイライト](https://www.alibabacloud.com/help/en/model-studio/model-pricing#:~:text=qwen3.7%2Dplus%2D2026%2D05%2D26)

### qwen-fixed@ALI_MODELS Qwen3.7 Plus（固定版 ID）

- 出典: https://www.alibabacloud.com/help/en/model-studio/models
- AI の読み（根拠なし）: このページには別名の「qwen3.7-plus」しか載っておらず、日付つき ID（2026-05-26 を含む文字列）は1件も無い。「2026-05」「snapshot」で全文を検索して0件。
- 引用なし（該当する記載が見つからないことの確認）

### qwen-38@ALI_MODELS Qwen 系列（他の系列）

- 出典: https://www.alibabacloud.com/help/en/model-studio/models
- 注意: 引用の冒頭がページ内に複数回出ます。最初の出現に飛びます
- AI の読み（一致）: 「Text generation」の欄に ID「qwen3.8-max」「qwen3.8-flash」が qwen3.7-plus と並んで載っている。表示名（Qwen3.8 Max・Qwen3.8 Flash）の綴りは無く、ID 表記のみ。
- > qwen3.8-max  
  [原文でハイライト](https://www.alibabacloud.com/help/en/model-studio/models#:~:text=qwen3.8%2Dmax)
- > qwen3.8-flash  
  [原文でハイライト](https://www.alibabacloud.com/help/en/model-studio/models#:~:text=qwen3.8%2Dflash)

### qwen-notopen@ALI_MODELS Qwen3.7 Plus（open weight）

- 出典: https://www.alibabacloud.com/help/en/model-studio/models
- AI の読み（一致）: 全文（91行）を open・weight・hugging・modelscope で検索し、該当は無関係の「open-world model」1件だけ。ただしこのページはモデル ID を並べた推奨一覧で、個々のモデルの説明文が無いため、不在の根拠としては弱い。
- 引用なし（該当する記載が見つからないことの確認）

### sonnet-undated@ANT_IDS Claude Sonnet 5.5（バージョン固定）

- 出典: https://platform.claude.com/docs/en/about-claude/models/model-ids-and-versions
- AI の読み（一致）: 4.6 世代以降の日付なし ID は単一の固定スナップショットで、エイリアスではないと明記している。claude-sonnet-5-5 の名指しは無く（例示は claude-sonnet-4-6・claude-sonnet-5 など）、世代の一般則からの当てはめになる。同ページは、重みは固定でも配信基盤の更新で挙動に小さな差が出うるとも書いている。
- > For the 4.6 generation and later, the dateless ID is the canonical model ID for that release.  
  [原文でハイライト](https://platform.claude.com/docs/en/about-claude/models/model-ids-and-versions#:~:text=For%20the%204.6%20generation%20and%20later%2C%20the%20dateless%20ID%20is%20the%20canonical%20model%20ID%20for%20that%20release.)
- > A 4.6-generation ID such as claude-sonnet-4-6 is not an alias. It is the snapshot.  
  [原文でハイライト](https://platform.claude.com/docs/en/about-claude/models/model-ids-and-versions#:~:text=A%204.6%2Dgeneration%20ID%20such%20as%20claude%2Dsonnet%2D4%2D6%20is%20not%20an%20alias.%20It%20is%20the%20snapshot.)

### jev-id@TS_MODELS Jev（モデル ID）

- 出典: https://docs.typesafe.ai/models
- AI の読み（一致）: 「Jev 1.13」の ID 欄は「jev-1.13.0」で、jev-latest・jev-preview はどちらも現在 jev-1.13.0 を指す別名と書かれている。別名は新しいリリースで移ると明記。
- > Versioned IDs such as jev-1.13.0 are accepted by the model field whether or not they appear in the list.  
  [原文でハイライト](https://docs.typesafe.ai/models#:~:text=Versioned%20IDs%20such%20as%20jev%2D1.13.0%20are%20accepted,or%20not%20they%20appear%20in%20the%20list.)
- > An alias moves when a new release ships, so the answers behind it can change without a change on your side.  
  [原文でハイライト](https://docs.typesafe.ai/models#:~:text=An%20alias%20moves%20when%20a%20new%20release,change%20without%20a%20change%20on%20your%20side.)

### jev-output@TS_API Jev（出力値）

- 出典: https://docs.typesafe.ai/api
- AI の読み（一致）: Noul は yes である確率を返し、値は 0（no）〜1（yes）。全文を temperature・seed・top_p・sampling・random で検索して0件で、リクエスト本体の項目は state・model・questions の3つだけ。
- > A yes/no question. Returns the probability the answer is yes.  
  [原文でハイライト](https://docs.typesafe.ai/api#:~:text=A%20yes%2Fno%20question.%20Returns%20the%20probability%20the%20answer%20is%20yes.)
- > The yes/no answer on a scale from 0 (no) to 1 (yes).  
  [原文でハイライト](https://docs.typesafe.ai/api#:~:text=The%20yes%2Fno%20answer%20on%20a%20scale%20from%200%20%28no%29%20to%201%20%28yes%29.)

### jev-api@TS_API Jev（直接 API）

- 出典: https://docs.typesafe.ai/api
- AI の読み（一致）: 「Evaluation endpoint」に POST https://api.typesafe.ai/v1/systemone と書かれ、文書の URL と1文字ずつ一致する。
- > POST https://api.typesafe.ai/v1/systemone  
  [原文でハイライト](https://docs.typesafe.ai/api#:~:text=POST%20https%3A%2F%2Fapi.typesafe.ai%2Fv1%2Fsystemone)

### jev-notrain@TS_MCA TypeSafe（学習不使用）

- 出典: https://typesafe.ai/legal/mca
- AI の読み（一致）: 4.1 は、顧客の事前同意なしに Customer Data（Input と Output の総称）を学習用データセットに含めないと定める。「学習」は「モデルの重みを変更すること」と括弧書きで限定されている。
- > The foregoing license does not grant TypeSafe the right to, and TypeSafe will not, include Customer Data in a dataset used to train (i.e., to modify the model weights of) any artificial intelligence or machine learning models without Customer’s prior consent.  
  [原文でハイライト](https://typesafe.ai/legal/mca#:~:text=The%20foregoing%20license%20does%20not%20grant%20TypeSafe,machine%20learning%20models%20without%20Customer%E2%80%99s%20prior%20consent.)
- > including to generate outputs from the Services that are delivered to Customer (such outputs, “Output,” and, collectively with Input, “Customer Data”)  
  [原文でハイライト](https://typesafe.ai/legal/mca#:~:text=including%20to%20generate%20outputs%20from%20the%20Services,%E2%80%9COutput%2C%E2%80%9D%20and%2C%20collectively%20with%20Input%2C%20%E2%80%9CCustomer%20Data%E2%80%9D%29)

### jev-telemetry@TS_MCA TypeSafe（Telemetry）

- 出典: https://typesafe.ai/legal/mca
- AI の読み（一致）: 4.3 は Telemetry を「制限なく」処理できるとし、用途は本サービスの改善に加えて TypeSafe の他の製品・サービスの改善も含む。Telemetry には技術ログのほか要約統計・分類・「learnings」も含まれ、文書の記述は範囲を控えめに書いている。
- > TypeSafe may Process Telemetry without restriction, including to improve the Services or TypeSafe’s other products and services.  
  [原文でハイライト](https://typesafe.ai/legal/mca#:~:text=TypeSafe%20may%20Process%20Telemetry%20without%20restriction%2C%20including,Services%20or%20TypeSafe%E2%80%99s%20other%20products%20and%20services.)
- > “Telemetry” means information generated in connection with the Services, such as technical logs, hashes, summary statistics and classifications, metrics, and learnings related to Customer’s use of the Services.  
  [原文でハイライト](https://typesafe.ai/legal/mca#:~:text=%E2%80%9CTelemetry%E2%80%9D%20means%20information%20generated%20in%20connection%20with,related%20to%20Customer%E2%80%99s%20use%20of%20the%20Services.)

