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
mkdir -p nankuru-work
uv run demo/make_slides.py                      # demo/library.pptx を作る
./nankuru approve demo/rules.md
./nankuru check demo/library.pptx demo/rules.md --decision-model gemini-decision-1 --detail gemini > nankuru-work/report.json
uv run --no-project --with pymupdf python3 demo/flash_only.py demo/library.pptx demo/rules.md > nankuru-work/flash-only.json
```

紹介動画は `video/` のRemotionで作っています。`cd demo/video && npm ci && npm run render` で `out/nankuru-intro.mp4` に書き出します。数字は上のJSONから写したもので、レンダリング時にAPIは呼びません。


## Decision 2 の一次判定を評価する

[正解表](truth.json)は資料の設計に沿ってページごとに違反IDを列挙しています。記載のないIDは合格です。独立した第三者による採点は行っていません。元の8枚に次の3枚を加えました。

- 9枚目の表には Check と未入力の会場名があり、ページ番号もありません。
- 10枚目は棒グラフです。9ポイントの注記にある API は許容します。
- 11枚目は9ポイントの注記に未入力の会場名があります。

[Decision 2 の記録](decision2.json)は LibreOffice で変換した11枚、3ルール、1回分です。画像パスと重複するルール本文を省きました。合格確率が閾値未満なら要目視として集計します。0.70、0.80、0.90 のいずれも違反7件をすべて拾い、誤検出は0件でした。再現率・適合率はともに100%、見逃し率は0%、要目視は7/33項目（21.2%）、5/11ページ（45.5%）です。この標本では閾値の優劣を判断できません。

次の集計はオフラインで動きます。単価は試算用の仮定です。実際の契約単価に合わせて変更してください。

```sh
python3 demo/evaluate.py demo/decision2.json --thresholds 0.70 0.80 0.90 --usd-per-million 0.10
python3 demo/evaluate.py demo/report.json
```

入力15,037トークン、HTTP試行11回、再試行0回で、仮に100万入力トークンあたり0.10ドルなら一次判定は0.0015037ドルです。再試行込みの推計では失敗した各試行も成功時の平均入力と同額と仮定します。請求額は応答だけでは確定できません。二次判定の費用や、前回中断した実行分は含みません。試行数が不明な旧記録や、Geminiの二次判定と試行数が混在する記録では再試行込みの推計は null です。

再測定には Gemini API キーが必要です。要目視ありの終了コードは3です。

```sh
mkdir -p nankuru-work
uv run demo/make_slides.py --extended
./nankuru approve demo/rules.md
./nankuru check demo/extended.pptx demo/rules.md --decision-model gemini-decision-2 --auto-pass 0.80 --workers 2 --rpm 60 --resume nankuru-work/cache > nankuru-work/d2.json
python3 demo/evaluate.py nankuru-work/d2.json --usd-per-million 0.10
```

同じ保存先を指定すると、ページ番号、描画後のPNG、ルール、判定経路、モデル、閾値が一致する完了ページを再利用します。新しく測定するときは保存先を変えるか `--resume` を外してください。保存先にはルール本文や判定根拠が残るため、信頼できる専用フォルダを使ってください。未完了ページは一次判定からやり直します。`usage` は再利用分を含む全ページ、`usage_this_run` は今回の新規分です。

並列数は既定1、最大8です。`--rpm` は一次判定と Gemini 詳細判定を合わせたHTTP送信の開始間隔を制御します。OpenCode CLI 内部の通信は対象外です。HTTP 429、5xx、タイムアウトは最大2回再試行し、Retry-After が120秒を超える場合は停止します。
