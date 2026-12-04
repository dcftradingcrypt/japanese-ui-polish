# 日本語UI仕上げ · Japanese UI Polish

**内容と機能を保ちながら、日本語のWebサイト・LP・アプリ画面を仕上げる。**

Codex / Claude Code向けのスキルです。実際の画面を見て、伝わる言葉、自然な改行、情報の強弱、操作の分かりやすさを整えます。修正前後の料金・リンク・フォームも確認します。

[English](README.en.md) · [スキル本体](skills/japanese-ui-polish/SKILL.md) · [検証](https://github.com/dcftradingcrypt/japanese-ui-polish/actions/workflows/checks.yml)

## いちばん簡単：AIに貼って任せる

**T3で、改善したいサイトのプロジェクトのスレッドを開き、次をそのまま送ってください。** 導入コマンドの実行もAIに任せます。

```text
この手順に従って「日本語UI仕上げ」を今開いているプロジェクトに導入し、そのまま画面の診断・修正・確認まで進めて。
https://github.com/dcftradingcrypt/japanese-ui-polish/blob/main/AI_START.md
料金・実績・ブランド・機能を保ち、PCとスマホで確認して。
```

AIが必要ファイルの取得、導入先の選択、スキルの読み込みを行い、同じスレッドで作業を続けるための[案内](AI_START.md)を用意しています。ファイル編集・コマンド実行ができるAIが対象です。

この案内では、指定がなければ**今のプロジェクトだけ**に導入します。共通で使いたい場合は「全プロジェクト共通で使えるように導入して」と添えてください。「導入だけ」「診断だけ」と指定することもできます。

導入後は「日本語UI仕上げを使って、このページを改善して」と依頼できます。対象ページが複数ある場合だけ、ファイル名や開発用URLを添えます。

## 自分でインストールする場合

Python 3.10以上と、スキルを使えるCodexまたはClaude Codeを用意します。日常の利用にnpmや追加のPythonパッケージは不要です。

このリポジトリをダウンロードして解凍し、そのフォルダで実行します。Gitがある場合は次の2行で取得できます。

```sh
git clone https://github.com/dcftradingcrypt/japanese-ui-polish.git
cd japanese-ui-polish
```

**Windows / Codex**

```powershell
py install.py codex
```

**Windows / Claude Code**

```powershell
py install.py claude
```

両方に入れるなら `py install.py both`。macOS / Linuxでは `py` を `python3` に替えます。

次に、対象プロジェクトを開いたAIへ頼みます。以下はシェルのコマンドではなく、AIへのメッセージです。

**Codex**

```text
$japanese-ui-polish このページを仕上げて。ブランド、料金、実績、機能を保ち、スマホでも確認して。修正前後の違いを見せて。
```

**Claude Code**

```text
/japanese-ui-polish このページを仕上げて。ブランド、料金、実績、機能を保ち、スマホでも確認して。修正前後の違いを見せて。
```

対象が複数ある場合は、ページのファイル名や開発用URLも指定してください。「診断だけ」と頼めば、編集せず問題点と具体案を返します。

## 何ができる？

| 機能 | すること |
|---|---|
| 目的に合うデザイン | サービス、利用者、既存ブランドから方針を選ぶ。色・角丸・太字を一律に禁止しない |
| 日本語の仕上げ | 見出し、改行、文字量、行間、数字と単位を実画面で確認する |
| 表示からの診断 | HTMLにCSSが直書きされているかに依存せず、表示済みの位置とスタイルを調べる |
| 内容の保持 | 料金・実績・口コミは勝手に削らない。残す文言を指定して前後比較できる |
| リンク・フォーム比較 | 消えたリンク先、送信先、必須項目などの変化を確認候補として出す |
| 確認範囲の明示 | 読み込み途中、走査上限、iframe等の対象外を「確認済み」にしない |

スキルを読んだAIが、対象プロジェクトの確認・修正を行います。付属スクリプトだけを実行した場合は、診断と比較を行うだけです。

## 元の問題をどう直したか

| 問題 | この版の対応 |
|---|---|
| 根拠を見つけられない実績や口コミを削除してしまう | 現状を保ち、確認事項として報告する。指定文言の消失も比較する |
| 外部CSSやTailwindを読み取れず誤判定する | ブラウザ上の表示位置と計算済みスタイルを使う |
| `1.2`・`1.2em`・`120%`の扱いが異なる | ソースの数字を行間とみなす処理を廃止する。実際の表示値を使う |
| 角丸等の重複計上を含む「合計点」を品質と誤認する | 合計点を廃止し、場所と観測値を示す |
| 色・装飾を減らすだけで、別のテンプレートへ寄る | 目的、ブランド、情報の強弱から方針を選ぶ |
| 文字調整だけのつもりで生成写真まで入る | 画像生成は依頼・合意に含まれる場合に限る |
| 修正後に料金やリンクが失われても気付けない | 保護文言と表示構造を前後比較し、主要操作も実際に確認する |
| 導入先が分かりにくく、更新時に旧版を失う | 1コマンドで配置する。更新前の内容は探索対象外へバックアップする |

## T3で使う

手動で導入する場合は、T3のスレッドで使用しているAIに合わせて `codex` または `claude` を選びます。手動コマンドを `--project` なしで実行すると、そのWindowsユーザーの全プロジェクトで使う場所へ配置します。冒頭の「AIに貼って任せる」手順では、指定がなければプロジェクト限定で導入します。

| AI | 配置先 |
|---|---|
| Codex | ユーザーフォルダ内の `.agents/skills/japanese-ui-polish/` |
| Claude Code | ユーザーフォルダ内の `.claude/skills/japanese-ui-polish/` |

プロジェクトを一つに限定したい場合は、実在するプロジェクトフォルダを指定します。

```powershell
py install.py both --project "C:\path\to\project"
```

この場合は指定フォルダ内の `.agents/skills/` と `.claude/skills/` へ配置します。T3本体の設定や、既存の `AGENTS.md` / `CLAUDE.md` は書き換えません。T3や各AIの版・設定によって一覧への反映方法が異なる場合は、インストーラが表示したフォルダ内の `SKILL.md` のパスをAIへ渡して読み込ませてください。

公式の配置仕様：[Codex](https://learn.chatgpt.com/docs/build-skills) / [Claude Code](https://code.claude.com/docs/en/skills)。

## 更新・元に戻す

新版をダウンロードし、同じインストールコマンドを実行します。同じ内容なら何も変更しません。

更新時の旧版は `.agents/skill-backups/` または `.claude/skill-backups/` に日時付きで残します。スキル一覧へ旧版が重複登録されない配置です。戻したいときは、現在の `japanese-ui-polish` を別の場所へ保管してから、バックアップを `skills/japanese-ui-polish` へ戻します。

保存先だけ見たい場合：

```powershell
py install.py both --dry-run
```

## スクリプトを直接使う

### 表示を診断する

自分の制作中ページをブラウザで開き、開発者ツールのConsoleで [inspect-page.js](skills/japanese-ui-polish/scripts/inspect-page.js) の内容を実行します。結果には、横はみ出し、切れた短文、ラベル不足、小さいボタン、不自然かもしれない末尾行の場所と観測値が含まれます。

指摘には人やAIの判断が必要です。意図的な改行や装飾を、数だけで消しません。

### 前後の記録を比較する

```sh
python3 skills/japanese-ui-polish/scripts/compare-snapshots.py before.json after.json --protect protected.json
```

`protected.json` の例：

```json
["月額3,980円（税込）", "満足度98%", "初月は日割り"]
```

記録の保存方法や出力の意味は、[表示診断と比較の使い方](skills/japanese-ui-polish/references/browser-checks.md)を参照してください。

## 安全性と範囲

- 診断スクリプトはページを変更せず、通信・Cookie取得・ブラウザ保存情報取得を行いません。入力欄や編集可能領域の値も収集しません。
- 比較スクリプトは二つのJSONを読み、標準出力へ結果を返します。
- インストーラはこのスキルの配置とバックアップだけを行います。ネットワーク通信、認証情報取得、設定ファイル変更はありません。
- 記録にはページの文章とリンク先が入ります。ユーザーの実ページの記録を、公開用のテスト資料へ混ぜないでください。

自動診断は、見た目の良さ、実績の真偽、AI生成の有無、WCAG準拠、全操作の正常性を保証しません。コントラスト、重なり、iframe / shadow DOM、キーボード操作、送信処理などは、スキルの手順に従って別に確認します。

## 開発・検証

通常の利用には不要です。変更を加える場合の検証手順です。

```sh
python3 -m pip install -r requirements-dev.txt
python3 -m playwright install --with-deps chromium
python3 -m unittest discover -s tests -v
node tests/inspect-page-logic.cjs
```

ブラウザテストはlocalhostの合成ページだけを使い、診断中の通信、DOMと入力値の不変、CSSの所在と行間単位の同値性、入力値の除外、改行、ラベル、はみ出し、内容消失を確認します。ブラウザがないときは、成功扱いでスキップしません。CIの実行結果は[Actions](https://github.com/dcftradingcrypt/japanese-ui-polish/actions)で確認できます。

## ライセンス・出典

新規作成したコードは[MIT](LICENSE)、スキルと説明資料は[CC BY 4.0](LICENSE-DOCS)です。着想元の `ai-ppoi-keshi` と `unslop`、今回の変更点は[出典](skills/japanese-ui-polish/references/credits.md)に記載しています。元のスクリプトは同梱していません。
