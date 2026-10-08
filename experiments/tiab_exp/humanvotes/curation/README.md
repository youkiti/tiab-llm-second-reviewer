# Vembye の 10 レビューに付けた「最終組み入れ」と「適格基準」の作成記録（2026-10-08）

`vembye_final_inclusion.json` と `vembye_criteria.json` を、どう作ったかの記録。このフォルダのスクリプトは、作成時に実行したものをそのまま置いた（作業フォルダの絶対パスを含むものがある）。ベンチのビルドはこのフォルダを読まない。読むのは上の 2 つの JSON だけ。

Vembye の公開データには、タイトル・抄録段階の判定しか無い。全文段階を経た最終組み入れと、スクリーニングに使う適格基準は、元のレビュー論文の PDF から起こした。Issue #48 の作業 3 にあたる。

## 対象

著者が解析した 21 レビューのうち 10 レビュー。

| 扱い | レビュー |
|---|---|
| 入れた（10） | NIPH の WHO QES chronic pain、Campbell の adult child ratio・asylum・class size・class size special edu・foster adoptive・inclusion・outreach・service learning・voluntary |
| 外した | development training（PDF の組み入れ一覧が 38 件で、本文の述べる 51 研究と合わない）、deployment（組み入れ 185 報告のうち 162 が検索レコードに見つからない）、school reviews（2 本のレビューを 1 つのスクリーニングで処理。研究責任者の判断で除外） |
| PDF が無い・計画書だけ | NIPH の 4 件（ノルウェー語の報告書。未入手）、group-based・sport・friends・testing frequency（引用がプロトコル） |

レビュー論文の PDF は、Vembye のリポジトリ（revision `321aad0`）に同梱のものと、BMC Geriatrics の 1 本。取得元と SHA-256 は `review_pdfs_manifest.json`。

## 最終組み入れ（`inclusion/`）

1. `get_review_pdfs.py`：PDF を取得（Vembye 同梱分は git の blob ハッシュで照合）。
2. `split_review_pdfs.py`：`pdftotext -layout` で、最大 40 ページかつ約 16 万字ごとのテキストに分割（36 個）。
3. `workflow_extract_included_studies.js`：Sonnet が断片ごとに組み入れ・除外の文献を書き出し（36 体）、レビューごとに 1 つの一覧にまとめた（13 体）。本文の述べる組み入れ件数との食い違いは、合わせずに報告させた。
4. `match_included.py`：一覧を検索レコードに照合。DOI の一致と、正規化した題名の完全一致だけを確定扱いにし、前方一致と類似は要確認にした。コードレビュー（`/code-review`）の指摘を反映済み。
5. `confirm_page.html`＋`build_review_items.py`：確認ページ。研究責任者が要確認の 25 報告を目視した（確定 21、該当なし 4）。判定は `human_decisions.json`。
6. `compile_links.py`・`export_for_repo.py`：判定と完全一致分をまとめて `vembye_final_inclusion.json` を書き出した。

結果：10 レビューの 506 報告のうち、目視で確定 21、完全一致（未確認）432、該当なし 4、対応するレコードなし 49。対応づいた検索レコードは 519（同じ文献の重複レコードを含む）。

各報告の `status`：

- `human_link`：研究責任者が候補を見て確定した。
- `exact_unreviewed`：DOI か題名の完全一致。**誰も見ていない。**
- `human_none`：研究責任者が「候補は該当しない」と判定した。
- `no_candidate`：近い題名のレコードが無い。データベース検索以外で見つかった研究の可能性がある。

限界：

- Sonnet が書き出した組み入れ一覧そのものは、PDF の原文と突き合わせていない（件数が本文と合うことだけ確認した）。
- 検索レコードに著者と年が無いので、同じ題名の別文献は区別できない。class size では 34 レコードが複数の報告から参照されている（ビルドの監査 `records_linked_by_several_reports`）。
- 対応づいたレコードのうち 36 は抄録段階の RIS で「除外」、31 は「保留・不明」の側にあった（voluntary が 45）。確認ページのこのタブ（62 報告）は未判定。
- 最終組み入れは、ヒトが抄録段階で通した文献の中から決まる。ヒト 2 人がどちらも落とした文献は、ここでは陽性になりえない。

目視に使った確認ページ（`confirm_page.html`・`build_review_items.py`）の、後から分かった不具合。ここに置いたのは目視に使った時点の版で、直していない。

- 候補の抄録を 1,800 字で切って表示していた。「抄録を全部表示」でも続きは出ない。要確認の 25 報告の候補のうち 5 件がこの長さを超えていた（例：レコード `38732277` は 2,535 字）。目視の 25 件は、切れた抄録を見て判定したものを含む。
- メモ欄に書きかけた文章は、候補の選択を切り替えるか抄録を展開すると消えた。保存された 25 件のメモはすべて空で、書いたメモが失われたかどうかは分からない。

## 適格基準（`criteria/`）

1. `make_text.py`：PDF を読み順のテキストにする（`pdftotext`、ページごとに目印の行）。
2. `workflow_extract_eligibility_criteria.js`：Sonnet が、目的と適格基準の各項目の場所を行番号で指定した（10 体）。`slice_spans.py` がその行をそのまま切り出す。文章の書き写しや言い換えはしていない。続けて Opus が、場所・始まり・終わり・飛ばした行を確認した（10 体）。
3. `reorder_fix.py`：2 段組の PDF で段落の順が入れ替わっていた 5 項目について、Opus が指摘した読み順に並べ直した。
4. `confirm_page.html`＋`build_page_items.py`：確認ページ。研究責任者が 56 項目すべてを目視して OK にした。判定は `human_decisions.json`。
5. `compile_criteria.py`：OK の項目だけを `vembye_criteria.json` に書き出した。

項目は、目的、研究の種類、参加者、介入、アウトカム、設定・その他。「比較」「除外基準」の独立した節は、10 レビューのどれにも無かった。BMC の 1 本は節に分かれておらず、目的・研究の種類・適格基準の表の 3 項目。

知っておくこと：

- 行単位の切り出しなので、見出しが本文と同じ行にある場合は文章の頭や末尾に残っている。
- 確認ページに表示した Opus のまとめと「見つからなかった項目」の理由は、PDF の文章ではないので、ベンチに入れていない。
- class size の PDF はテキストに読めない文字があるが、切り出した基準の文章には含まれていない。
