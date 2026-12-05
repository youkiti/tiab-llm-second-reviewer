# Vembye の公開データの監査のまとめ（Issue #48 の作業 1）

作成日：2026-10-09。Issue #48 が求めた監査表にあたる。件数や列の役割の詳しい記録は、すでに次の場所にあるので、ここには写さず、どこに何があるかと、作業 1 で残っていた確認の結果だけを書く。

## 1. どこに何があるか

| 内容 | 場所 |
|---|---|
| 取得元の revision、ファイルごとの URL・SHA-256、ライセンス、注意点 | `experiments/tiab_exp/humanvotes/sources.json` |
| レビュー別の、報告書の列と RIS の役割 | `experiments/tiab_exp/humanvotes/vembye_reviews.json` |
| レビュー別の件数（文献、票、2 人の票がそろう文献、不一致、重複・矛盾・結合漏れ） | ビルドの出力 `benchmark.json` の `audit`（git 管理外）。まとめは Issue #48 のコメントと PR #51 の本文 |
| 出力の形式と、欠測・食い違いの扱い | `experiments/README.md` の「判定者別の票を持つ公開データ（humanvotes）」 |
| 最終組み入れと適格基準の作り方、対象にしたレビューと外したレビュー、限界 | `experiments/tiab_exp/humanvotes/curation/README.md` |
| 抄録段階で通過でなかった最終組み入れの監査 | `experiments/tiab_exp/humanvotes/curation/audit_odd62/REPORT.md` |
| ヒトの票と AI の判定の結果 | [pre_registration_exploration.md](pre_registration_exploration.md) 3.11 |

## 2. 使える範囲

- 票と抄録段階のラベルがあるのは 25 レビュー（著者が解析したのは 21）。
- 最終組み入れと適格基準まで付けたのは 10 レビュー（Campbell 9、NIPH 1）、90,593 レコード、最終組み入れ 519 レコード。追加検証に使ったのはこの 10 件である。
- 外したレビュー：development training、deployment、school reviews（理由は `curation/README.md`）。レビュー論文が未入手か計画書だけのもの：NIPH の 4 件、group-based・sport・friends・testing frequency。
- 票がちょうど 2 人分あるレコードは、10 レビューで 80,661 件。レビューによって割合が違い、全レコードを代表しない。
- 票が初回の独立した判定か、すり合わせ後の状態かは、公開データからは分からない。

## 3. 既存のレビューとの重複（2026-10-09 に確認）

- 比べた相手：検索式ベースの開発データの一覧（`docs/searchbench_reviews.csv`、191 件）と、外部検証の一覧（`docs/external61_reviews.csv`、61 件）。合わせて 252 件で、重なりは無い。
- 252 件の掲載誌は、Cochrane-bench の `corpus_manifest.jsonl` の引用で、すべて Cochrane Database of Systematic Reviews だった。10 レビューは Campbell Systematic Reviews（9 件）と BMC Geriatrics（1 件）で、同じ論文は含まれない。
- Campbell と Cochrane の両方で公表されたレビューが混ざっていないかを見るため、10 レビューの題名を、252 件の題名（Cochrane-bench の解析済みファイルの `title`）と単語の重なりで照合した。最も近い組でも主題が別だった（例：voluntary に最も近いのは、ひとり親の就労支援のレビュー。chronic pain に最も近いのは、分娩後出血の質的エビデンス統合）。
- 結論：10 レビューは、開発データにも外部検証の 61 レビューにも含まれない。
- Chan のデータ（開発に使った 22 レビューを含む）は Cochrane のレビューから作られているので、同じ理由で重ならない。Chan の全レビューの一覧との照合はしていない。

## 4. 公表時期と、学習データに含まれる可能性

| レビュー | 掲載 | 年 |
|---|---|---|
| campbell_asylum | Campbell Systematic Reviews | 2015 |
| campbell_class_size | Campbell Systematic Reviews | 2018 |
| campbell_voluntary | Campbell Systematic Reviews | 2020 |
| campbell_adult_child_ratio | Campbell Systematic Reviews | 2022 |
| campbell_inclusion | Campbell Systematic Reviews | 2022 |
| campbell_outreach | Campbell Systematic Reviews | 2022 |
| campbell_service_learning | Campbell Systematic Reviews | 2022 |
| campbell_foster_adoptive | Campbell Systematic Reviews（CL2-18-e1209） | 2022（巻号からの推定） |
| campbell_class_size_special_edu | Campbell Systematic Reviews（CL2-19-e1345） | 2023（巻号からの推定） |
| niph_who_qes_chronic_pain | BMC Geriatrics（doi:10.1186/s12877-023-04608-4） | 2024 |

- 年は、Vembye のリポジトリに同梱された PDF のファイル名と、BMC Geriatrics の DOI による。2 件は巻号からの推定で、PDF の本文では確かめていない。
- 10 件とも、レビュー論文は公開されている。Vembye の票と RIS も公開のリポジトリにある（README は 2024 年のプレプリントを引用している）。Jev・Qwen の学習データに、レビュー論文やこのデータが含まれている可能性は否定できない。プロトコルの D-04 と同じく、限界として扱う。
- 公表が新しいレビューほど学習データに含まれにくい、という層別はしていない（10 件では分けても読めない）。

## 5. 研究責任者の判断（2026-10-09）

（題名か DOI の完全一致を追加の目視をしないとした下の判断は、2026-11-02 に取りやめた。6 節）

- 題名か DOI の完全一致で対応づけた最終組み入れ（未確認の 498 件）は、問題ない仮定として、追加の目視をしない。
- 拡張（NIPH の残り 4 件の入手、Gates 2020・Wang 2020 の著者へのデータ依頼、Mortensen 2017 を対象に加えること）は行わない。将来、購入したベンチマークを加える場合は、`experiments/tiab_exp/humanvotes/` の共通形式（レコード、判定者別の票、`label_ta`・`label_final`、来歴）に変換すれば、同じ集計にかけられる。

## 6. 完全一致の確認と最終組み入れの訂正（2026-11-02）

原稿の Methods の記述を事実に合わせるため、未確認の 498 レコードのうち 2026-10-09 に見た 14 件を除く 484 件を確認した。計画書（`docs/experiment_plan_humanvotes.md`）と探索の記録は固定の記録なので書き換えず、計画の後の変更としてここに記す。

- 484 件の結果：同じ文献 466、別の版 16、別の文献 2。研究責任者の規則で、題名・第一著者・年の 3 項目が一致した 381 件と、年だけ 1 年違う 6 件は人が見ずに同じ文献とした。
- 最終組み入れ 519 レコードのうち、人の目視 132、機械照合 387。
- 別の文献 2 件（`campbell_class_size` の 13740475 と 13742619）を外して 517 にした。別の版 16 件は残した。`vembye_final_inclusion.json` を直した。
- 2 件はどちらも票が 3 人で、2 票の集合に入らないので、表 3 の値は変わらない。解析から外れた最終組み入れは 184 から 182 になる。
