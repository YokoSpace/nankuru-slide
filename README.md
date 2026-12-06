# nankuru-slide

AIが作ったスライドの「見た目チェック」を、Yes/Noだけ答える判定専用AIに任せて安くするツールです。Claude CodeやCodexなどのAIエージェント向けのSkill `nankuru` と、単体で動くCLI `./nankuru` があります。

[![nankuruの流れ。24項目をGemini Decisionで判定し、疑わしい5件だけをGemini Flashに回す](docs/hero.png)](demo/video/out/nankuru-intro.mp4)

[72秒の紹介動画（MP4）](demo/video/out/nankuru-intro.mp4)

## なぜ判定専用AIなのか

文字のはみ出し、要素の重なり、入力し忘れた仮の文言、不要な英語。こうした問題は、スライドを画像にしないと見つかりません。画像を読めるAI（Gemini Flashなど）に全ページを見せる方法が一般的ですが、問題のないページにも毎回講評を書かせることになります。下の実測では、Flashだけで検査した費用の64%が出力トークンでした。

[Gemini Decision 1](https://aistudio.google.com/docs/decisions-api)は、「この画像はルールを満たすか」という質問に確率だけを返します。文章を書かないので出力トークンは0です。入力の単価もFlashの7.5分の1です。

nankuruは次の順に検査します。

1. PPTXを手元でページごとの画像にする。元のファイルは外部に送らない
2. 各ページの画像と全ルールをDecisionに送り、ルールごとの確率を受け取る
3. 確率が0.80未満のルールだけ、同じページの画像をFlashに送り、位置・根拠・修正案を書かせる

## 実測：費用56%減、見つけた違反は同じ

架空の図書館資料8枚を、3つのルールで検査しました。全ページをFlashで見た場合と比べています。

| | Flashだけで全ページ | nankuru |
| --- | ---: | ---: |
| Flashの呼び出し | 8回 | 4回 |
| Decisionの入力トークン | — | 11,264 |
| Flashの入力トークン | 10,448 | 4,989 |
| Flashの出力トークン | 3,677 | 1,223 |
| 費用 | $0.0216 | $0.0095 |
| 見つけた違反 | 3件 | 同じ3件 |

[![費用の比較。Flashだけなら$0.0216、nankuruなら$0.0095](docs/result.png)](demo/README.md)

24項目のうち19項目はDecisionだけで合格が決まり、Flashに回ったのは5項目でした。違反は2枚目の不要な英語（`Check`、`Update`）、5枚目のページ番号の抜け、6枚目の「［会場名を入力］」です。3枚目の `QRコード` と `API` は、専門用語として合格しています。

1回だけの実測で、料金は2026年12月時点の有料枠の単価です。問題のないページが多い資料ほど、Flashに回る項目は減ります。逆に、ルールを「全ページで〜」のように1枚の画像では判定できない書き方にすると、全ページがFlashに回ります。最初の試行では実際にそうなりました。詳細と生データは[実演の記録](demo/README.md)にあります。

## 使い方

AIエージェントに頼むときは、`/nankuru` に続けて普通に話しかけます。

```text
/nankuru この資料をテストして
/nankuru 3枚目の表を2列に直して
/nankuru このメモからスライドを作って
```

用途ごとのコマンドもあります。

| コマンド | すること |
| --- | --- |
| `/nankuru-setup` | 環境を確認し、APIキーの設定を案内する |
| `/nankuru-test` | ルールをユーザーと決め、承認したルールで検査する |
| `/nankuru-make` | 構成案から、HTMLの試作を経てPPTXを作る。進み具合を `Proceeding.html` に図で表示する |

エージェントは、ルールを勝手に決めません。ユーザーの希望とAIの提案を分けて見せ、承認された版だけで検査します。ルールを書き換えたら、承認し直すまで検査は動きません。

修正を頼むと、前の版を `nankuru-work/` に残してから作業し、直したページを画像にしてチャットに送ります。スマホから操作していても確認できます。

```text
資料のフォルダ/
├── deck.pptx               最新版
├── 変更履歴.md             何をなぜ変えたか
├── img/                    資料で使う画像・動画
└── nankuru-work/
    ├── original/           最初の依頼の前の版
    └── 20261206-213000/    依頼ごとの作業フォルダ（request.md と作業中の版）
```

## 導入

[日本語の導入手順](skills/nankuru/references/setup-ja.md)に、AIエージェントにそのまま渡せる導入プロンプトがあります。

- おすすめはGeminiです。[Google AI Studio](https://aistudio.google.com/api-keys)でキーを作り、`GEMINI_API_KEY` に設定します。
- Googleの設定が面倒なら、[OpenCodeの無料Jev](skills/nankuru/references/setup-ja.md#opencodeの無料jevで試す)で試せます。この場合、疑わしい項目は人が目視します。

ほかに必要なもの：Python 3.10以上、PowerPoint for MacまたはLibreOffice、`pdftoppm` または `pymupdf`。足りないものは `./nankuru doctor` で分かります。

## CLIで使う

```sh
./nankuru doctor                                   # 環境とキーの有無を確認
./nankuru init                                     # nankuru-work/rules.md にルールの雛形を作る
./nankuru approve                                  # ルールを読んで承認する
./nankuru check deck.pptx > nankuru-work/report.json
./nankuru render deck.pptx --pages 2,5 --out preview   # 指定ページをPNGにする
```

`check` の終了コードは、`0` 合格、`1` 必須ルールの違反、`2` 検査できなかった、`3` 要目視です。`--page 3` で1ページだけ、`--provider opencode-free` でJevを使えます。レポートの `usage` に、実際に使ったトークン数が入ります。

## 送るもの、送らないもの

送るのは、検査するページの画像とルールの文だけです。元のPPTX、発表者ノート、PDFは送りません。Flashに送るのは、疑わしい項目があったページだけです。Jevを選んだ場合、明示的に指定しない限りGoogleには送りません。
