# 確率出力型スクリーニングの実験実行系

モデルと標準化済みデータセットを引数に取り、タイトル・抄録を文献ごとに要求し、再生に使う出力値を保存する。要求・指示文・出力値の算出規則は [要求仕様](../docs/probability_output_spec.md) に固定されており、ここでは調整しない。コードとテストは英語、説明文書は日本語とする。

Python 3.11、numpy、requests、pytest を使用する。以下はリポジトリ直下から `cd experiments` した後の例（bash 表記）。PowerShell では各 Python 起動の前に `$env:PYTHONUTF8='1'` を設定する。API を呼ぶのは `run` と `probe` だけであり、テストは偽のセッションを使って通信せずに実行する。

```bash
PYTHONUTF8=1 python -m pytest tests -q -p no:cacheprovider
PYTHONUTF8=1 python -m tiab_exp.adapters.searchbench --bench-root /data/Cochrane-bench --review-list ../docs/searchbench_reviews.csv --chan-dir /data/Cochrane-bench/data/chen/processed --out ../simulation/results/datasets/searchbench --source-git-revision ba67423
PYTHONUTF8=1 python -m tiab_exp.adapters.chan_manual --input /data/manual_search.jsonl --out ../simulation/results/datasets/chan_manual
PYTHONUTF8=1 python -m tiab_exp.adapters.humanvotes --bench ../simulation/results/humanvotes/bench/vembye2025 --out ../simulation/results/datasets/humanvotes-vembye10
PYTHONUTF8=1 python -m tiab_exp.subset --dataset ../simulation/results/datasets/searchbench --name comparison30 --k 30
PYTHONUTF8=1 python -m tiab_exp.probe --dataset ../simulation/results/datasets/searchbench --model qwen3.8-27b --criteria long --subset comparison30 --n 40 --out ../simulation/results/probes/trial1 --env-file /secrets/api-keys.txt --max-cost 1
PYTHONUTF8=1 python -m tiab_exp.run --dataset ../simulation/results/datasets/searchbench --model jev-1.13.0 --criteria short,long --subset comparison30 --out ../simulation/results/experiments --env-file /secrets/api-keys.txt --max-cost 20 --max-error-retries 4
PYTHONUTF8=1 python -m tiab_exp.export --run ../simulation/results/experiments/searchbench/jev-1.13.0/direct/long --dataset ../simulation/results/datasets/searchbench --out ../simulation/results/scores/searchbench_jev_long.jsonl.gz
```

humanvotes アダプターは空でない採用基準のリストを持つレビューだけを変換する。`label_ta` の null は null のまま保存する。`label` は `label_final` であり、1 は最終組み入れ報告に対応する検索レコード、0 は対応しない検索レコードを意味し、全文評価で除外されたことを意味しない。`label_ta_nullable` を有効にして保存し、`label=1` でも `label_ta=1` とは限らない。判定者別の票はコピーしない。

## データと固定サブセット

データ・基準本文・出力は git 管理外の `simulation/results/` 等に置く。パスはすべて引数で指定する。`dataset.json` は名前、形式版、変換元ファイルのパスと SHA-256、作成時刻、総数、基準の種類、生成した 2 ファイルの SHA-256 を持つ。元 checkout の revision は searchbench の `--source-git-revision` で記録できる。

`reviews.jsonl` はレビュー ID 順で、文献数、スクリーニング陽性数 `r_ta`、最終組み入れ数 `r_final`、基準の文章、欠けた基準の節、メタデータを持つ。文献が 0 件のレビューも残す。`records.jsonl.gz` は同じレビュー順、レビュー内は元データ順で、`id`、`review`、`title`、`abstract`、`has_title`、`has_abstract`、`label_ta`、`label` を持つ。`label_ta` は全文確認への進行、`label` は最終組み入れであり、`label=1` なら必ず `label_ta=1` である。読み込み時にハッシュ、重複 ID、件数、文字列と有無フラグ、ラベルを検証する。gzip の時刻は 0 に固定する。

searchbench は labels 順に RIS の ID を結合する。labels にだけある PMID はタイトルも抄録も空で残し、RIS にだけある PMID はエラーにする。CSV の件数と変換後の件数を照合する。短い基準は Chan の文章、長い基準は Objectives、Types of studies、Types of participants、Types of interventions の順で、空の節を省略して欠落を記録する。アウトカムの節、レビュー名、著者名、雑誌名を追加しない。Chan の大きなファイルは逐次読み込みし、対象レビューの基準だけ保持する。非空の出力先は同一の変換結果の場合だけ許し、既存ファイルを変更しない。

Chan manual では、レビュー内のファイル順の 0 始まり番号をキーにする。基準の文章がレビュー内で異なればエラーにする。

`subset` は既定で `r_final >= 1` のレビューを ID 順に並べ、master seed 20260719 の `SeedSequence` から、用途名 `review_subset` とサブセット名の CRC32 を spawn key とする専用乱数で非復元抽出する。層別しない。結果とデータハッシュを `subsets/<name>.json` に固定し、同じ設定での再実行では抽出し直さない。異なる設定で同名を使うとエラーになる。構成と合計件数を表示する。

`--subset` は `all`（文献が 1 件以上の全レビュー）、固定サブセット名、`file:<path>`（1 行に 1 レビュー ID）を受け取る。実行順は ID 昇順である。

## モデルと要求

`models.json` に登録名、バックエンド、固定 model ID、キーの環境変数名、同時実行数、提供者と量子化、必要なら単価を記す。既存バックエンドのモデル追加は登録だけでよい。`latest`、`preview`、先頭 `~` は禁止する。OpenRouter は primary 提供者が必須で、自動 fallback を無効にする。secondary は試走後に選んで登録する。

API キーは `--env-file` の `NAME=value`（引用符可）から読み、空白と指定の不可視文字を除去する。キー、要求ヘッダー、例外の本文を記録しない。エラー本文はキーを伏せてから 200 文字までとする。リダイレクトは追わず、POST の 3 つの固定 endpoint 以外は再試行しない。タイムアウトは接続 15 秒、読み取り 120 秒である。

指示文は既定で `v1.13`。`v1.12` は情報不足だけで除外しない旨の 1 行だけを取り除いたもの。抄録なしは `(no abstract)` に置き換え、タイトルなしは要求せず `not_sent` とする。範囲外の値を丸めない。OpenRouter の最初の英字を含む回答トークンとその位置の上位候補から仕様どおりに値を求める。

通信・API エラーは既定で最初の要求の後に最大 3 回（探索では `--max-error-retries 4`）、指数バックオフと jitter で再試行する。数値の Retry-After は最大 120 秒まで尊重する。読み取り不能は別カウンターで 1 回だけ再試行する。送信済みのレコードは停止後もこの分類を完了し、未送信は記録しない。

### inference.sh の Decision 2.0

`inferencesh` バックエンドは `decision-2.0-lux-9b` と `decision-2.0-vega-27b` を登録し、`INFERENCE_API_KEY` を使う。app ID は `<namespace>/<name>@<version>` で版を固定し、`expected_model` は必須とする。完了応答のモデル名が一致しない場合（欠落も含む）は値を保存せず fatal（終了コード 4）で停止する。Vega は 2026-10-08 時点で HTTP 503 のため実行できず、`expected_model` は初回完了まで未検証である。

POST で作ったタスクを 0.5 秒間隔で GET し、POST 開始から 300 秒を期限とする。status 10 が完了、11 が失敗、12 が取消で、9（アップロード中）も待機を続ける。期限超過は通信エラーとして再試行する。終端状態を確認できずに待機を打ち切ったタスクは、再試行の前にベストエフォートで取消を要求する。`max_length_exceeded` は再試行せず `no_output` として記録し、再開時も再送しない。それ以外は既存のエラー・読み取り不能の再試行規則を使う。

費用は GPU 秒単位で課金され、タスク応答には報告されない。登録単価を 0 にしているため台帳の費用は構造上 0 となり、`--max-cost` では支出を制限できない。支出は別途 `GET /billing/balance` で確認する。

## 台帳、再開、停止

出力先は `<out>/<dataset>/<model>/<direct|primary|secondary>/<criteria>/`。`ledger.jsonl` に完了ごとに 1 行追記して flush し、`manifest.json` に設定同一性と invocation の開始・終了時刻、git revision、Python/requests 版、キーを除く CLI 設定、件数、停止理由を保存する。モデル直下の `events.jsonl` は停止・切り替え、`prompts.jsonl` はレビューと基準ごとの指示文全文・版・ハッシュを記録する。

| 状態 | 意味 | 次の invocation |
|---|---|---|
| `ok` | 有効な値あり | 再送しない |
| `no_output` | 1 回再試行後も読み取り不能、または入力長超過 | 再送しない |
| `failed` | 通信・API エラー等 | 再送する |
| `not_sent` | タイトルなし | 再送しない |

`p` は `ok` 以外では必ず null。失敗を陰性や `no_output` に変えない。ラベルは要求台帳に書かない。読み込みはキーごとの最終行を採用する。途中の不正行はエラー、改行のない壊れた末尾だけは通知して除く。再開時はこの未完成部分だけを切り落としてから追記する。データ、モデル、提供者、量子化、基準、指示文版、台帳版の不一致や、既存行の指示文ハッシュ不一致は送信前に拒否する。

同一レビューの基準を指定順に続けて実行し、その後に次のレビューへ進む。各レビューと基準の組の中だけ並列に処理する。連続失敗を完了順に数え、他の状態でリセットする。既定 10 件で停止する。primary で secondary が設定済みなら切り替えを記録し、別ディレクトリで最初のレビューからやり直す。以降の invocation は secondary を使い、primary に戻らない。認証・残高・権限エラーと指定のモデル／reasoning エラーは fatal とし、切り替えない。停止時に未送信のレコードは台帳に書かない。

費用は同じモデルの全提供者・全基準の既存台帳の全行を含める（失敗後の再送分も費用に含む）。各応答の報告値を優先し、なければトークン数と登録単価で推定する。再試行の応答分も行の `cost` に合算し、`cost_breakdown` に reported／estimated 別に残す。一部でも不明なら `cost_source=unknown`、既知部分の額は保存する。20 応答で費用不明なら上限を保証できない旨を表示して停止する。並列処理中の要求は完了させるため上限を超える余地がある。

| 終了コード | 意味 |
|---|---|
| 0 | 要求した全レコードが終端状態 |
| 1 | 検証拒否／予期しない例外 |
| 2 | failed または未処理が残る／Ctrl+C |
| 3 | 連続失敗によりモデルを停止 |
| 4 | fatal |
| 5 | 費用超過または費用不明 |

進捗と最終照合はレビュー × 基準ごとに表示し、最後の許容エラー再試行で得られた `ok` 件数も表示する。

## 修正データへの完了出力の引き継ぎ

`carry` は再変換したデータセット用の実行ディレクトリを作り、要求がバイト単位で同一となる完了行だけを引き継ぐ。タイトル復旧などでデータハッシュが変わった場合に、入力が変わらない文献への有料要求を繰り返さずに済む。通信や API キーの読み込みは行わない。

```bash
PYTHONUTF8=1 python -m tiab_exp.carry --from-run ../simulation/results/experiments/searchbench/jev-1.13.0/direct/long --from-dataset ../simulation/results/datasets/searchbench --to-dataset ../simulation/results/datasets/searchbench_corrected --out ../simulation/results/experiments --model jev-1.13.0
```

`--from-run` は基準1種類のディレクトリを指定する。`--registry` は省略時に `experiments/models.json` を使う。新しい出力先は `<out>/<新データ名>/<旧モデル登録名>/<旧slot>/<旧criteria>/`。旧 manifest のデータ名・ファイルハッシュが `--from-dataset` と一致すること、末尾のモデル名・slot・criteria が登録と identity に整合することを確認する。新 identity は旧指示文版と同じ設定で `run.identity` から作り、データ名・ファイルハッシュ以外（model ID、backend、提供者と量子化、criteria、指示文版、台帳版）の差を拒否する。同名データと非空の出力先も、書き込み前に拒否する。

旧台帳はキーごとの最終行を使い、新データにも同じレビューのキーがあり、`title`・`abstract`・`has_title`・`has_abstract` がすべて同一で、新データの基準から作った指示文 SHA-256 が行の `instruction_sha256` と一致する場合に限って引き継ぐ。状態は `ok`・`no_output`、または新データでもタイトルのない `not_sent` に限る。`failed` は引き継がない。ラベルは要求に含まれないため変更を許し、引き継いだ文献のラベル変更数を `labels_changed` に数える。

除外理由は `absent_in_new`、`text_changed`、`instruction_changed`、`failed_status`、`not_sent_now_has_title` の順に最初の一致だけを数える。タイトルが復旧した `not_sent` は先に `text_changed` に該当する。`new_records` は新データのうち旧台帳にキーがない文献数である。`old_rows`・`carried`・各除外理由・`labels_changed`・`new_records` を1項目1行で表示する。

新ディレクトリの `ledger.jsonl` は新データ順に書き、旧行の全フィールド（`cost` を含む）を保持し、旧台帳ファイルの SHA-256 を `carried_from` に付ける。`manifest.json` は新 `identity`、空の `invocations`、引き継ぎ履歴 `carried` を持つ。履歴には旧実行パス・旧台帳 SHA-256・両データ名とファイルハッシュ・件数・UTC 時刻・checkout の git revision を記録する。secondary ではモデル直下の `events.jsonl` に `target=secondary` と `carried` 注記のある switch を1回だけ追記し、後続実行も secondary を使えるようにする。direct・primary ではイベントを書かない。

`prompts.jsonl` はコピーしない。後続の `run` が実行対象レビューの指示文を書き、未引き継ぎ分だけを処理する。引き継いだ行の費用も `run` の累積費用に含まれるため、`--max-cost` はその額を含めて設定する。完了後は新データを指定して `export` できる。

## 試走と再生ファイル

`probe` はタイトルのあるレコードをデータ順から、master seed 20260719 と用途名 `probe` の CRC32 による専用乱数で非復元抽出する。モデルによらず同じ標本となり、逐次実行する。`--provider` と `--quantization` で OpenRouter の試走先を指定できる。`<out>/<model>__<provider|direct>/probe.jsonl` と `summary.json` を作り、本実行台帳には書かない。非空の試走出力先は拒否するため、再試走には別の `--out` を使う。状態、試行回数、遅延、費用と 1,000 件換算、応答モデルと提供者、値の分布、0.3 以上の割合、平均入力トークンを表示する。`--compare-scores` は gzip JSONL の `id` と `p` で結合し、絶対差と 0.3 での 2×2 表（行が試走、列が比較先、順は陰性・陽性）を表示する。

`export` はレビューの全レコードに行がある場合だけ、データ順に `id`、`review`、`label`、`label_ta`、`p`、`has_abstract`、`status` を gzip JSONL に書く。一部しか行のないレビューはエラーとし、`--allow-partial` のときだけ名前を表示してレビュー全体を省く。行がすべてあれば `failed` も null のまま残す。付随する `.meta.json` はデータ・台帳のハッシュ、状態別件数、対象レビュー、モデルと要求設定、再試行回数の分布を持つ。再生側では、値なしと人手確認対象の扱いを別途保持する必要がある。

## 保存済みスコアの対応比較

`contrast` は同じ文献集合への2つの出力をレビュー単位で比較する。numpy と scipy を使い、外部 API は呼ばない。差の向きはすべて **B − A**、比は **B / A**。推定値と区間だけを出し、検定・p 値・採否の判定は出さない。区間が 0 を含むことを「差がない」「同等」とは解釈しない。

```bash
PYTHONUTF8=1 python -m tiab_exp.contrast --a /data/short.jsonl.gz --b /data/long.jsonl.gz --label-a short --label-b long --out /data/contrast --threshold 0.3 --master-seed 20260719
```

`--a` と `--b` は `export` 形式の gzip JSONL。各行の必須キーは、非空文字列の `id`・`review`・`status`、整数 0/1 の `label`・`label_ta`、真偽値の `has_abstract`、null または有限な [0,1] の数値の `p`。ID の重複と `label > label_ta` を拒否し、不正行にはファイル名と行番号を示す。有効出力の判定は `p` が null でないことによる。共通レビューでは ID 集合と `label`・`label_ta`・`has_abstract` が一致する必要がある。片方だけのレビューは manifest に列挙し、比較から除く。`--label-a`・`--label-b` は manifest に保存する表示名で、表の接尾辞は常に `a`・`b` とする。`--out` は新規作成または空ディレクトリに限る。

`--threshold` の既定値は 0.3（[0,1]）。判定を以下の3通りで出し、それぞれ `final`（`label`：最終組み入れ）と `ta`（`label_ta`：スクリーニング陽性）を正解として採点する。

| `view` | positive（人手確認対象）の条件 | 対象文献 |
|---|---|---|
| `model` | `p >= threshold` | 有効出力のある文献のみ。値なしは陰性にしない |
| `forced_no_output` | `p >= threshold` または値なし | 全文献 |
| `forced_all` | 上記または抄録なし | 全文献 |

`model` の単独成績は各ファイルの有効出力を用いる。対応比較用の成績・差・summary の全指標は **両方に有効出力がある文献** にそろえる。追加除外件数を `paired_lost_a/b` に記録する。ほかの view では両者は同じ対象となる。AUC は判定の強制変更をせず、該当集合内の有効出力だけの順位から計算し、同点を半分の一致として扱う。

層は `all`、`r_final<20`、`r_final>=20` の順。`r_final` は除外前の全レコードの最終組み入れ数である。任意の `--groups FILE` はヘッダー `review,group` の CSV で、比較する全レビューに非空の group を1つずつ指定する（欠落・重複はエラー）。比較対象に現れる group の文字列昇順で `group:<値>` 層を追加する。レビュー順は ID 昇順。

感度差の95%区間はレビュー単位の対応ブートストラップ（2,000回、2.5/97.5パーセンタイル）。`--master-seed`（既定 20260719）と `SeedSequence(master_seed, spawn_key=(zlib.crc32(b"contrast"),))` から専用乱数を作る。上記の層順で各層に `rng.integers(count, size=(2000, count))` を1回だけ呼び、全 view × target と A/B で再利用する。空層の行列は形状 (2000, 0) となり、乱数を消費しない。評価可能なレビューを含まない再標本は、その統計量の区間計算から除く。

### `per_review.csv` の全列

1行は review × view × target。下表の `_a/b` は `_a` と `_b` の2列を表す。

| 列 | 意味 |
|---|---|
| `review`, `view`, `target`, `group` | レビュー ID、判定方法、正解の種類、指定 group（未指定なら空欄） |
| `n_records`, `r_final`, `r_ta` | 除外前の総文献数、最終組み入れ数、スクリーニング陽性数 |
| `n_a/b`, `r_a/b` | 各ファイルの view 内文献数と、そのうち正解が陽性の数 |
| `tp_a/b`, `fn_a/b` | 正解陽性を positive とした数、見落とした数（`r - tp`） |
| `sensitivity_a/b` | `tp / r` |
| `positives_a/b`, `positive_share_a/b` | positive 判定数と `positives / n` |
| `y95_a/b` | 感度が 0.95 以上なら 1、未満なら 0 |
| `paired_n_a/b`, `paired_r_a/b`, `paired_tp_a/b`, `paired_fn_a/b` | 対応比較用集合で同じ定義の文献数、正解陽性数、捕捉数、見落とし数 |
| `paired_sensitivity_a/b`, `paired_positives_a/b`, `paired_positive_share_a/b`, `paired_y95_a/b` | 対応比較用集合での感度、positive 数・割合、95%達成指標 |
| `excluded_a/b` | そのファイルの view から除いた文献数（`model` では値なしの数） |
| `paired_lost_a/b` | 各ファイルの view から対応比較用集合への追加除外数（`n - paired_n`） |
| `auc_a/b`, `auc_ta_a/b` | ファイル単独の有効出力による final、ta の AUC（全 view で共通） |
| `paired_auc_a/b`, `paired_auc_ta_a/b` | 対応比較用集合の有効出力による final、ta の AUC |
| `sensitivity_diff`, `positive_share_diff`, `fn_diff`, `positives_diff` | 対応比較用成績の B − A |
| `kappa`, `discordant`, `paired_n` | 対応比較用集合での Cohen の κ、不一致文献数、文献数 |

### `summary.csv`・`summary.md` の全列

1行は stratum × view × target。以下はすべて対応比較用集合での集計である。Markdown は層ごとに同じ列を表示し（`stratum` は見出し）、小数は3桁、件数は整数で示す。標準出力には `all` 層の Markdown 表だけを表示する。

| 列 | 意味 |
|---|---|
| `stratum`, `view`, `target` | 層、判定方法、正解の種類 |
| `n_reviews`, `n_evaluable` | レビュー数、感度が定義できるレビュー数（対応集合なので A/B 共通） |
| `pooled_sensitivity_a/b`, `pooled_sensitivity_diff` | `sum(tp) / sum(r)` とその差 |
| `mean_sensitivity_a/b`, `mean_sensitivity_diff` | 感度が定義できるレビューの等重み平均とその差 |
| `pooled_sensitivity_diff_low`, `pooled_sensitivity_diff_high` | 束ねた感度差の95%区間下端・上端 |
| `mean_sensitivity_diff_low`, `mean_sensitivity_diff_high` | 平均感度差の95%区間下端・上端 |
| `pi95_a/b`, `pi95_lower_a/b` | 評価可能レビュー中の95%達成割合と片側95% Clopper–Pearson 下限（成功 k、評価可能 n に対し `beta.ppf(0.05, k, n-k+1)`、n > 0 かつ k = 0 なら 0） |
| `flips_a95_below_b`, `flips_b95_below_a` | A は95%以上・B は未達のレビュー数、その逆の数 |
| `fn_a/b`, `fn_diff` | 見落とした文献数の合計とその差 |
| `pooled_positive_share_a/b`, `pooled_positive_share_ratio`, `pooled_positive_share_diff` | `sum(positives) / sum(n)`、その比・差 |
| `mean_positive_share_a/b`, `mean_positive_share_ratio`, `mean_positive_share_diff` | 文献が1件以上あるレビューの positive 割合の等重み平均、その比・差 |
| `positives_a/b` | positive 判定数の合計 |
| `median_auc_a/b`, `median_auc_diff` | final AUC の定義可能なレビュー間中央値、両側で定義可能なレビューごとの AUC 差の中央値（target=ta 行も final AUC） |
| `pooled_kappa`, `median_kappa` | 層内全文献の2×2表による κ、定義可能なレビューごとの κ の中央値 |

### 未定義値と manifest

未定義の数値は CSV・Markdown とも **空欄**。`r = 0` の感度と `y95`、`n = 0` の positive 割合、どちらかのクラスがない AUC、分母が 0 の κ、評価可能レビューがない π95 とその下限・感度平均・区間、A の割合が 0 の B/A 比などを 0・1・`nan` で補わない。差も片側が未定義なら空欄。空集合の件数合計は定義された 0 として表示する。

`manifest.json` は `inputs.a/b`（および groups 指定時の `inputs.groups`）に `path`・`sha256`、`label_a/b`、`threshold`、`master_seed`、比較レビュー数 `n_reviews`、片側だけのレビュー一覧 `reviews_only_a/b`、入力全体の値なし文献数 `no_output_a/b`、比較レビュー内の値なし文献数 `compared_no_output_a/b`、この checkout の `git_revision`、`versions`（`numpy`・`scipy`・`Python`）を記録する。


## 判定者別の票を持つ公開データ（humanvotes）

判定者別の票を持つ4ソースを独立したベンチマークに変換する。モデル実行や調整は行わない。`experiments/` で次を実行する。`--source` は `all`、`mortensen2017`、`vallamchetla2025`、`haq2026`、`vembye2025` のいずれか。保存先は引数で指定する。

```bash
PYTHONUTF8=1 python -m tiab_exp.humanvotes.fetch --source all --out ../simulation/results/humanvotes/raw
PYTHONUTF8=1 python -m tiab_exp.humanvotes.build --source all --raw ../simulation/results/humanvotes/raw --out ../simulation/results/humanvotes/bench
```

`sources.json` は引用、DOI、公開元、固定リビジョン、ライセンス、分野、判定者の種類、判定段階、注意点と各ファイルの URL・SHA-256・バイト数を持つ。fetch は HTTPS の許可ホストへの GET を使い、リダイレクトを許容する。既存ファイルのハッシュが一致すれば再取得しない。取得中は `.part` に保存し、ハッシュとサイズの一致後だけ確定する。失敗は最大4回まで再試行し、未取得分は再実行で取得できる。build は読み込む全ファイルの存在とハッシュを先に検証し、不整合があるソースは出力せず、残りを試して終了コード1を返す。派生出力は上書きでき、raw は変更しない。

出力はソース ID ごとのディレクトリに置く。

- `reviews.jsonl`: `review_id`、`title`、`criteria`（Vembye の 10 レビュー以外は null）、`n_records`、`n_records_with_votes`、`n_raters`、`n_label_ta_pos`、`n_label_final_pos`、`n_label_reference_pos`。ラベル全体が不明なら陽性数も null。
- `records.jsonl.gz`: `review_id`、`record_id`、`title`、`abstract`、`doi`、`pmid`、`source_row`（元 CSV の0始まりの行番号）。存在しないフィールド・空セルは null。ID はレビュー内で一意とする。
- `votes.jsonl.gz`: 文献・判定者・段階ごとの長形式。`review_id`、`record_id`、`rater_id`、`stage`（`title` / `title_abstract`）、`decision`、`undetermined_reason`、`condition`（`unassisted` / `ai_summary` / `crowd_questions`）、真偽値の `flags`、元の回答セルを持つ `raw`、`source_file`。判定者 ID はソース内の元識別子のソート順に `r001` から割り当て、元の個人識別子は出力しない。
- `labels.jsonl.gz`: 各文献1行。`review_id`、`record_id`、`label_ta`、`label_final`、`label_reference`（各 0 / 1 / null）、ラベルに使用したセルの `raw`。
- `benchmark.json`: `format`、ファイル一覧を除く `source`、実際に読んだ `raw_files` のパスとハッシュ、作成時刻 `created`、行数 `counts`、4データファイルのハッシュ `files`、ソース別の `audit`。

`decision` は `include`、`exclude`、null。null の理由は `no_answer`（未回答）、`unparsed`（解釈不能）、Mortensen の `incomplete`（陽性回答はあるが未回答・解釈不能が残る）。欠損・読み取り不能を陰性にしない。CSV は UTF-8 BOM 対応で読み、デコードできない場合だけ cp1252 を使い、監査に記録する。レビュー順、元の文献順、判定者順と gzip の時刻を固定し、同一入力の4データファイルはバイト単位で再現する。

Mortensen は医療4レビューの PubMed 部分集合で、検索結果全体ではない。票は元のレビュー著者ではなくクラウド作業者の適格性質問への回答である。著者が記録した include/exclude ではなく、ここで作業者別に導出する。Yes/CantTell は陽性、No は陰性。Appendicitis の Question2 と ProtonBeam の Question4 は整数10以上または NoInfo を陽性、1〜9を陰性とし、0・負数・未知の文字列は解釈不能とする。いずれかが陰性なら除外、全問陽性なら組み入れ、それ以外は理由付き null。honeypot と著者の除外作業者は削除せずフラグに残す。同じ作業者・文献の重複は先頭だけを採用する。ラベルは通常の結果の Relevant が TA、Lvl2 の Relevant が最終段階で、回答のない文献は両方 null。同一文献内で Relevant が一定でない場合はそのファイル由来のラベルだけを null とし、異なる生値をソートして `|` で結んだ値を raw に残し、ファイル別の件数と最大20例を `conflicting_relevant` に記録するが、両ファイルの文献集合が異なる場合はエラー。レコードにない回答は件数・例を監査し、票には含めない。監査は回答・重複・孤立回答・作業者・honeypot・判定・解釈不能セル・ラベル・final_without_ta を集計する。票数分布は票のある文献について honeypot を除いて数える（残り0票も含む）。リポジトリにライセンスの記載はない。

Vallamchetla は医療の1レビュー。A1/B1 は LLM 生成 PICOS 要約を見ており、タイトル・抄録だけなのは A2/B2。B1/B2 は経験が多い群としてフラグを付ける。PICOS 要約本文は出力しない。専門家の参照判定が全文後の組み入れかは未確認のため、Gold_std dataset は reference のみに格納し、TA・final は全件 null。監査に判定者別集計、参照陽性数、参照判定の欠損・解釈不能、空抄録・空 DOI・重複タイトル数を記録する。ライセンスは非商用の CC BY-NC 4.0。

Haq は医療以外のクラウドリスク管理のレビュー。著者2人の票はタイトル段階だけで、抄録段階は verdict のみ。抄録本文は存在せず null。元 README は不一致タイトルを個別に再検討したと記載しているため、保存された票が初回判定とは限らない。TA ラベルは全文評価へ進んだこと、final は最終組み入れを表す。タイトル除外・タイトル Relevant で抄録なし・タイトル Relevant かつ抄録ありで抄録除外は、それぞれ後続段階のセルがすべて空の場合のみ両方0とする。タイトル Relevant かつ抄録ありで抄録 Relevant は TA=1 で全文 Included/Excluded を final=1/0、全文判定が空なら final=null とする（全文ありのセルは Yes または空を許容）。未知の文字列やそれ以外の段階の組み合わせは両方 null として例と件数を監査する。監査には7状態の件数、判定者別集計、両者の非 null 票の不一致、title_vote_final 集計、陽性数、空 DOI 数も含める。リポジトリにライセンスの記載はない。

Vembye は Campbell と NIPH の25レビューの RIS と EPPI-Reviewer の full coding report HTML を読み、U1 と ItemId で結合する。判定者別の票は報告書の列の役割から再構成し、include のみなら組み入れ、exclude のみなら除外、両方なら conflicting、uncertain のみなら uncertain として null にする。tag のみの記入は票にしない。RIS の所属ファイルからタイトル・抄録段階の label_ta を導出し、include と exclude の重複や other のみは null、other との重複は include/exclude で決める。label_final と criteria は niph_who_qes_chronic_pain、campbell_adult_child_ratio、campbell_asylum、campbell_class_size、campbell_class_size_special_edu、campbell_foster_adoptive、campbell_inclusion、campbell_outreach、campbell_service_learning、campbell_voluntary の10レビューに付与する。2026-10-08 にレビュー論文の PDF から整理したもので、作成記録は [experiments/tiab_exp/humanvotes/curation/README.md](tiab_exp/humanvotes/curation/README.md) にある。label_final=1 は最終組み入れ報告に対応する検索レコード、0 は対応しない検索レコードを意味し、全文で評価して除外したことを意味しない。これは不明値を null にする原則の意図的な例外である。raw.final_basis は目視で確定した対応だけなら human、未確認の DOI・正規化題名の完全一致だけなら exact_unreviewed、両方なら both、対応なしなら not_linked とし、raw.final_reports に対応する報告 ID を記録する。対応の多くは目視未確認であり、label_ta との一致は要求せず監査に組み合わせを記録する。他のレビューの label_final・criteria は null、final_basis も null、final_reports は空リストのままとし、label_reference は全件 null とする。criteria は field・heading・text を元の順序と本文のまま保存する。reviews.jsonl には criteria_source（PDF 名・SHA-256・整理日・人による確認）、final_inclusion_source（PDF 名・SHA-256・整理日）、n_included_reports（組み入れ報告数）も追加し、対象外なら null にする。報告の状態別件数、対応したレコードの根拠別件数、複数対応、基準の項目と文字数も監査する。I/E/D/S flag はライブラリ内の状態として raw に残すだけで、ラベルや除外条件に使わない。RIS にない報告書行の票は出力せず、報告書にない文献は票なしで残す。重複、矛盾、結合漏れ、未解析セル、判定者数、二人の確定票と不一致などをレビュー別に監査する。判定者名は全レビュー共通で匿名化し、自由記述の注記は出力せず、complete・has_note・also_uncertain のフラグだけを残す。HTML と RIS は UTF-8 BOM 対応で読み、必要時のみ cp1252 にフォールバックして記録する。source_row はレビュー内の RIS レコードの通算0始まり位置である。reviews.jsonl には group、author_status、author_status_reason も保存し、著者が解析に使わなかったレビューも除去しない。独立した二重スクリーニングでないレビューやエビデンス・ギャップマップを含むため、利用時はこれらのフィールドと監査結果を確認する。


### ヒトの判定精度の記述集計

作成済みベンチマークから、最終組み入れを参照基準としてレビュー別・判定者別に集計する。モデル出力・調整・閾値は使わない。入力3ファイル（`reviews.jsonl`、`labels.jsonl.gz`、`votes.jsonl.gz`）のハッシュを `benchmark.json` と照合し、不一致なら何も書き込む前に実行を停止する。

```bash
PYTHONUTF8=1 python -m tiab_exp.humanvotes.accuracy --bench ../simulation/results/humanvotes/bench/vembye2025 --out ../simulation/results/humanvotes/accuracy --markdown
Rscript tiab_exp/humanvotes/re_summary.R ../simulation/results/humanvotes/accuracy/rules.csv ../simulation/results/humanvotes/accuracy/re_summary.csv campbell_voluntary
```

対象は `n_label_final_pos` が null でないレビュー。`--reviews a,b,c` でさらに限定でき、未知の ID や対象なしはエラーになる。参照基準 `label_final` が null の文献は感度・特異度の分母から除き、別に数える。決定票は `include` / `exclude` の票で、null の票は決定票に含めず別に数える。欠測を除外判定や 0 にしない。対象レビューの票は `title_abstract` に限り、別段階の票や文献・判定者・段階の重複はエラーとする。

Python の出力は `raters.csv`（レビュー×判定者の票数・欠測・感度と特異度の件数）、`rules.csv`（レビュー×集合×規則の件数）、`coverage.csv`（最終ラベル・対応根拠・TA ラベル・決定票数 k・include 票数 i の組合せ別件数）、`summary.json`（入力の来歴、対象、総件数、CSV のハッシュ）の4ファイル。coverage は全レコードを含み、null は空欄、k・i は 3 以上を `3+` とする。判定者名・元の回答セル・文献本文は出力しない。

`two_votes` は決定票がちょうど2票の文献で、`or` は1票以上の include、`and` は2票とも include。`single` は実際の2人から無作為に1人を残す場合の期待値で、行は文献数ではなく票の件数（各文献2票）である。`any_votes` は1票以上ある文献で、`any` は1票以上、`all` は全決定票が include。`ta_label` は TA ラベルのある文献のみで `label_ta == 1` を選ぶ。`all_records` は TA ラベル欠測も含む全レコードを分母にし、`label_ta == 1` だけを選ぶ限界値であり、精度ではない。最終ラベル欠測は各集合でも別に数える。

`--markdown` は組み入れ文献の票数別内訳、規則別成績、レビュー間の平均・中央値・範囲と pooled 値、判定者別成績を表示し、分母0は `-` とする。R はレビューごとの変量切片を持つ二項正規モデルで要約し、全レビューと指定 ID を除いた集合を出力する。`re_avg` の区間にはレビュー間分散の不確実性が含まれないため、`re` とその区間を読む。`single` の2票は文献内で独立ではないため区間は狭すぎ、約10レビューでは区間が広い。Rscript は成功時にも 0 以外の終了コードを返すことがあるので、成否は出力ファイルで判定する。

最終組み入れはヒトが抄録段階で通した文献から決まるので、ヒト 2 人の OR に有利である。票が初回の独立判定かどうかは分からない。2 票そろうレコードはレビューの一部で、その成績を全レコードに広げない。`label_final` 0 は「組み入れ報告に対応づかなかった」という意味である。

### ヒトの票とモデル出力の組合せ集計

保存済みスコアと同じレビュー・全文献を対象に、ヒトの票とモデル判定を組み合わせる。入力のハッシュ、文献集合、最終・TA ラベルを照合し、不一致や最終ラベルの null は出力前にエラーとする。モデル判定は既定の閾値 0.3 以上を陽性とし、status が ok でない出力なしも陽性（ヒトに送る）とする。`--threshold`、`--bootstrap`（既定2000回）、`--master-seed`（既定20260719）を指定できる。

```bash
PYTHONUTF8=1 python -m tiab_exp.humanvotes.combine --bench ../simulation/results/humanvotes/bench/vembye2025 --scores jev=/data/jev.jsonl.gz --scores qwen=/data/qwen.jsonl.gz --out ../simulation/results/humanvotes/combine --markdown
```

`two_votes` は決定票がちょうど2票、`all_records` は全文献である。`two_votes_ta_pass` と `all_records_ta_pass` はそれぞれから `label_final == 1` かつ `label_ta != 1`（0または null）の文献を除く。`human_single` と `single_or_*` は各文献2票の件数であり、実際の2人から無作為に1人を残す場合の期待値を表す。複数モデルでは陽性判定の和集合 `any` も集計する。

`rules.csv` はレビュー×集合×規則の件数、`ta_recall.csv` は TA 陽性中のモデル陽性数と TA 欠測数、`basis.csv` は最終陽性の対応根拠別件数、`status.csv` はレビュー×モデルの `status_<値>` 別件数・陽性数・出力なし数である。`paired.csv` はヒト2人の OR とヒト1人＋モデルの pooled 感度差・選択割合比およびレビュー単位の対応 bootstrap 95%区間を保存する。分母0の反復は指標ごとに除外して件数を記録し、未定義値は空欄とする。`summary.json` は入力・スコアのハッシュとメタデータ、設定、集合別文献数、CSV のハッシュを保存する。`--markdown` は集計表だけを表示し、文献本文・判定者名・文献単位の行は出力しない。

`--corrections` を指定すると、監査訂正を重ねた4版の表も出力する。これらは計画の後に追加した表であり、計画どおりの解析と分けて報告する。`rules_versions.csv` は版ごとのヒトとモデルの組合せ集計、`paired_versions.csv` は版ごとの対応比較、`changes_versions.csv` は版・レビューごとの文献数、最終陽性数、TA 陽性・欠測数、決定票が2票の文献数とその最終陽性数を保存する。`plan` 版は計画どおりの `rules.csv` と `paired.csv` に一致する。

```bash
PYTHONUTF8=1 python -m tiab_exp.humanvotes.combine --bench ../simulation/results/humanvotes/bench/vembye2025 --scores jev=/data/jev.jsonl.gz --scores qwen=/data/qwen.jsonl.gz --out ../simulation/results/humanvotes/combine_audit --corrections tiab_exp/humanvotes/vembye_audit_corrections.json --markdown
```

### 監査の結果を重ねた集計（計画の後に足した表）

最終組み入れの対応づけの監査（`tiab_exp/humanvotes/curation/audit_odd62/REPORT.md`）の結果を、ベンチを書き換えずに重ねて集計する。`docs/experiment_plan_humanvotes.md` の表ではなく、結果を見た後に足した集計として、分けて報告する。

```bash
PYTHONUTF8=1 python -m tiab_exp.humanvotes.audit_overlay --bench ../simulation/results/humanvotes/bench/vembye2025 --out ../simulation/results/humanvotes/accuracy_audit --markdown
```

訂正の内容は `tiab_exp/humanvotes/vembye_audit_corrections.json` にある。入力のハッシュと、訂正がベンチと合っていること（対応が実在すること）を確かめてから書き出す。合わなければ何も書かずに止まる。出力先をベンチの中にはできない。

版は 4 つ。`plan` は何も変えない版で、`rules_versions.csv` の `plan` の行は上の `rules.csv` と一致する。`set_aside_pass` は、campbell_voluntary の `uncertainTA.ris` だけにあるレコードを抄録段階の通過とし、同じレビューの保留のみの票を include として数える。`links_strict` は、レビューが引用した文献そのものではないレコード（別の記事、同じ研究の別の版）との対応を外し、対応が残らないレコードを `label_final` 0 にする。同じ文献かどうか不明の対応は外さない。`set_aside_pass+links_strict` は両方。

出力は `rules_versions.csv`（版ごとのレコード単位の件数。列は `rules.csv` と同じ）、`report_rules.csv`（版ごとの報告単位の件数）、`report_links.csv`（報告とレコードの対応ごとの、抄録段階の判定と票数）、`summary.json`。報告単位では、対応づいたレコードのどれかが規則を満たせば、その報告を拾えたと数える。同じ文献の重複レコードの片方だけが除外されていても、見落としにならない。重複レコードは判定者の組が違うことがあるので、報告単位に `single` の規則は無い。検索レコードに対応づかなかった報告は、どの版でも対象に入らない。
