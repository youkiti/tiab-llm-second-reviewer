# 確率出力型スクリーニングの実験実行系

モデルと標準化済みデータセットを引数に取り、タイトル・抄録を文献ごとに要求し、再生に使う出力値を保存する。要求・指示文・出力値の算出規則は [要求仕様](../docs/probability_output_spec.md) に固定されており、ここでは調整しない。コードとテストは英語、説明文書は日本語とする。

Python 3.11、numpy、requests、pytest を使用する。以下はリポジトリ直下から `cd experiments` した後の例（bash 表記）。PowerShell では各 Python 起動の前に `$env:PYTHONUTF8='1'` を設定する。API を呼ぶのは `run` と `probe` だけであり、テストは偽のセッションを使って通信せずに実行する。

```bash
PYTHONUTF8=1 python -m pytest tests -q -p no:cacheprovider
PYTHONUTF8=1 python -m tiab_exp.adapters.searchbench --bench-root /data/Cochrane-bench --review-list ../docs/searchbench_reviews.csv --chan-dir /data/Cochrane-bench/data/chen/processed --out ../simulation/results/datasets/searchbench --source-git-revision ba67423
PYTHONUTF8=1 python -m tiab_exp.adapters.chan_manual --input /data/manual_search.jsonl --out ../simulation/results/datasets/chan_manual
PYTHONUTF8=1 python -m tiab_exp.subset --dataset ../simulation/results/datasets/searchbench --name comparison30 --k 30
PYTHONUTF8=1 python -m tiab_exp.probe --dataset ../simulation/results/datasets/searchbench --model qwen3.8-27b --criteria long --subset comparison30 --n 40 --out ../simulation/results/probes/trial1 --env-file /secrets/api-keys.txt --max-cost 1
PYTHONUTF8=1 python -m tiab_exp.run --dataset ../simulation/results/datasets/searchbench --model jev-1.13.0 --criteria short,long --subset comparison30 --out ../simulation/results/experiments --env-file /secrets/api-keys.txt --max-cost 20 --max-error-retries 4
PYTHONUTF8=1 python -m tiab_exp.export --run ../simulation/results/experiments/searchbench/jev-1.13.0/direct/long --dataset ../simulation/results/datasets/searchbench --out ../simulation/results/scores/searchbench_jev_long.jsonl.gz
```

## データと固定サブセット

データ・基準本文・出力は git 管理外の `simulation/results/` 等に置く。パスはすべて引数で指定する。`dataset.json` は名前、形式版、変換元ファイルのパスと SHA-256、作成時刻、総数、基準の種類、生成した 2 ファイルの SHA-256 を持つ。元 checkout の revision は searchbench の `--source-git-revision` で記録できる。

`reviews.jsonl` はレビュー ID 順で、文献数、スクリーニング陽性数 `r_ta`、最終組み入れ数 `r_final`、基準の文章、欠けた基準の節、メタデータを持つ。文献が 0 件のレビューも残す。`records.jsonl.gz` は同じレビュー順、レビュー内は元データ順で、`id`、`review`、`title`、`abstract`、`has_title`、`has_abstract`、`label_ta`、`label` を持つ。`label_ta` は全文確認への進行、`label` は最終組み入れであり、`label=1` なら必ず `label_ta=1` である。読み込み時にハッシュ、重複 ID、件数、文字列と有無フラグ、ラベルを検証する。gzip の時刻は 0 に固定する。

searchbench は labels 順に RIS の ID を結合する。labels にだけある PMID はタイトルも抄録も空で残し、RIS にだけある PMID はエラーにする。CSV の件数と変換後の件数を照合する。短い基準は Chan の文章、長い基準は Objectives、Types of studies、Types of participants、Types of interventions の順で、空の節を省略して欠落を記録する。アウトカムの節、レビュー名、著者名、雑誌名を追加しない。Chan の大きなファイルは逐次読み込みし、対象レビューの基準だけ保持する。非空の出力先は同一の変換結果の場合だけ許し、既存ファイルを変更しない。

Chan manual では、レビュー内のファイル順の 0 始まり番号をキーにする。基準の文章がレビュー内で異なればエラーにする。

`subset` は既定で `r_final >= 1` のレビューを ID 順に並べ、master seed 20260719 の `SeedSequence` から、用途名 `review_subset` とサブセット名の CRC32 を spawn key とする専用乱数で非復元抽出する。層別しない。結果とデータハッシュを `subsets/<name>.json` に固定し、同じ設定での再実行では抽出し直さない。異なる設定で同名を使うとエラーになる。構成と合計件数を表示する。

`--subset` は `all`（文献が 1 件以上の全レビュー）、固定サブセット名、`file:<path>`（1 行に 1 レビュー ID）を受け取る。実行順は ID 昇順である。

## モデルと要求

`models.json` に登録名、バックエンド、固定 model ID、キーの環境変数名、同時実行数、提供者と量子化、必要なら単価を記す。既存バックエンドのモデル追加は登録だけでよい。`latest`、`preview`、先頭 `~` は禁止する。OpenRouter は primary 提供者が必須で、自動 fallback を無効にする。secondary は試走後に選んで登録する。

API キーは `--env-file` の `NAME=value`（引用符可）から読み、空白と指定の不可視文字を除去する。キー、要求ヘッダー、例外の本文を記録しない。エラー本文はキーを伏せてから 200 文字までとする。リダイレクトは追わず、POST の 2 つの固定 endpoint 以外は再試行しない。タイムアウトは接続 15 秒、読み取り 120 秒である。

指示文は既定で `v1.13`。`v1.12` は情報不足だけで除外しない旨の 1 行だけを取り除いたもの。抄録なしは `(no abstract)` に置き換え、タイトルなしは要求せず `not_sent` とする。範囲外の値を丸めない。OpenRouter の最初の英字を含む回答トークンとその位置の上位候補から仕様どおりに値を求める。

通信・API エラーは既定で最初の要求の後に最大 3 回（探索では `--max-error-retries 4`）、指数バックオフと jitter で再試行する。数値の Retry-After は最大 120 秒まで尊重する。読み取り不能は別カウンターで 1 回だけ再試行する。送信済みのレコードは停止後もこの分類を完了し、未送信は記録しない。

## 台帳、再開、停止

出力先は `<out>/<dataset>/<model>/<direct|primary|secondary>/<criteria>/`。`ledger.jsonl` に完了ごとに 1 行追記して flush し、`manifest.json` に設定同一性と invocation の開始・終了時刻、git revision、Python/requests 版、キーを除く CLI 設定、件数、停止理由を保存する。モデル直下の `events.jsonl` は停止・切り替え、`prompts.jsonl` はレビューと基準ごとの指示文全文・版・ハッシュを記録する。

| 状態 | 意味 | 次の invocation |
|---|---|---|
| `ok` | 有効な値あり | 再送しない |
| `no_output` | 1 回再試行後も読み取り不能 | 再送しない |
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

## 試走と再生ファイル

`probe` はタイトルのあるレコードをデータ順から、master seed 20260719 と用途名 `probe` の CRC32 による専用乱数で非復元抽出する。モデルによらず同じ標本となり、逐次実行する。`--provider` と `--quantization` で OpenRouter の試走先を指定できる。`<out>/<model>__<provider|direct>/probe.jsonl` と `summary.json` を作り、本実行台帳には書かない。非空の試走出力先は拒否するため、再試走には別の `--out` を使う。状態、試行回数、遅延、費用と 1,000 件換算、応答モデルと提供者、値の分布、0.3 以上の割合、平均入力トークンを表示する。`--compare-scores` は gzip JSONL の `id` と `p` で結合し、絶対差と 0.3 での 2×2 表（行が試走、列が比較先、順は陰性・陽性）を表示する。

`export` はレビューの全レコードに行がある場合だけ、データ順に `id`、`review`、`label`、`label_ta`、`p`、`has_abstract`、`status` を gzip JSONL に書く。一部しか行のないレビューはエラーとし、`--allow-partial` のときだけ名前を表示してレビュー全体を省く。行がすべてあれば `failed` も null のまま残す。付随する `.meta.json` はデータ・台帳のハッシュ、状態別件数、対象レビュー、モデルと要求設定、再試行回数の分布を持つ。再生側では、値なしと人手確認対象の扱いを別途保持する必要がある。
