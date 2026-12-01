# 表示の診断と修正前後の比較

## 目次

1. 画面から診断する
2. 修正前後を比べる
3. 出力を読む
4. 手作業で確認すること
5. 測定の限界と一次資料

## 1. 画面から診断する

対象プロジェクトの画面を、普段の開発用ブラウザで開く。フォント、必要なデータ、主要な画像の読み込みが落ち着いてから実行する。同じ画面幅・高さと同じデータ状態で記録する。

AIがブラウザツールを使える場合は、そのツールが許す方法で `scripts/inspect-page.js` の中身をページ上で評価し、返ったオブジェクトをJSONで保存する。任意のJavaScript評価が禁止されたツールでは実行せず、画面や要素情報を読む正式な機能を使う。

手動の場合は、開発者ツールのConsoleへ `inspect-page.js` の中身を貼り付けて実行する。表と結果オブジェクトが出る。ChromeのConsoleでは、その直後に次を入力すると直前の結果をJSONとしてコピーできる。

    copy(JSON.stringify($_, null, 2))

コピー内容を `before.json` として保存する。修正後、同じ画面で取り直して `after.json` に保存する。PCとスマホは別々のペアとして扱う。表示文言とリンク先を含む記録なので、公開用資料とは別に対象プロジェクト内で扱う。

スクリプトは、入力値、Cookie、ブラウザ保存情報を読まない。ページを書き換えず、クリックや外部送信もしない。通常のページ自身の通信は制御しない。

## 2. 修正前後を比べる

Python 3で、追加パッケージなしに実行する。

    python scripts/compare-snapshots.py before.json after.json

保護する文言は、記録の `snapshot.text` に含まれる形でJSON配列にする。

    ["月額3,980円（税込）", "満足度98%", "初月は日割り"]

この内容を `protected.json` として保存し、次を実行する。

    python scripts/compare-snapshots.py before.json after.json --protect protected.json

JSON出力が必要なら末尾に `--json` を付ける。Windowsで `python` が使えず `py` がある場合は、先頭だけ `py` に置き換える。

文字列の残存確認は、意味全体が正しいことの証明ではない。同じ金額が別の箇所に残っている場合、単位や否定の変更、表示位置の変更は目で確かめる。必要な条件を含む文全体を保護対象に選ぶ。

## 3. 出力を読む

### inspect-page.js

- `page.path`：パス、クエリー、ハッシュを含む表示経路。
- `page.viewport`：取得時の幅と高さ。
- `findings`：場所、観測値、確認内容。総合点やAI生成確率は出さない。
- `coverage`：読み込み状態、走査数、上限到達、対象外の領域。
- `snapshot`：表示文章、表示リンク先、表示中のネイティブフォーム構造。編集可能領域の中身は除く。

`issue` は、ページ全体に横はみ出しがあるなどの観測結果。修正方法や意図まで断定しない。`review` は、短い末尾行、小さいボタン、入力ラベルなどを人やAIが目視確認する候補。

### compare-snapshots.py

- `comparable: false`：経路、画面寸法、形式をそろえて取り直す。
- `protected_text.missing`：修正前にあった指定文言が、修正後に見つからない。
- `protected_text.baseline_missing`：修正前にもなく、保存できたか確認できない。
- `review`：リンク先、フォーム、金額・割合の差分。正当な変更も含む。
- `coverage.partial: true`：収集上限、読み込み途中などがあり、比較範囲は一部。

終了コード0は比較結果を出せたという意味。画面全体や機能が合格したという意味ではない。入力不正や比較条件不一致は終了コード2。

## 4. 手作業で確認すること

- スマホの主要ボタン、フォーカス、エラー、戻る、再試行など、変更に関係する操作。
- 価格・単位・期間・条件・注意書きが一緒に理解できるか。
- 写真やグラデーション上の文字、重なったレイヤー、固定ヘッダーの下に隠れた内容。
- iframe、shadow DOM、canvas、独自実装の入力部品、意図的な省略や折り返し。
- リンク先が同じ集合でも、個々のボタンの行き先や表示名が正しいか。

## 5. 測定の限界と一次資料

ブラウザの計算済みスタイルを使うため、外部CSSや生成済みTailwindも同じ表示として扱える。元ソースにある色名・クラス名の数から見た目を推測しない。画面に描画されていない状態や、スクリプトの対象外領域は確認済みにしない。

小さいボタンは周辺の間隔を含めて見る。24px未満という寸法だけでWCAG違反と断定しない。コントラストはこのスクリプトで自動計算せず、背景を含めて別に確認する。

- 計算済みスタイル：https://developer.mozilla.org/en-US/docs/Web/API/Window/getComputedStyle
- 文字のコントラストと例外：https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html
- 操作対象の寸法、間隔、例外：https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html
- Codexのスキル：https://learn.chatgpt.com/docs/build-skills
- Claude Codeのスキル：https://code.claude.com/docs/en/skills
