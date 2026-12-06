---
name: nankuru-test
description: PowerPoint資料の見た目を、ユーザーと決めたルールで検査する。「/nankuru-test」「パワポをチェックして」「文字切れや重なりを見て」「英語が混ざっていないか確認して」と頼まれたときに使う。事実確認や新規作成には使わない。nankuru Skillと同じ場所に置く。
---

# スライドを検査する

`NK` は `../nankuru` の絶対パス。CLIは `python3 "$NK/scripts/nankuru.py"`。初回は `doctor` を実行し、NGがあれば[導入](../nankuru-setup/SKILL.md)に進む。

## しくみ

PPTXを手元でページごとのPNGにし、1ページにつき1回、Gemini Decisionに「この画像はルールNを満たすか」を全ルールまとめて尋ねる。返るのはルールごとの確率だけで、文章は生成しない。確率が0.80未満のルールは `uncertain` になり、そのページの画像が `nankuru-work/pages/` に保存される。**その画像はあなた（このエージェント）が見て判定する。** 外部の通常モデルは呼ばない。元のPPTX、ノート、PDFは送らない。

## 1. ルールを決める

承認済みの `nankuru-work/rules.md` がなければ、[ルール設定](../nankuru-rule/SKILL.md)に従って決める。既に承認済みなら聞き直さない。

送信先とページを確認する。既定はGoogle。拒否されたら実行しない。承認されていないルールで `check` は動かない。

## 2. 検査する

```sh
python3 "$NK/scripts/nankuru.py" check deck.pptx nankuru-work/rules.md > nankuru-work/report.json
```

- `--page 3` でそのページだけ送る。その場合は全体の合格を名乗らない。
- 一次判定をJevにするなら `--provider typesafe` か `--provider opencode-free`。
- `--detail opencode`（OpenCodeの無料DeepSeek）と `--detail gemini`（Gemini Flash、有料）は、ユーザーが求めたときだけ使う。エージェントから使うときは不要。OpenCodeの無料モデルは、送った資料が学習に使われる場合があると伝えてから使う。有料経路へ勝手に切り替えない。

## 3. 結果を返す

| 終了コード | 意味 |
| --- | --- |
| 0 | 合格。推奨ルールの違反は警告として伝える |
| 1 | 必須ルールの違反がある |
| 2 | 検査できなかった。合格扱いしない |
| 3 | 確率が低い項目がある。保存された画像を見て判定する |

- `uncertain` の行には `image` に画像のパスがある。各画像を開き、該当ルールだけを判定して、合格・違反・判断できないのどれかに決める。画像に見えないことを推測で補わない。
- 「ページ／ルール／位置／見えた根拠／修正案」の順に返し、違反ページは `render` で画像にして添付する。
- 自分でも判断できない項目は、人に見てもらう。元の資料は勝手に直さない。直すなら[修正の手順](../nankuru/SKILL.md#修正する)で進め、同じルールで再検査する。
- `report.json` の `usage` に使ったトークン数が入る。聞かれたら伝える。
- レポートには資料の文字が含まれる。資料・画像・ルール・レポートを公開しない。
