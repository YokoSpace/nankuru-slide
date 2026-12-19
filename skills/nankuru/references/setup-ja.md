# nankuru の導入

**おすすめはGeminiです。** Googleのキーは、一次判定のGemini Decisionにだけ使います。最新の料金は[Googleの料金表](https://aistudio.google.com/docs/pricing)で確認できます。Googleの設定をせずに試したい方は、[OpenCodeの無料モデル](#opencodeの無料モデルで試す)を選んでください。

疑わしい項目を詳しく見る「通常モデル」は、標準ではClaude CodeやCodexなどのエージェント自身のモデルです。Geminiのキーで通常モデルを呼ぶのは、`--detail gemini` を指定したときだけです。

| 一次判定 | 必要なもの | 疑わしい項目（標準） |
| --- | --- | --- |
| Gemini Decision 2（標準） | `GEMINI_API_KEY` | エージェントか人が画像を見る |
| OpenCodeのJev 1.13 Free | `OPENCODE_API_KEY` | 同上。Googleには送らない |
| TypeSafeのJev 1.14 | `TYPESAFE_API_KEY` | 同上。Googleには送らない |

CLIだけで判断まで済ませたい場合は、`--detail opencode` でOpenCode経由の無料モデル DeepSeek V4.1 Flash Free を使います。OpenCodeのアプリが必要で、APIキーは不要です。

## AIに導入を頼む

この版のリポジトリを開いたAIエージェントに、次をそのまま渡せます。

```text
この作業環境に nankuru を導入してください。
https://github.com/YokoSpace/nankuru-slide の skills/ にある nankuru、nankuru-setup、
nankuru-test、nankuru-make、nankuru-rule の5フォルダを、このエージェントが読めるSkillの場所に
同じ階層で置いてください。同名の既存Skillが違う内容なら上書きせず、私に聞いてください。
次に nankuru/references/setup-ja.md を読んでください。
使う経路を「おすすめのGemini」「OpenCodeの無料モデル」「TypeSafe直結」から私に聞き、選んだ経路だけ設定してください。
仮想環境の Python で doctor --provider に選んだ経路を渡し、NGの項目だけを直してください。
キーの値をチャットで聞いたり、表示・記録したりしないでください。キーの発行と入力だけ私に任せてください。
課金や自動チャージは有効にしないでください。
Pythonの依存は uv で作業用の仮想環境に入れ、システムのPythonは変更しないでください。
最後に同梱のオフラインテストを実行し、doctor の結果と「/nankuru テストして」で使えることを教えてください。
```

手作業なら、5フォルダを同じ階層に置きます。`nankuru-setup` などの4つは `../nankuru` のスクリプトを使うため、`nankuru` だけ欠けると動きません。以下の `SKILL` には `nankuru` フォルダの絶対パスを指定してください。

## uvでローカル環境を準備する

- Python 3.10以上と、下記のREST変換環境または端末上のPowerPoint for Mac / LibreOffice が必要です。PDFの画像化には Poppler の `pdftoppm` または `pymupdf` を使います。
- Jevを使う場合は、画像の縦横をAPIの制限に収めるため `Pillow` も必要です。テスト一式を実行するときも `Pillow` を入れてください。Geminiの通常実行には不要です。
- 次は macOS / Linux の例です。`uv --version` が見つからなければ、[uvの公式インストール手順](https://docs.astral.sh/uv/getting-started/installation/)を使ってください。PowerPointやLibreOfficeはuvではインストールされません。

```sh
test -d .venv || uv venv --python 3.12 .venv
PY="$PWD/.venv/bin/python"
export NANKURU_PROVIDER=gemini  # 選択に応じて typesafe または opencode-free に変更
# pdftoppm がない場合だけ
command -v pdftoppm >/dev/null || uv pip install --python "$PY" pymupdf
# Jevの利用またはテスト一式の実行時だけ
uv pip install --python "$PY" Pillow
"$PY" "$SKILL/scripts/nankuru.py" doctor
"$PY" -B -m unittest discover -s "$SKILL/tests" -v
```

資料ごとに元のPPTXの親フォルダ（新規なら保存予定先）で実行します。別のシェルでも同じ `PY` と `NANKURU_PROVIDER` を設定してください。`--provider` はそのコマンドだけ環境変数より優先されます。

## REST変換を使う

[powerpoint-pdf-server](https://github.com/YokoSpace/powerpoint-pdf-server) が稼働していれば、Skillだけで変換できます。**設定すると `render` と `check` は、ページを指定してもPPTX全体を変換先に送ります。** 送信できる資料だけに使ってください。変換を端末内に限る場合は `--backend local` を指定します。検査画像のAIへの送信設定は別です。

1. 別の端末ウィンドウで次を実行し、トンネルを開いたままにします。`__shigure` は接続先のSSHエイリアスです。ポート転送に失敗したら先に原因を確認してください。

   ```sh
   ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8766:127.0.0.1:8766 __shigure
   ```

2. 発行済みのBearerトークンだけを本人専用のファイル（権限600）に1行で保存します。値をコマンドやログに書かず、次の例ではファイルの絶対パスだけを指定します。

   ```sh
   export NANKURU_REST_URL=http://127.0.0.1:8766
   export NANKURU_REST_TOKEN_FILE="$HOME/.config/nankuru/rest.token"
   "$PY" "$SKILL/scripts/nankuru.py" doctor --backend rest
   ```

`doctor` は資料を送らず、認証付きで `/ready` を確認します。変換ツール欄で結果を確認してください。AIキーなどの診断も別途行います。HTTP 503 や保留は受付停止を示します。管理者に稼働状況を確認してください。

`--backend auto` が既定です。上の2変数が両方とも未設定なら端末内で変換します。設定不足や接続失敗では停止し、自動で別の変換先を使うことはありません。`--backend rest` はREST専用です。URLは `http://127.0.0.1:ポート番号` のみ利用できます。

PPTXとPDFの上限はそれぞれ16 MiBです。待機は約6分で打ち切ります。非表示を含む全スライドとPDFのページ数が一致したらサーバーにジョブ削除を要求します。中断時や削除失敗時には資料がサーバーに残る場合があります。

## Windows VMのPowerPointでPDFに印刷する

LinuxホストでのVM起動、PowerPointの初期化、スライド寸法に合わせたPDFの生成は、[PowerPoint PDF変換のセットアップ手順](../../../services/powerpoint-pdf/README.md)を参照してください。

## GeminiのAPIキーを取得する

1. [Google AI StudioのAPI Keys](https://aistudio.google.com/api-keys)にログインし、**Create API key** を選びます。利用するGoogle Cloudプロジェクトを選択してください。見当たらなければ、[Googleのキー設定手順](https://ai.google.dev/gemini-api/docs/api-key)に従ってプロジェクトを作成またはインポートします。
2. キーを `GEMINI_API_KEY` として**実行する端末**に設定します。既に設定済みならこの手順は不要です。キーはAIとの会話に貼らないでください。利用枠・課金条件はプロジェクトとモデルによって異なります。
3. 承認済みのルールで `"$PY" "$SKILL/scripts/nankuru.py" check deck.pptx nankuru-work/rules.md --page 1` を実行します。この例では NANKURU_PROVIDER を gemini に設定します。

キーを履歴に残さず、今の **zsh** セッションだけで使う例です。他のプロバイダーでは変数名をそれぞれ置き換えてください。

```zsh
read -rs 'GEMINI_API_KEY?Gemini APIキー（非表示）: '; printf '\n'
export GEMINI_API_KEY
```

## OpenCodeの無料モデルで試す

> [!WARNING]
> OpenCodeの無料モデルでは、送った画像やルールがモデルの改善や学習に使われる場合があります。条件はモデルごとに違います。[OpenCodeのモデル一覧](https://opencode.ai/docs/console/models/#free-models)では、DeepSeek V4.1 Flash Freeは提供元が保存も学習もしないと書かれていますが、Jev 1.13 Freeには記載がありません。どちらも期間限定です。社外秘の資料には使わないでください。

### 疑わしい項目を無料のDeepSeekに見てもらう

1. [OpenCode](https://opencode.ai)をインストールします。`opencode --version` が表示されれば準備できています。
2. 一次判定はGemini Decisionのまま、`--detail opencode` を付けます。疑わしい項目があったページの画像だけが、OpenCode経由で `deepseek-v4.1-flash-free` に届きます。

```sh
"$PY" "$SKILL/scripts/nankuru.py" check deck.pptx nankuru-work/rules.md --detail opencode
```

### 一次判定も無料のJevにする

1. [OpenCode Console](https://opencode.ai/console)にサインインし、APIキーを作って `OPENCODE_API_KEY` に設定します。
2. [モデル一覧](https://opencode.ai/docs/console/models/)で `jev-1.13-free` が無料提供中か確認します。支払情報や購入を求められたら自動で進めず、条件を確認してください。
3. `--provider opencode-free` を付けます。無料枠が使えない場合はエラーで止まり、有料モデルには切り替えません。

```sh
"$PY" "$SKILL/scripts/nankuru.py" check deck.pptx nankuru-work/rules.md --provider opencode-free --detail opencode
```

確率がしきい値未満で `--detail` を付けなければ、`REVIEW`（終了コード `3`）です。不合格でも通信失敗でもありません。`nankuru-work/pages/` に保存された画像を見て判断してください。

## TypeSafe直結で使う

[TypeSafe Console の Keys](https://console.typesafe.ai/keys) からキーを発行し、`TYPESAFE_API_KEY` に設定します。利用料金とクレジット残高を確認してください。画像入力は[TypeSafeのプレビュー機能](https://docs.typesafe.ai/images)です。

```sh
"$PY" "$SKILL/scripts/nankuru.py" check deck.pptx nankuru-work/rules.md --provider typesafe --page 1
```

どの経路でも、**疑わしいページをGemini Flashに見せてよい場合だけ** `--detail gemini` を付けます。Googleの通常モデルの料金がかかります。`GEMINI_API_KEY` が設定されているだけでは呼びません。

## うまくいかないとき

- **401 / 403**：指定経路のキーと利用権限を確認してください。別の経路のキーは使えません。
- **OpenCodeで画像送信時に400**：画像利用に必要なヘッダーが中継されない[既知の報告](https://github.com/anomalyco/opencode/issues/57451)があります。テキストだけ成功しても、スライド画像を検査できたことにはなりません。必要ならユーザーの同意を得てGeminiかTypeSafe直結で再実行してください。
- **404 / 429**：モデルの提供状況と利用枠を確認します。終了コード `2` は検査未完了です。合格として扱わないでください。
