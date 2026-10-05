# Prevalence-Adaptive Screening Strategy for Systematic Reviews

大規模言語モデル（LLM）による適格文献有病率推定に基づく適応型タイトル・抄録スクリーニング戦略の開発およびシミュレーション検証

Development and simulation-based validation of a prevalence-adaptive title-and-abstract screening strategy informed by large language models for systematic reviews

## 概要

システマティックレビューのタイトル・抄録スクリーニングにおいて、LLMで適格文献の有病率（prevalence）を事前推定し、その推定値と不確実性に応じて ASReview・LLM・人手確認・ランダム監査・統計学的停止基準を組み合わせる適応型戦略を開発し、過去に完了したレビューの実データを用いたシミュレーションで外部検証する方法論研究。全文スクリーニングは対象外（ASReviewの特徴量抽出・埋め込みが全文長のテキストを扱えないため。v1.1・D-20で確定）。

**主要成功基準**：感度95%以上を達成する確率 π について、片側95%下側信頼限界が **0.90 を超える**こと（L95%(π) > 0.90）。confirmatory解析は、外部検証時に固定したLLM出力の下で、review-familyごとに事前指定した1つのシミュレーションrun（primary run）を用いる（PROTOCOL.md 12.1・15.2）。

## リポジトリ構成

```
.
├── README.md                        # 本ファイル
├── PROTOCOL.md                      # 研究プロトコル（本体。現行版は v1.17。改訂履歴は CHANGELOG.md）
├── DECISIONS.md                     # 設計上の決定事項ログ（根拠つき）
├── TBD.md                           # 未確定事項の一覧（ID・優先度つき）
├── CHANGELOG.md                     # プロトコル改訂履歴
├── docs/
│   ├── statistical_appendix.md      # サンプルサイズ・検出力の導出（再現コードつき）
│   ├── data_submission_guide.md     # 協力者向けデータ提出ガイド
│   ├── pre_registration_exploration.md  # 初回登録前に実施した探索の記録（21章が参照。登録文書に添付）
│   ├── experiment_plan_searchbench.md   # 検索式ベースのデータ（191レビュー）による登録前の実験の計画（D-30）
│   ├── experiment_plan_read_depth.md    # 必要読了量のレビュー単位校正と停止検定の改良：追加実験の計画（登録前の探索。D-33・D-34）
│   ├── abstract_undecidable_sop.md      # 抄録のみでは判断できない組み入れが起こっているレビューの判定手順（D-31）
│   ├── searchbench_reviews.csv      # 同、対象191レビューの一覧
│   ├── cdsr_label_reconstruction_sop.md  # CDSRラベル再構成SOP（v0.1、パイロット後に固定）
│   └── figures/
│       └── study_flowchart.png/.svg # PROTOCOL.md冒頭の図1（研究の流れ、再現コードつき）
├── drafts/                          # TBD確定作業の決定案・外部レビュー記録（監査証跡）
├── scripts/
│   ├── sample_size_power.py         # サンプルサイズ・検出力計算スクリプト
│   └── generate_study_flowchart.py  # 図1（研究の流れ）生成スクリプト
└── simulation/                      # 合成データによる v0 シミュレータ（設計は simulation/README.md）
    ├── toy/                         # 2026-10-01 の試算（無作為標本の情報量・停止検定の標本比率）
    ├── tiab_sim/                    # パッケージ（合成データ・event-log オラクル・推定・停止検定・戦略・ランナー・集計・Optuna 探索）
    └── tests/                       # pytest
```

## TBDの処理記録

策定過程の未確定事項（TBD-01〜37）は全て処理済みで、[TBD.md](TBD.md) が処理記録（どのD-##で・どう解決したか）を保持している。本文に未解決の `[TBD-##]` マーカーは残っていない。データ収集に依存する項目（最終データセット数・分割の実行等）は、確定のための手順・基準が本文に事前規定されている。

確定済みの設計判断（なぜそう決めたか）は [DECISIONS.md](DECISIONS.md)（D-01〜D-32）に記録している。決定の変更はプロトコル逸脱（PROTOCOL.md 23章）として扱う。

## 現在のステータス（2026-10-05時点。各項目の日付は記載時点）

- **プロトコル v1.17（登録版。2026-10-06）**：v1.3以降の変更は [CHANGELOG.md](CHANGELOG.md) を参照。以下は v1.2 時点（2026-07-22）の記載：全37 TBDの処理方針が確定（うちTBD-01＝研究者情報のみOSF登録直前の記入待ち）。v1.1で対象をタイトル・抄録スクリーニングのみに限定（D-20）。v1.2でChan et al. 2025データセットを開発データの追加供給源として採用（D-21、外部検証には不使用）。決定過程は drafts/（決定案・codexレビュー・選択結果）に監査証跡として保存
- データセット確保状況：DTAレビュー13件（自前）、CDSRレビュー69件（CC-BY、独立性確認済み）、協力者提供分 約50件（収集中）、Chan et al. 2025データセット8,630件（開発データ限定、Cochrane-bench経由）。追加収集も継続中
- 次のマイルストーン：①研究者情報の記入→OSF Registries初回登録（PROTOCOL.md 21章）、②データ提供合意文書・DMP・適格性/重複判定SOPの作成（TBD.mdの作成待ち文書）→ 協力者への依頼発出（[docs/data_submission_guide.md](docs/data_submission_guide.md)）
- シミュレーションコード（2026-10-01追記）：PROTOCOL.md 14.2 のストレステストを合成データで先行実装した v0 を [simulation/](simulation/README.md) に置いた。実データ・実LLM・ASReview は未接続で、プロトコルが開発段階で確定する規則はパラメータ化した仮置き。プロトコル本文の変更は伴わない
- プロトコル v1.9（2026-10-01追記）：感度評価の参照基準を、タイトル・抄録段階の「全文確認に進める」から最終組み入れに変更した（D-25）。v1.3〜v1.8の変更は [CHANGELOG.md](CHANGELOG.md) を参照。シミュレータは2種類のラベル（スクリーニング判定ラベルと最終組み入れ）に対応済みで、採点は最終組み入れで行う（[simulation/README.md](simulation/README.md)）

## ライセンス

* ドキュメント（PROTOCOL.md、docs/ 等）：**CC-BY 4.0**
* コード（scripts/ 等）：**MIT**

ただし、第三者資料（CDSR由来データ・引用文献）、協力者提供データ、およびLLMモデル出力には上記ライセンスを適用しない。これらはそれぞれの提供条件・利用規約に従う（除外範囲はデータごとに別記する）。（確定済み：[DECISIONS.md](DECISIONS.md) D-19）

## 引用

本プロトコルの引用には、OSF Registries登録により付与されるDOIを用いる（登録後にここへ記載）。コードの引用はGitHubリリースのバージョンを用い、プロトコルDOIとは区別する。（D-19）
