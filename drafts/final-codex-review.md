# 最終フェーズ codex全文レビュー結果（v0.7→v1.0）

実行日：2026-07-19／モデル：gpt-5.6-sol（medium）／sandbox: read-only

---

結論：設計の骨格は十分に強く、OSF事前登録に耐える水準です。ただし、現状のまま「v1.0最終版」とするには、解析単位と開発時の選択手順に重要な曖昧さが残っています。以下の修正必須項目を直せば、登録して問題ないと判断します。Markdownリンク切れは検出されませんでした。

## 1. 章間の矛盾・参照切れ

### 重要な不整合

1. **review-familyと主要解析単位が一致していない**

   family内の複数データセットを使用しても「独立レビュー数には1件」とすると規定されていますが、主要解析は「nレビュー中の成功数」に対するClopper–Pearson法です。family内に複数の $Y_{i1}$ がある場合、

   - どれを代表値にするか
   - 全データセット成功をfamily成功とするか
   - 代表データセットだけを主要解析に使うか

   が未規定です。[PROTOCOL.md:144](C:\Users\youki\codes\tiab-screening-simulation\PROTOCOL.md:144)、[PROTOCOL.md:554](C:\Users\youki\codes\tiab-screening-simulation\PROTOCOL.md:554)、[PROTOCOL.md:638](C:\Users\youki\codes\tiab-screening-simulation\PROTOCOL.md:638)

   現状では「独立単位はfamily」と「二項試行単位はレビュー」がずれており、主要信頼限界とサンプルサイズの前提に直結します。

2. **LLM構成をnested CVで共同選択すると書きつつ、共同選択項目からLLM構成が抜けている**

   8.3とD-17では12候補のLLM構成をnested CVで共同選択するとあります。しかし10.2、10.3の共同選択対象は「境界・戦略割当・監査規則・ASReview構成」で、LLM構成が列挙されていません。[PROTOCOL.md:267](C:\Users\youki\codes\tiab-screening-simulation\PROTOCOL.md:267)、[PROTOCOL.md:372](C:\Users\youki\codes\tiab-screening-simulation\PROTOCOL.md:372)、[PROTOCOL.md:386](C:\Users\youki\codes\tiab-screening-simulation\PROTOCOL.md:386)

3. **主要な安全層の「完全な手順・パラメータ」が登録後まで未固定**

   超幾何停止基準は戦略の中心ですが、「完全な手順・パラメータは実装時に固定」とされています。[PROTOCOL.md:360](C:\Users\youki\codes\tiab-screening-simulation\PROTOCOL.md:360)

   少なくとも候補範囲、選択規則、停止検定を反復する時点、標本サイズ・追加抽出規則、有限母集団補正の具体的実装を、v1.0で固定するか、「開発データだけを用いて選び外部検証前にロックする」再現可能な選択手順として明記すべきです。現状の「実装時に固定」だけでは研究者自由度が大きく残ります。

### 参照・決定ログ

- D-09は主要estimandを「9.1、12.1」で明確化したとしていますが、9.1は有病率 $p$ の定義であり、πのestimandは12.1です。[DECISIONS.md:62](C:\Users\youki\codes\tiab-screening-simulation\DECISIONS.md:62)
- D-11には外部検証でのLLM出力の扱いを将来固定するとの記述が残り、D-17で固定済みです。D-11の該当部分を「D-17で解決・置換」と注記すると履歴が明確です。[DECISIONS.md:76](C:\Users\youki\codes\tiab-screening-simulation\DECISIONS.md:76)
- 本文8.1にも同じ将来形が残っています。[PROTOCOL.md:226](C:\Users\youki\codes\tiab-screening-simulation\PROTOCOL.md:226)
- D-##自体の明白な取り違えは、上記以外には見当たりませんでした。

### 用語・旧記述

- READMEの構成表だけ「PROTOCOL v0.2」のままです。[README.md:18](C:\Users\youki\codes\tiab-screening-simulation\README.md:18)
- 「全37 TBDが解決」と「TBD-01が残置」が同時に書かれています。「37件すべて処理方針確定、うちTBD-01は登録直前記入待ち」などが正確です。[README.md:39](C:\Users\youki\codes\tiab-screening-simulation\README.md:39)
- TBD.md冒頭の「本文中の `[TBD-##]` に対応」「GitHub移行後」は、現在の状態と合いません。本文には未解決マーカーとしての `[TBD-##]` は残っていません。[TBD.md:3](C:\Users\youki\codes\tiab-screening-simulation\TBD.md:3)
- TBD-13は解決済みなのに内容欄が「主候補」となっています。[TBD.md:27](C:\Users\youki\codes\tiab-screening-simulation\TBD.md:27)
- READMEのπ説明は「各レビュー・各run」と一般化されていますが、confirmatory解析は固定LLM出力下のprimary runです。簡略説明としても一言補足した方がよいです。[README.md:11](C:\Users\youki\codes\tiab-screening-simulation\README.md:11)
- `review-family`、`family`、`レビュー`が混用されています。特にサンプルサイズでは「100レビュー」ではなく「100独立review-family」と統一すべきです。
- 「監査」は、有病率推定用監査と停止基準用ランダム標本の両方に使われています。「有病率推定監査」と「停止検証標本」などに分けると誤実装を防げます。
- 9.3の「信頼区間coverage」は、本文の定義に合わせ「95%不確実性区間coverage」が適切です。[PROTOCOL.md:328](C:\Users\youki\codes\tiab-screening-simulation\PROTOCOL.md:328)
- 11章の「旧候補」は最終登録版では履歴的残骸に見えます。[PROTOCOL.md:397](C:\Users\youki\codes\tiab-screening-simulation\PROTOCOL.md:397)

## 2. 登録可能性

目的、主要estimand、成功基準、解析法、サンプルサイズ、欠損対応、多重性、外部検証ロック、データ共有、逸脱記録は十分に揃っています。OSFプロトコルとして致命的な章の欠落はありません。

ただし、現在は「登録不能」ではないものの、**confirmatory外部検証の完全なv1.0としては未完成**です。特に以下の2点は結果解釈を変えうるため、登録前に解消すべきです。

- family内複数データセットを主要二項解析へどう集約するか
- LLM構成を含むnested CV共同選択と安全層パラメータの再現可能な確定手順

研究者名・所属・資金・COIのプレースホルダーは、当然ながら実際のOSF登録前に実値へ置換が必要です。[PROTOCOL.md:15](C:\Users\youki\codes\tiab-screening-simulation\PROTOCOL.md:15)

適格性・重複判定SOP、DMP、データ提供合意文書が未作成であること自体は、初回登録の致命傷ではありません。ただし、本文どおりデータ整備・協力者依頼より前に固定する必要があります。[TBD.md:53](C:\Users\youki\codes\tiab-screening-simulation\TBD.md:53)

## 3. 数値・数式

- 16章の許容失敗数・検出力は、付属スクリプトの結果と整合しています。
- $0.95^2=0.9025\approx90\%$ も問題ありません。
- 有病率推定式では添字 $s$ が既に「スクリーニング段階」に使われているのに「層」に再利用されています。また $\sum_s(x_s+M_s)+R_{forced}$ の和がpositive/negativeの2監査層だけなのか、強制人手層を含むのか不明で、実装時に二重計上される余地があります。[PROTOCOL.md:302](C:\Users\youki\codes\tiab-screening-simulation\PROTOCOL.md:302)
- 「4モデル中2以上」の場合の「2/2のtie」は「2対2のtie」の誤記です。[PROTOCOL.md:273](C:\Users\youki\codes\tiab-screening-simulation\PROTOCOL.md:273)
- 出版年を入力しない誤りが「偽陽性方向にのみ働く」とする断定は成立しません。情報不足によりLLMがUnclearではなくExcludeを返す可能性があるため、偽陰性も理論上あり得ます。本文とD-12の両方を修正すべきです。[PROTOCOL.md:103](C:\Users\youki\codes\tiab-screening-simulation\PROTOCOL.md:103)、[DECISIONS.md:85](C:\Users\youki\codes\tiab-screening-simulation\DECISIONS.md:85)
- 比較戦略の「無作為抽出した適格1件＋非適格1件」は、適格性を知るために必要な探索作業を2件だけと計上するとoracle情報利用になります。取得手順と、その過程で確認した全件の作業量計上が必要です。[PROTOCOL.md:497](C:\Users\youki\codes\tiab-screening-simulation\PROTOCOL.md:497)
- D-01の「レビュー数の増加ではこの壁を破れない」は数学的には過剰表現です。十分大きな標本なら検出力は上がるため、「想定可能な69～132件では」に限定すべきです。[DECISIONS.md:12](C:\Users\youki\codes\tiab-screening-simulation\DECISIONS.md:12)

## 4. 修正優先順位

### v1.0前に修正必須

1. family単位の主要アウトカム集約規則と、Clopper–Pearson解析の $n$ を明示する。
2. nested CVの共同選択対象にLLM構成を明記し、8.3・10.2・10.3・D-17を一致させる。
3. 統計学的安全層の完全な手順、または再現可能な候補・選択アルゴリズムを事前規定する。
4. 研究者・所属・資金・COIを実値にし、バージョンをv1.0へ更新する。
5. 出版年欠如が偽陽性にのみ働くという断定を削除する。
6. ASReview初期陽性・陰性seedの取得手順と作業量計上を明記する。
7. 有病率推定式の層添字と強制人手層の加算範囲を明確化する。
8. 倫理章の「既公表文献のみ」という説明を、未公表レビューも扱う実態に合わせる。[PROTOCOL.md:682](C:\Users\youki\codes\tiab-screening-simulation\PROTOCOL.md:682)
9. READMEのv0.2、全TBD解決／TBD-01残置の表現を修正する。

### 登録後でもよい改善

- `review-family`、family、独立レビューの表記統一。
- 有病率推定監査と停止検証標本の名称分離。
- D-09の9.1参照修正、D-11へのD-17による更新注記。
- TBD.mdを「未確定事項一覧」から「TBD処理記録」へ改称または説明更新。
- 「旧候補」「旧v0.1」等の履歴説明をCHANGELOG／DECISIONSへ寄せる。
- futility基準の「点推定値またはCI上限のどちらかで中止」が意図どおりか再確認する。現規則はかなり積極的な中止規則ですが、数式上の矛盾ではありません。

総評としては、方法論的内容はかなりよく練られています。上位3項目、特にfamily集約規則を解消すれば、「v1.0として登録して恥ずかしくない」水準です。

