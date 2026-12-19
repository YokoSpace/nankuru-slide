# 実演の記録：図書館資料8枚

架空の市立図書館の会議資料8枚を、同じルールで2通りに検査した記録です。ここでの通常モデルはGemini Flash（`gemini-3.8-flash`）です。普段の使い方では、疑わしい項目はClaude CodeやCodexのモデルが見ます。数字はすべて、下のファイルにある実際のAPIの応答から取っています。

| ファイル | 中身 |
| --- | --- |
| [rules.md](rules.md) | 承認した3つのルール |
| [report.json](report.json) | nankuruの検査結果。24項目の確率、Flashの判定、使ったトークン数 |
| [flash-only.json](flash-only.json) | 比較用に、全ページをFlashだけで判定した結果 |
| [cost.json](cost.json) | 上の2つから計算した費用。単価の出典つき |
| [report-v1.json](report-v1.json) | ルールの書き方を直す前の検査結果 |

## 資料に仕込んだもの

| ページ | 仕込んだ内容 | ねらい |
| --- | --- | --- |
| 2 | 「予約の流れを **Check** する」「窓口の案内を **Update** する」 | 不要な英語として違反にしたい |
| 3 | 「**QRコード**で貸出」「予約システムと貸出端末は **API** で連携」 | 専門用語なので合格にしたい |
| 4 | 2枚目を「確認する」「更新する」に直した版 | 合格にしたい |
| 5 | 右下のページ番号を消した | 違反にしたい |
| 6 | 「開催場所：**［会場名を入力］**」 | 入力忘れとして違反にしたい |

結果は、ねらいどおりでした。違反は2・5・6枚目の3件で、要目視は0件です。Flashだけで判定した場合も、同じ3件を違反としました。

## 費用の内訳

この実測の一次判定にはGemini Decision 1を使いました。単価は100万トークンあたり、Decisionの入力 $0.10、Flashの入力 $0.75、Flashの出力 $3.75 です（[Googleの料金表](https://aistudio.google.com/docs/pricing)、2026年12月31日までの有料枠）。

| | Flashだけで全ページ | nankuru |
| --- | ---: | ---: |
| Decision | — | 8回、入力 11,264 |
| Flash | 8回、入力 10,448、出力 3,677 | 4回、入力 4,989、出力 1,223 |
| 費用 | $0.0216 | $0.0095（56%減） |

Flashに回ったのは、1枚目と2枚目の未入力文言（どちらも合格）、2・5・6枚目の違反の5項目です。確率が0.73〜0.78の合格がいくつかFlashに回っているので、しきい値を下げればさらに減らせる可能性があります。ただし、見逃しが増えないかは確かめていません。

比較用の判定では、初回の実行でFlashが壊れたJSONを返して止まり、もう一度実行しました。表の数字は2回目のものです。Decisionの応答は数値なので、文章の解析で失敗することはありません。nankuruでも、Flashに回った項目では同じ失敗が起こりえます。その場合は終了コード `2` で止まります。

## ルールの書き方で費用が変わる

最初は、ページ番号のルールを「表紙を含む**全ページで**、右下にページ番号の数字が見える」と書きました。nankuruは1回に1ページの画像しか送らないので、Decisionは全ページについて自信を持てず、8枚すべてがFlashに回りました。Flashも番号が見えたページを「他のページは分からない」として要目視にしました（[report-v1.json](report-v1.json)）。

「**このスライドの**右下に、ページ番号の数字が見える」に直すと、Flashに回るページは4枚になり、要目視は0件になりました。ルールは1枚の画像の中で判定できる文にしてください。

## 再現する

リポジトリのルートで実行します。資料の生成にはmacOSのヒラギノフォントを使います。

```sh
uv run demo/make_slides.py                      # demo/library.pptx を作る
./nankuru approve demo/rules.md
./nankuru check demo/library.pptx demo/rules.md > nankuru-work/report.json
uv run --no-project --with pymupdf python3 demo/flash_only.py demo/library.pptx demo/rules.md > nankuru-work/flash-only.json
```

紹介動画は `video/` のRemotionで作っています。`cd demo/video && npm ci && npm run render` で `out/nankuru-intro.mp4` に書き出します。数字は上のJSONから写したもので、レンダリング時にAPIは呼びません。
