# 図書館の資料で試す、スライドの表記チェック

[紹介動画を開く（MP4）](video/out/pstack-pptx-demo.mp4) · [8枚のPowerPointを生成するスクリプト](make_slides.py) · [承認ルール](rules.md) · [Geminiの判定記録](report.json)

架空の市立図書館の運営会議資料です。外部の資料や、リポジトリ外への持ち出しを避けるべきテスト資料は使用していません。

## 実際に何が見つかったか

Gemini Decision 1に各ページの画像と3つのルールを送り、疑わしい項目だけをGemini Flashで再検査しました。**8枚 × 3ルールの24判定は、合格16・違反3・要目視5**でした。これはこの資料での一度の実行結果で、精度指標ではありません。

| ページ | 何を比較したか | 実際の判定 |
| --- | --- | --- |
| 2 | 「予約の流れを **Check** する」「窓口の案内を **Update** する」 | 一般語を不必要に英語にした表記として違反 |
| 3 | 「**QRコード**」「**API**」 | 専門用語は許容するため、表記ルールに合格 |
| 4 | 2枚目と同じ内容を「**確認**する」「**更新**する」に書き換え | 表記ルールに合格 |
| 5 | 右下にページ番号がない | ページ番号ルールに違反 |
| 6 | 「開催場所：**［会場名を入力］**」 | 未入力文言のルールに違反 |

残りの要目視5件は、3・4・6・7・8枚目のページ番号です。「**全ページで**右下に番号が見える」と聞いたため、モデルは番号が見えても他のページまでは断定しませんでした。次に試すなら「**このページの**右下にページ番号の数字が見える」と書きます。この改善案での再判定はしていません。

## 資料を再生成する

次のコマンドはリポジトリのルートから実行します。資料の文字列は `make_slides.py` にあります。日本語が豆腐文字になるのを防ぐため、このデモではmacOSのヒラギノで文字を画像化し、元の文字列も図形名とノートに保持しています。生成にはmacOSが必要です。

```sh
uv run demo/make_slides.py
```

動画用のPNGが手元にない場合は、空の出力先に書き出します。変換にはPowerPoint for MacまたはLibreOfficeが必要です。

```sh
uv run --no-project --with pymupdf -- ./pptx_convert.sh \
  demo/library.pptx demo/video/public/slides png 120
```

動画だけを作る場合、Googleに再送する必要はありません。`report.json` は実演時の記録として残しています。再検査するときは送信先とルールを確認し、レポートを別名で保存してください。必須違反を検出したときの終了コード `1` は通信失敗ではありません。

```sh
mkdir -p .pptx-review
uv run --no-project python skills/pstack-pptx/scripts/review.py approve demo/rules.md
uv run --no-project --with pymupdf -- ./pstack-pptx-test \
  demo/library.pptx demo/rules.md > .pptx-review/library-new-report.json
```

## 動画だけを再編集する

`video/src/Film.jsx` がRemotionの映像、`video/tools/gen_voice.sh` が日本語ナレーションの原稿です。8枚のPNGと同梱音声があれば、APIキーなしで再レンダリングできます。

```sh
cd demo/video
npm ci
npm run render
```

出力先は `out/pstack-pptx-demo.mp4` です。音声を変更した場合だけ、macOSで `bash tools/gen_voice.sh` を実行してからレンダリングしてください。
