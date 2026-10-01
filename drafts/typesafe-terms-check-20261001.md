# TypeSafe（Jev）の利用条件の調査（公開資料）

実施日：2026-10-01／調査：codex（gpt-6-astra、Web 検索つき、読み取り専用）。研究責任者の指示（改訂案のレビュー時のコメント「これ、codexにしらべさせて」）による。

以下は codex の最終出力をそのまま保存したもの。Claude が原文ページを開いて抜き取り確認したのは 3 点（Master Customer Agreement 4.1・4.3 の文言と更新日、公式ドキュメントでの Jev の説明＝汎用の判定モデルであること、zero data retention が Enterprise 顧客向けであること）で、codex の記載と一致した。それ以外の項目は Claude の側では確認していない。提供者の規約は更新されうるので、実行時に改めて確認して記録する（PROTOCOL.md 8.1 の実行設定 7、20 章の 5）。

---

**結論：一部確認できました。** TypeSafe の公開 API 契約には、顧客の事前同意なしに入力・出力をモデル学習に使わないという条項があり、プロトコルの「学習不使用」の根拠になります。ただし、通常契約の具体的な保持日数、ログ・バックアップの削除期限、下位処理者の一覧は確認できず、**学習不使用を zero data retention（ZDR）と記録することはできません**。[API 契約](https://typesafe.ai/legal/mca)・[ZDR の公式説明](https://docs.typesafe.ai/legal)

以下の確認日はすべて **2026-10-01** です。公開ページを実際に開いて確認し、取得できなかった情報は明記しました。ファイルの変更や変更を伴うコマンドの実行はしていません。

### 1. 提供者の正式名称・公式サイト・公式ドキュメント

- **正式名称：TypeSafe AI, Inc.** 公開契約にこの名称が記載されています。[Master Customer Agreement](https://typesafe.ai/legal/mca)
- **公式サイト：** [https://typesafe.ai/](https://typesafe.ai/)
- **公式ドキュメント：** [Introduction](https://docs.typesafe.ai/introduction)、[Models](https://docs.typesafe.ai/models)、[API reference](https://docs.typesafe.ai/api)

公式モデル一覧は **Jev 1.13＝`jev-1.13.0`** と明記しています。TiAb Review Plugin の README も同じモデル ID と TypeSafe のキー発行先を示しており、調査対象を結び付けられました。プログラミング言語関連の同名事業者とは区別できます。[公式 Models](https://docs.typesafe.ai/models)・[TiAb Review Plugin](https://github.com/youkiti/tiab-review-plugin)

なお、公式には文献スクリーニング専用モデルではなく、構造化された判断を返す汎用の「System One model」と説明されています。[公式 Introduction](https://docs.typesafe.ai/introduction)

### 2. 入力がモデルの学習・改善に使われるか

**事前同意なしのモデル学習を禁止する契約条項を確認できました。**

API に適用される **Master Customer Agreement（MCA、最終更新 2026-09-23）§4.1** は、Customer Data を入力・出力の両方と定義し、顧客の事前同意なしにモデルの重みを変更する学習用データセットへ含めないと定めています。該当文の短い抜粋：

> “TypeSafe will not, include Customer Data in a dataset used to train”  
> “without Customer’s prior consent.”

出典：[MCA §4.1](https://typesafe.ai/legal/mca)、確認日：2026-10-01。

**Privacy Policy（最終更新 2025-11-19）** も API を適用対象とし、Input にプロンプト・データ・指示を含め、次のように明記しています。

> “We will not train or fine tune any artificial intelligence or machine learning models on your prompts or other Input.”

出典：[Privacy Policy — Personal Data You Provide to Us](https://typesafe.ai/legal/privacy-policy)、確認日：2026-10-01。

ただし、**サービス改善全般まで禁止しているわけではありません**。MCA §4.3 は Telemetry のサービス・製品改善への利用を認めています。したがって「モデル学習に使わない」と「改善目的の処理が一切ない」は区別が必要です。[MCA §4.3](https://typesafe.ai/legal/mca)

ウェブサイト用の [Terms of Use](https://typesafe.ai/legal/terms) と API 用 MCA は別文書です。研究記録では MCA を主たる契約根拠として残すのが適切です。

### 3. 入力・出力の保持期間、削除、ログ、ZDR

| 対象 | 確認できた条件 |
|---|---|
| 入力・出力の具体的な保持日数 | **公開情報では確認できなかった。** |
| 個人データの保持基準 | Privacy Policy はサービス提供・事業目的に合理的に必要な期間。DPA も処理目的と法令を考慮して必要な期間とする。 |
| 削除要求 | Privacy Policy は、要求があり処理目的上不要になった個人データを削除または個人を識別できない形にすると説明。法令による保持例外あり。 |
| 契約終了・バックアップ | MCA §10.3 は任意の削除を認める一方、通常バックアップへの機密情報の残存を認める。完全削除期限は確認できない。 |
| ログ | MCA §4.3 の Telemetry に技術ログ、ハッシュ、集計統計・分類、指標などを含む。本文がログに含まれるか、ログの保持日数は未確認。 |
| ZDR | **Enterprise 顧客向けに提供あり。通常アカウントへの自動適用は確認できない。** |

出典：[Privacy Policy — Retention](https://typesafe.ai/legal/privacy-policy)、[DPA — Schedule I §8](https://typesafe.ai/legal/data-processing)、[MCA §§4.1・4.3・10.3](https://typesafe.ai/legal/mca)、[Legal](https://docs.typesafe.ai/legal)。

DPA の保持基準の抜粋：

> “Customer Personal Data will be retained for as long as necessary”

出典：[DPA](https://typesafe.ai/legal/data-processing)、確認日：2026-10-01。

ZDR の公式説明：

> “We also offer zero data retention (ZDR) for enterprise customers.”

窓口は **sales@typesafe.ai** です。ZDR におけるログ・キャッシュ・バックアップ・法令例外の範囲は、公開説明では確認できませんでした。[Legal](https://docs.typesafe.ai/legal)、確認日：2026-10-01。

また、MCA §4.1 は Telemetry 生成、不正・濫用監視、法令対応について期限のない処理権を規定しています。これは「全データを永久保存している」という実態の証明ではありませんが、有限の削除期限の保証にもなりません。[MCA §4.1](https://typesafe.ai/legal/mca)

### 4. 学習利用のオプトアウトの有無・方法

**TypeSafe 直接 API は、公開条項上、学習利用からオプトアウトしなければならない方式ではありません。** MCA は事前同意がない学習を禁止し、Privacy Policy は入力の学習・ファインチューニング不使用を明記しています。[MCA §4.1](https://typesafe.ai/legal/mca)・[Privacy Policy](https://typesafe.ai/legal/privacy-policy)

学習利用を拒否する専用設定、同意済みの場合の撤回手順は、**公開情報では確認できませんでした**。

OpenRouter には、学習する提供者へのルーティングを拒否するアカウント設定があります。ただし、その設定は OpenRouter 自身のデータ利用方針とは別だと説明されています。[OpenRouter — Provider Logging](https://openrouter.ai/docs/guides/privacy/provider-logging)

**学習拒否設定と ZDR は別です。** TypeSafe の ZDR は前項の Enterprise 向け相談事項です。

### 5. 保存場所、下位処理者、DPA

**保存・処理場所：米国。** Privacy Policy の「International Visitors」は、サービスを米国でホストし、米国へ個人データを移転して保存・処理すると説明しています。個別のクラウドリージョンや、全バックアップ・下位処理者の所在地までは確認できませんでした。[Privacy Policy](https://typesafe.ai/legal/privacy-policy)

**DPA：公開されています。** 最終更新は **2026-04-24**。顧客を管理者、TypeSafe を処理者として扱い、文書化された指示に従った処理、下位処理者管理、国際移転に関する条項を置いています。[Data processing addendum](https://typesafe.ai/legal/data-processing)

DPA §3.1 の下位処理者一覧の参照先：

- [https://trust.typesafe.ai/subprocessors](https://trust.typesafe.ai/subprocessors)

この URL と [Trust Center](https://trust.typesafe.ai/) は開きましたが、調査ツールでは本文が取得できず、**下位処理者の社名・業務・処理国は確認できませんでした**。一覧が存在しないという意味ではありません。

DPA §3.2 は新たな下位処理者の事前通知と、通知から15日以内の合理的なプライバシー・セキュリティ上の異議申立てを定めています。[DPA §3.2](https://typesafe.ai/legal/data-processing)

### 6. API の提供経路

**自社 API と OpenRouter 経由の両方を確認できました。**

| 経路 | エンドポイント・モデル |
|---|---|
| TypeSafe 直接 | `POST https://api.typesafe.ai/v1/systemone`、`jev-1.13.0` |
| OpenRouter | Decisions API `POST https://openrouter.ai/api/alpha/decisions`、`typesafe/jev-1.13` |

出典：[TypeSafe API reference](https://docs.typesafe.ai/api)、[OpenRouter モデルページ](https://openrouter.ai/typesafe/jev-1.13)、[OpenRouter 自身による API 説明](https://openrouter.ai/blog/insights/what-is-jev/)。

OpenRouter は仲介サービス自身についての一次情報ですが、**TypeSafe 自身の契約ではありません**。仲介経由の場合、TypeSafe の学習不使用条項だけで経路全体の扱いを確認したことにはならず、OpenRouter 側の条件も別途記録する必要があります。[OpenRouter — Provider Logging](https://openrouter.ai/docs/guides/privacy/provider-logging)

第三者の **TiAb Review Plugin** も、直接 API と OpenRouter 経由の両モデルを選択できると説明しています。これは実装の説明であり、データ保護の契約保証ではありません。[README](https://github.com/youkiti/tiab-review-plugin)

### 7. バージョン固定、更新・廃止方針

公式 Models は `jev-1.13.0` を**バージョン付きモデル ID**として示し、特定版で閾値を調整した場合はエイリアスではなく、その ID を指定するよう説明しています。[Models](https://docs.typesafe.ai/models)

- `jev-latest`：最新の安定版を指す。確認時は `jev-1.13.0`。
- `jev-preview`：プレビューを含む最新リリースを指す。確認時は同じ版。
- レスポンスの `model` フィールド：実際に回答したバージョンを記録できる。

引用：

> “An alias moves when a new release ships”

出典：[Models — Aliases](https://docs.typesafe.ai/models)、確認日：2026-10-01。

したがって、`jev-1.13.0` は**リリース版の選択を固定するもの**とは確認できます。ただし、同じ ID の下で重み・前処理・推論実装のすべてが永久不変である保証、完全に同じ数値を返す保証は、公開情報では確認できませんでした。

MCA §2.5 は API 更新と、重大な悪影響が予想される更新の事前通知に向けた合理的努力を規定しています。**モデル別の最低提供期間、廃止予告日数、旧版維持の保証は確認できませんでした。** [MCA §2.5](https://typesafe.ai/legal/mca)

### 8. 学習データ・カットオフ・評価データ、Cochrane との関係

**学習方法については RLCD、主な学習言語については英語との説明があります。** しかし、学習コーパスの具体的な一覧、学習カットオフ日、Cochrane レビュー由来データを学習に含めた／含めなかったという明示は、公開情報では確認できませんでした。[AI primer](https://docs.typesafe.ai/introduction/machine-learning-primer)・[Models — Language support](https://docs.typesafe.ai/models)

公式発表記事には、独自のワークフロー評価と外部モデルの確率を参照値にする方法の説明があります。また標準ベンチマーク表をモデル発表に載せない方針も公表しています。これらは **Cochrane データの学習混入がないことの証明にはなりません**。[公式発表記事](https://typesafe.ai/blog/introducing-system-one-models-and-jev)・[評価方針](https://typesafe.ai/blog/antibenchmaxxing)

公式発表記事の FAQ に学習データの出所に関する質問はありますが、取得できた本文では回答を確認できませんでした。

関連する第三者情報は次のとおりです。

| 公開情報 | 確認内容・限界 |
|---|---|
| [TiAb Review Plugin](https://github.com/youkiti/tiab-review-plugin) | タイトル・抄録スクリーニングへの Jev 利用、基準要素別の確率を記録する実装説明を確認。 |
| [titan-sr-jev-replication](https://github.com/youkiti/titan-sr-jev-replication) | GitHub ページと raw README は取得エラーで開けませんでした。 |
| [Jev Show の掲載](https://www.jev.show/) | 上記リポジトリを、22件の Cochrane レビューによる TITAN-SR 外部検証を Jev と TiAb のエンジンで再現するプロジェクトとして紹介。これは第三者の紹介で、リポジトリ本文の直接確認ではありません。 |

**第三者が Cochrane データで評価したという情報と、TypeSafe がそのデータで学習・評価したという情報は別です。後者は確認できませんでした。**

### 9. temperature・seed と、0〜1 の出力の意味

**temperature・seed：公式 HTTP API のリクエスト仕様に指定項目は確認できませんでした。** 公開されているトップレベルの項目は `state`、`model`、`questions` です。「指定できる」「temperature=0 に固定される」「seed で再現できる」とは記録できません。[API reference](https://docs.typesafe.ai/api)

0〜1 の数値は、フィールドによって意味が異なります。

| フィールド | 公式説明 |
|---|---|
| `noul` | Yes/No 質問に対して、答えが Yes となる確率。0 が No、1 が Yes。 |
| `probabilities` | Choice の各選択肢、Score の各段階についての確率分布。合計1。 |
| `confidence` | Choice・Score の確率分布から計算した確信度。Noul には付かない。 |
| `score` | 順序付き段階の確率加重値。必ずしも0〜1ではない。 |

出典：[API reference](https://docs.typesafe.ai/api)・[Confidence](https://docs.typesafe.ai/confidence)。

Noul の原文：

> “Returns the probability the answer is yes.”

出典：[API reference — Noul](https://docs.typesafe.ai/api)、確認日：2026-10-01。

文献スクリーニングで「この基準に合うか」と質問した場合、その質問への Yes のモデル推定値と解釈できます。**レビュー全体への組み入れ確率、実測感度、正解率と自動的に同一視はできません。** 公式も、校正は多数の予測群についての性質であり、個別回答の保証ではないと説明しています。[AI primer — RLCD and calibrated decisions](https://docs.typesafe.ai/introduction/machine-learning-primer)

### 提供者へ直接問い合わせるべき質問

1. 当該アカウント・プランには公開 MCA が適用されるか。別契約や学習利用への同意は存在するか。
2. タイトル・抄録・組み入れ基準と出力について、通常時・障害時・濫用監視時それぞれの保持日数は何日か。
3. Telemetry に入力本文、出力、要約、埋め込みなどが含まれるか。モデル評価・校正・改善への利用範囲は何か。
4. 削除の申請方法、処理期限、バックアップからの消去期限、削除証明の提供可否は。
5. Enterprise ZDR は何を対象とし、ログ・キャッシュ・バックアップ・法令対応にどの例外があるか。
6. 最新の下位処理者一覧、処理目的、処理国・リージョン、DPA の当該アカウントへの適用を提示できるか。
7. OpenRouter 経由でも同じ学習不使用・保持条件が適用されるか。ZDR 契約を引き継げるか。
8. `jev-1.13.0` が固定する対象、同一 ID 内の変更可否、提供終了の予告期間、再現性の保証範囲は。
9. 学習カットオフと、Cochrane／TITAN-SR 関連データの事前学習・追加学習・評価への利用歴は。
10. temperature・seed の正式な対応状況と、同一入力で数値が変動する条件は。

問い合わせ先として公開されているのは、データ処理について **privacy@typesafe.ai**、ZDR について **sales@typesafe.ai** です。[Privacy Policy](https://typesafe.ai/legal/privacy-policy)・[Legal](https://docs.typesafe.ai/legal)

---

## 研究責任者の判断（2026-10-01、調査結果を受けて）

研究責任者の発言：「zdrは関係なくて、学習されないならそれで大丈夫だよ　問い合わせなくても大丈夫　直接api」。

* **20章の5の条件の充足**：Jev を提供者の直接 API で用いる場合、Master Customer Agreement 4.1（2026-09-23 更新）と Privacy Policy により、入力データがモデル学習に使用されないことを利用規約上確認できたものと判断する。zero data retention は 20章の5の要件ではなく、求めない
* **保持期間・取り扱い条件の記録**：規約上の記載をそのまま記録する。具体的な保持日数の定めは無く、Privacy Policy と DPA は「必要な期間」保持するとする。技術ログ等（Telemetry）はサービス改善に用いられうる（同契約 4.3）。処理場所は米国。これらは上の調査結果に記載のとおりである
* **提供者への問い合わせ**：行わない
* **提供経路**：提供者の直接 API（D-27）

D-27 の「認識している帰結」は、保持期間・取り扱い条件の記録と、アカウントへの同契約の適用の確認を未了の事項として挙げている。前者は本記録をもって済んだものとし、後者は問い合わせを行わず、公開の契約が適用されるものとして扱う。協力者提供データの送信には、従来どおり提供者（協力者）の明示同意が要る（20章の5、[docs/data_submission_guide.md](../docs/data_submission_guide.md)）。規約は更新されうるので、実行時に改めて確認して記録する（8.1 の実行設定 7）。D-27 の本文は書き換えない。
