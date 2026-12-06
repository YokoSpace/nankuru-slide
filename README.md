# pstack-pptx

Mac版 Microsoft PowerPoint と Google AI Studio (`gemini-decision-1`) を使って、PPTXのレイアウト崩れやルール違反を自動チェックする最小構成ツール群です。

## 同梱ファイル

- `pptx_convert.sh` : Microsoft PowerPoint for Mac で PDF 化し、`pdftoppm` でスライドごとの PNG を生成する変換スクリプト
- `pstack-pptx-init` : ルール定義ファイル（`pptx-rules.md`）の雛形を作成するコマンド
- `pstack-pptx-test` : PPTXを画像化し、`gemini-decision-1` (Gemini Decisions API) で全ルールを一括判定するコマンド

## 事前準備

```bash
# 1. PDF -> PNG 変換用ツール
brew install poppler

# 2. Python SDK（Decisions API 対応の 3.2.0 以降）
pip install -U "google-genai>=3.2.0"

# 3. APIキーの設定（.zshrc 等への追記推奨）
export GEMINI_API_KEY="あなたのAPIキー"

# 4. 実行権限の付与（解凍後に念のため）
chmod +x pptx_convert.sh pstack-pptx-init pstack-pptx-test
```

## 使い方

```bash
# 1. プロジェクトフォルダにルール雛形を作成
./pstack-pptx-init

# 2. 必要に応じて pptx-rules.md を編集し、テストを実行
./pstack-pptx-test ./sample.pptx
```

- **PASS**: 終了コード `0`
- **FAIL**: 終了コード `1`（必須ルールに1つでも違反がある場合）
- 3ファイルを `~/bin` や `/usr/local/bin` などパスの通った場所へまとめて置くと、どこからでもコマンド名だけで実行できます。

## 運用メモ

- **初回実行時**: macOSから「Microsoft PowerPointの制御許可」ダイアログが表示されるので許可してください（2回目以降は完全自動）。
- **しきい値調整**: `pstack-pptx-test` 内の `PASS_THRESHOLD`（デフォルト `0.5`）を `0.7`〜`0.8` に上げると厳しめの判定になります。
- **並列実行**: PowerPointアプリ自体は単一インスタンスで動くため、複数PPTXを並列で投げる場合は直列化（ロック／キュー）してください。
