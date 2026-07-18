# Prevalence-Adaptive Screening Strategy for Systematic Reviews

大規模言語モデル（LLM）による適格文献有病率推定に基づく適応型スクリーニング戦略の開発およびシミュレーション検証

Development and simulation-based validation of a prevalence-adaptive screening strategy informed by large language models for systematic reviews

## 概要

システマティックレビューのタイトル・抄録／全文スクリーニングにおいて、LLMで適格文献の有病率（prevalence）を事前推定し、その推定値と不確実性に応じて ASReview・LLM・人手確認・ランダム監査・統計学的停止基準を組み合わせる適応型戦略を開発し、過去に完了したレビューの実データを用いたシミュレーションで外部検証する方法論研究。

**主要成功基準**：各レビュー・各シミュレーションrunにおいて感度95%以上を達成する確率 π について、片側95%下側信頼限界が **0.90 を超える**こと（L95%(π) > 0.90）。

## リポジトリ構成

```
.
├── README.md                        # 本ファイル
├── PROTOCOL.md                      # 研究プロトコル v0.2（本体）
├── DECISIONS.md                     # 設計上の決定事項ログ（根拠つき）
├── TBD.md                           # 未確定事項の一覧（ID・優先度つき）
├── CHANGELOG.md                     # プロトコル改訂履歴
├── docs/
│   ├── statistical_appendix.md      # サンプルサイズ・検出力の導出（再現コードつき）
│   ├── data_submission_guide.md     # 協力者向けデータ提出ガイド
│   └── cdsr_label_reconstruction_sop.md  # CDSRラベル再構成SOP（v0.1、パイロット後に固定）
├── drafts/                          # TBD確定作業の決定案・外部レビュー記録（監査証跡）
└── scripts/
    └── sample_size_power.py         # サンプルサイズ・検出力計算スクリプト
```

## TBDの表記規約

未確定事項はプロトコル本文中で **`[TBD-##]`** の形式で明示している。全TBDの一覧・優先度・依存関係は [TBD.md](TBD.md) を参照。GitHub上では各TBDを1つのIssueに変換して管理することを想定している。

確定済みの設計判断（なぜそう決めたか）は [DECISIONS.md](DECISIONS.md) に記録している。

## 現在のステータス（2026-07-19時点）

- プロトコル v0.6 ドラフト（解析・シミュレーション詳細まで確定。主要解析＝primary runのClopper–Pearson片側下限、estimandは固定LLM出力への条件付けとして明確化。残るTBDは管理事項・データ依存項目のみ）
- データセット確保状況：DTAレビュー13件（自前）、CDSRレビュー69件（CC-BY、独立性確認済み）、協力者提供分 約50件（収集中）。追加収集も継続中
- 次のマイルストーン：データ提供合意文書の作成 → 協力者への依頼発出（[docs/data_submission_guide.md](docs/data_submission_guide.md)）

## ライセンス

ドキュメント・コードのライセンス：[TBD-36]（候補：ドキュメント CC-BY 4.0、コード MIT／Apache-2.0）

## 引用

本プロトコルを引用する場合：[TBD-37]（OSF等への登録後にDOIを記載）
