# pstack-pptx の導入

**おすすめはGeminiです。** Googleのキー1本で、一次判定と、疑わしい箇所の位置・根拠・修正案まで取得できます。Googleの設定をせずに試したい方は、[OpenCodeの無料Jev](#opencodeの無料jevで試す)を選んでください。

| 一次判定 | 必要な環境変数 | 疑わしい箇所の扱い（既定） |
| --- | --- | --- |
| Gemini Decision 1 | `GEMINI_API_KEY` | Gemini Flashが再確認 |
| OpenCode Console の Jev 1.13 Free | `OPENCODE_API_KEY` | 人が目視。Googleには送らない |
| TypeSafe の Jev 1.14 | `TYPESAFE_API_KEY` | 人が目視。Googleには送らない |

## AIに導入を頼む

この版のリポジトリを開いたAIエージェントに、次をそのまま渡せます。

```text
この作業環境に pstack-pptx を導入してください。まず skills/pstack-pptx/SKILL.md と
references/setup-ja.md（SKILL.mdからの相対パス）を読んでください。
使いたい経路を「おすすめのGemini」「OpenCodeの無料Jev」「TypeSafe直結」から聞いてください。
選んだ経路だけを設定してください。キーの値をチャットで聞いたり、表示・記録したりしないでください。
キー発行と入力が必要なところだけ私に引き継いでください。課金・自動チャージは有効にしないでください。
uvと変換ツールを確認してください。Pythonの依存は作業用の仮想環境に uv pip install で
入れてください。システムのPythonは変更しないでください。Geminiの実行だけならPillowは不要です。
このSkillのディレクトリ一式を、このエージェントが読める場所に登録してください。
同名の既存Skillが違う内容なら上書きしないでください。
まず check --help と同梱のオフラインテストで確認し、使える起動コマンドを教えてください。
テストに実資料やAPIキーは不要です。資料の送信は、対象ページ・送信先・ルールを私が確認してからにしてください。
```

手作業なら、`SKILL.md` と同じディレクトリにある `scripts/`、`references/`、`tests/` をまとめて配置します。リポジトリのラッパーなしでも `python3 "$SKILL/scripts/review.py" check --help` で使えます。`SKILL` には配置したディレクトリの絶対パスを指定してください。ヘルプに `--provider` がなければ旧版です。

## uvでローカル環境を準備する

- Python 3.10以上と、PowerPoint for Mac または LibreOffice が必要です。PDFの画像化には Poppler の `pdftoppm` または `pymupdf` を使います。
- Jevを使う場合は、画像の縦横をAPIの制限に収めるため `Pillow` も必要です。テスト一式を実行するときも `Pillow` を入れてください。Geminiの通常実行には不要です。
- 次は macOS / Linux の例です。`uv --version` が見つからなければ、[uvの公式インストール手順](https://docs.astral.sh/uv/getting-started/installation/)を使ってください。PowerPointやLibreOfficeはuvではインストールされません。

```sh
test -d .venv || uv venv --python 3.12 .venv
source .venv/bin/activate
# pdftoppm がない場合だけ
command -v pdftoppm >/dev/null || uv pip install --python "$VIRTUAL_ENV/bin/python" pymupdf
# Jevの利用またはテスト一式の実行時だけ
uv pip install --python "$VIRTUAL_ENV/bin/python" Pillow
python "$SKILL/scripts/review.py" check --help
python -B -m unittest discover -s "$SKILL/tests" -v
```

## GeminiのAPIキーを取得する

1. [Google AI StudioのAPI Keys](https://aistudio.google.com/api-keys)にログインし、**Create API key** を選びます。利用するGoogle Cloudプロジェクトを選択してください。見当たらなければ、[Googleのキー設定手順](https://ai.google.dev/gemini-api/docs/api-key)に従ってプロジェクトを作成またはインポートします。
2. キーを `GEMINI_API_KEY` として**実行する端末**に設定します。既に設定済みならこの手順は不要です。キーはAIとの会話に貼らないでください。利用枠・課金条件はプロジェクトとモデルによって異なります。
3. 承認済みのルールで `./pstack-pptx-test deck.pptx .pptx-review/pptx-rules.md --page 1` を実行します。プロバイダー指定を省くとGeminiです。

キーを履歴に残さず、今の **zsh** セッションだけで使う例です。他のプロバイダーでは変数名をそれぞれ置き換えてください。

```zsh
read -rs 'GEMINI_API_KEY?Gemini APIキー（非表示）: '; printf '\n'
export GEMINI_API_KEY
```

## OpenCodeの無料Jevで試す

1. [OpenCode Console](https://opencode.ai/console)にサインインし、ワークスペースでAPIキーを作成します。`OPENCODE_API_KEY` として端末に設定してください。このSkillはOpenCodeの**推論API**を直接呼びます。OpenCode CLIのインストールや `/models` でのチャットモデル変更は不要です。
2. [OpenCode公式のモデル一覧](https://opencode.ai/docs/console/models/)で `jev-1.13-free` が無料提供中であることを確認します。期間限定で、アカウントの利用条件は変わります。支払情報や購入を求められたら自動で進めず、条件を確認してください。
3. ルールを承認した後、次のように **`--provider opencode-free`** を指定します。対象ページのPNGとルール文はOpenCode経由でJevに届きます。無料枠が使えない場合はエラーで停止し、有料モデルへは切り替えません。

```sh
./pstack-pptx-test deck.pptx .pptx-review/pptx-rules.md --provider opencode-free --page 1
```

確率がしきい値未満なら `REVIEW`（終了コード `3`）です。これは不合格でも通信失敗でもありません。該当ページを目視してください。Jevに位置や修正案の文章は生成させません。

## TypeSafe直結で使う

[TypeSafe Console の Keys](https://console.typesafe.ai/keys) からキーを発行し、`TYPESAFE_API_KEY` に設定します。利用料金とクレジット残高を確認してください。画像入力は[TypeSafeのプレビュー機能](https://docs.typesafe.ai/images)です。

```sh
./pstack-pptx-test deck.pptx .pptx-review/pptx-rules.md --provider typesafe --page 1
```

どちらのJev経路でも、**疑わしいページだけGeminiにも送ってよい場合**は `GEMINI_API_KEY` を別途設定し、`--detail gemini` を追加します。この二次判定にはGoogle側の利用枠・料金が適用されます。Googleのキーが設定されているだけでは実行しません。

## うまくいかないとき

- **401 / 403**：指定経路のキーと利用権限を確認してください。別の経路のキーは使えません。
- **OpenCodeで画像送信時に400**：画像利用に必要なヘッダーが中継されない[既知の報告](https://github.com/anomalyco/opencode/issues/57451)があります。テキストだけ成功しても、スライド画像を検査できたことにはなりません。必要ならユーザーの同意を得てGeminiかTypeSafe直結で再実行してください。
- **404 / 429**：モデルの提供状況と利用枠を確認します。終了コード `2` は検査未完了です。合格として扱わないでください。
