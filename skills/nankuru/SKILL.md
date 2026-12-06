---
name: nankuru
description: PowerPoint資料の作成・修正・見た目の検査をまとめて扱う入口。「/nankuru テストして」「このパワポ直して」「構成案からスライド作って」のように、スライド資料（PPTX）に関わる依頼を受けたら使う。検査は画像化したページをGemini Decisionに安く判定させ、疑わしい箇所だけ、エージェント自身が画像を見て判定する。
---

# nankuru

依頼を次の5つに振り分ける。迷ったら1問だけ聞く。

| 依頼の例 | 進め方 |
| --- | --- |
| 「準備して」「使えるようにして」「キーがない」 | [導入](../nankuru-setup/SKILL.md) |
| 「ルールを決めたい」「〇〇もチェックして」 | [ルール設定](../nankuru-rule/SKILL.md) |
| 「チェックして」「テストして」「重なりを見て」 | [検査](../nankuru-test/SKILL.md) |
| 「構成案から作って」「新しく資料を作って」 | [新規作成](../nankuru-make/SKILL.md) |
| 「ここを直して」「3枚目の表を変えて」 | 下の「修正する」 |

`NK` はこのファイルがあるディレクトリの絶対パスとする。CLIは `python3 "$NK/scripts/nankuru.py"`。環境が整っているかは `doctor` で確かめる。

## ユーザーはスマホで見ている

依頼者はCodexやClaudeのアプリから、スマホで操作していることが多い。ファイルを開いてもらう前提で話さない。

- 資料を作ったり直したりしたら、毎回 `render` で画像にして、会話に添付する。直したページだけで足りる。
- 全体を見せるときはPDF、数ページならPNG。添付できない環境では、出力したパスを伝える。

```sh
python3 "$NK/scripts/nankuru.py" render deck.pptx --pages 3,5 --format png --out nankuru-work/preview-0312
```

## 修正する

前の版を消さず、フォルダも散らかさない。作業はすべて `nankuru-work/` の中で行い、資料と同じ場所（ルート）には最新版と変更履歴だけを置く。

```text
資料のフォルダ/
├── deck.pptx                 最新版
├── 変更履歴.md               何をなぜ変えたか
├── img/                      資料で使う画像・動画（使い回す）
└── nankuru-work/
    ├── original/deck.pptx    最初の依頼の前の版
    └── 20261206-213000/
        ├── request.md        依頼内容
        └── deck.pptx         作業中の版
```

1. 依頼を受けたら、依頼文をそのまま記録して作業フォルダを作る。表示されたパスの資料だけを編集する。

   ```sh
   python3 "$NK/scripts/nankuru.py" work start deck.pptx --request "3枚目の表を2列にしてほしい"
   ```

2. 編集には `pptx` Skillを使う。新しい画像や動画は `img/` に置き、資料から参照する。
3. 直したページを `render` で画像にして送り、確認をもらう。承認済みのルールがあれば `check` も通す。
4. 確認が取れたら、最新版をルートに戻し、変更内容を一文で残す。

   ```sh
   python3 "$NK/scripts/nankuru.py" work finish nankuru-work/20261206-213000 --note "3枚目の表を2列にし、注釈を下に移した"
   ```

`finish` は作業中にルートの資料が書き換えられていると止まる。上書きせず、ユーザーにどちらを残すか聞く。
