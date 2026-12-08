# nankuru-slide

AIが作ったスライドの「見た目チェック」を、Yes/Noだけ答える判定専用AIに任せて安くするツールです。Claude CodeやCodexなどのAIエージェント向けのSkill `nankuru` と、単体で動くCLI `./nankuru` があります。

https://github.com/user-attachments/assets/6ce7d2f5-be77-4b87-9510-1944f9ea1b2a

## なぜ判定専用AIなのか

文字のはみ出し、要素の重なり、入力し忘れた仮の文言、不要な英語。こうした問題は、スライドを画像にしないと見つかりません。画像を読める通常のAIに全ページを見せる方法が一般的ですが、問題のないページにも毎回講評を書かせることになります。下の実測では、通常モデルだけで検査した費用の64%が、この講評の出力トークンでした。

[Gemini Decision 1](https://aistudio.google.com/docs/decisions-api)は、「この画像はルールを満たすか」という質問に確率だけを返します。文章を書かないので出力トークンは0です。

nankuruは次の順に検査します。

1. PPTXを手元でページごとの画像にする。元のファイルは外部に送らない
2. 各ページの画像と全ルールをGemini Decisionに送り、ルールごとの確率を受け取る
3. 確率が0.80未満のルールだけ、通常モデルが画像を見て、位置・根拠・修正案を確かめる

3の通常モデルは、使い方によって変わります。

| 使い方 | 疑わしい項目を見るモデル | 費用 |
| --- | --- | --- |
| Claude CodeやCodexから使う（標準） | そのエージェント自身のモデル（OpusやSolなど） | 契約中のプランの範囲 |
| CLIだけで使う | OpenCode経由のDeepSeek V4.1 Flash Free（`--detail opencode`） | 無料（期間限定） |
| CLIでGeminiに任せる | Gemini Flash（`--detail gemini`） | GeminiのAPI料金 |

Geminiのキーは、標準ではDecisionにしか使いません。Decisionの料金は入力100万トークンあたり$0.10で、8枚の検査で約$0.001でした。

## 実測：費用56%減、見つけた違反は同じ

架空の図書館資料8枚を、3つのルールで検査しました。全ページを通常モデルで見た場合と比べています。

| | 通常モデルだけで全ページ | nankuru |
| --- | ---: | ---: |
| 通常モデルの呼び出し | 8回 | 4回 |
| Decisionの入力トークン | — | 11,264 |
| 通常モデルの入力トークン | 10,448 | 4,989 |
| 通常モデルの出力トークン | 3,677 | 1,223 |
| 費用 | $0.0216 | $0.0095 |
| 見つけた違反 | 3件 | 同じ3件 |

※通常モデル：Gemini Flash（`gemini-3.8-flash`）。費用は2026年12月時点の有料枠の単価で計算しました。

[![費用の比較。通常モデルだけなら$0.0216、nankuruなら$0.0095](docs/result.png)](demo/README.md)

24項目のうち19項目はDecisionだけで合格が決まり、通常モデルに回ったのは5項目でした。違反は2枚目の不要な英語（`Check`、`Update`）、5枚目のページ番号の抜け、6枚目の「［会場名を入力］」です。3枚目の `QRコード` と `API` は、専門用語として合格しています。

これは1回だけの実測です。問題のないページが多い資料ほど、通常モデルに回る項目は減ります。逆に、ルールを「全ページで〜」のように1枚の画像では判定できない書き方にすると、全ページが回ります。最初の試行では実際にそうなりました。詳細と生データは[実演の記録](demo/README.md)にあります。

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
| `/nankuru-rule` | 資料ごとの検査ルールを対話で決める |
| `/nankuru-test` | 承認したルールで検査する |
| `/nankuru-make` | 構成案から、HTMLの試作を経てPPTXを作る。進み具合を `Proceeding.html` に図で表示する |

エージェントは、ルールを勝手に決めません。ユーザーの希望とAIの提案を分けて見せ、承認された版だけで検査します。雛形には既定の5件が必須として入りますが、外したり推奨に下げたりできます。ルールを書き換えたら、承認し直すまで検査は動きません。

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

- おすすめはGeminiです。[Google AI Studio](https://aistudio.google.com/api-keys)でキーを作り、`GEMINI_API_KEY` に設定します。標準ではDecisionにだけ使います。
- Googleの設定が面倒なら、[OpenCodeの無料モデル](skills/nankuru/references/setup-ja.md#opencodeの無料モデルで試す)で試せます。

ほかに必要なもの：Python 3.10以上、PowerPoint for MacまたはLibreOffice、`pdftoppm` または `pymupdf`。CLIだけで通常モデルを使う場合は [OpenCode](https://opencode.ai) も必要です。足りないものは `./nankuru doctor` で分かります。

Windows VM内のPowerPointで、画面を操作せずにPDFを作るには、[WindowsでのPDF印刷手順](skills/nankuru/references/setup-ja.md#windows-vmのpowerpointでpdfに印刷する)を参照してください。

**OpenCodeの無料モデルについて：** 送った画像やルールが、モデルの改善や学習に使われる場合があります。条件はモデルごとに違います。DeepSeek V4.1 Flash Freeは、提供元が保存も学習もしないと[OpenCodeの一覧](https://opencode.ai/docs/console/models/#free-models)に書かれています。Jev 1.13 Freeには記載がありません。社外秘の資料では、無料モデルを使わないでください。

## CLIで使う

```sh
./nankuru doctor                                   # 環境とキーの有無を確認
./nankuru init                                     # nankuru-work/rules.md にルールの雛形を作る
./nankuru approve                                  # ルールを読んで承認する
./nankuru rule list|add|remove                   # ルールの確認・追加・削除
./nankuru check deck.pptx > nankuru-work/report.json
./nankuru render deck.pptx --pages 2,5 --out preview   # 指定ページをPNGにする
```

`check` は標準で、疑わしい項目を「要目視」にし、そのページの画像を `nankuru-work/pages/` に保存します。エージェントや人が、その画像を見て判断します。CLIだけで判断まで済ませるなら `--detail opencode`（無料のDeepSeek）か `--detail gemini`（Gemini Flash、有料）を付けます。一次判定を無料のJevにするなら `--provider opencode-free` です。

終了コードは、`0` 合格、`1` 必須ルールの違反、`2` 検査できなかった、`3` 要目視です。レポートの `usage` に、実際に使ったトークン数が入ります。

## 送るもの、送らないもの

送るのは、検査するページの画像とルールの文だけです。元のPPTX、発表者ノート、PDFは送りません。通常モデルに送るのは、疑わしい項目があったページだけです。経路を指定しない限り、Gemini Decision以外には送りません。
