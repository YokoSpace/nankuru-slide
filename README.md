# pstack-pptx

PPTX スライドを画像化し、合意したルールと照合するスキルとコマンド群です。
おすすめはGeminiです。一次判定で全ルールをまとめて確認し、疑わしい条件だけをGemini Flashが再検査します。一次判定にはTypeSafeのJevも使えます。

**初めての方:** [AIに渡す導入プロンプトとGemini APIキーの取得手順](skills/pstack-pptx/references/setup-ja.md)を参照してください。Googleの設定を省きたい方は、[OpenCodeの無料Jevで試す](skills/pstack-pptx/references/setup-ja.md#opencodeの無料jevで試す)へ。こちらはGoogleのキー不要で、疑わしい箇所を人が目視する方式です。

**実演:** [8枚の図書館資料をチェックする紹介動画と判定記録](demo/README.md)。`Check` は違反、`QRコード` は許容するルールを実際に試しています。

## 配置

- `skills/pstack-pptx/` : スキル本体（`SKILL.md` と `scripts/`）
  - `scripts/pptx_convert.sh` : PPTX -> PDF -> PNG 変換スクリプト（正本）
  - `scripts/review.py` : ルール初期化・承認・検査エンジン
- ルートの `pptx_convert.sh` / `pstack-pptx-init` / `pstack-pptx-test` : 上記へ委譲する薄いラッパー

## 必要なもの

- Python 3.10 以降。Jev経路では `Pillow` も必要です。
- PPTX -> PDF: Microsoft PowerPoint for Mac（あれば優先）または LibreOffice (`soffice`)
- PDF -> PNG: `pdftoppm`（`brew install poppler`）または Python パッケージ `pymupdf`
  - Pythonパッケージは[uvの準備手順](skills/pstack-pptx/references/setup-ja.md#uvでローカル環境を準備する)に従い、作業用の `.venv` に入れてください。
- 選んだ経路のキー：`GEMINI_API_KEY`、`OPENCODE_API_KEY`、または `TYPESAFE_API_KEY`

## 使い方

```bash
# 1. 作業フォルダとルール案を作成
mkdir -p .pptx-review
./pstack-pptx-init .pptx-review/pptx-rules.md

# 2. `## 必須` / `## 推奨` の見出しの下に `- 条件` の箇条書きでルールを記入

# 3. 内容を確認して承認（内容の SHA-256 が記録されます）
python3 skills/pstack-pptx/scripts/review.py approve .pptx-review/pptx-rules.md

# 4. 検査（JSON レポートを保存）
./pstack-pptx-test deck.pptx .pptx-review/pptx-rules.md > .pptx-review/report.json
```

`pstack-pptx-test`（`review.py check`）のオプション:

- `--page N` : そのページの画像だけを送信して検査
- `--provider gemini|opencode-free|typesafe` : 一次判定の送信先。既定は `gemini`
- `--detail gemini|manual` : 疑わしい箇所をGoogleで再検査するか、目視に回すか。Jev経路の既定は `manual`
- `--model ID` : 二次判定に使うモデルを変更

ルールを編集した場合は再度 `approve` が必要です（未承認または内容が変わっていると検査を拒否します）。

## 終了コード

| コード | 意味 |
| --- | --- |
| 0 | PASS |
| 1 | FAIL（必須ルール違反あり） |
| 2 | 検査を完了できなかった（設定・変換・API エラー） |
| 3 | REVIEW（判定不能 `uncertain` の項目あり） |

## 仕組みとプライバシー

- 一次判定には、対象ページのPNG画像と全ルール文を指定プロバイダーに送ります。元の `.pptx`、発表者ノート、PDFは送りません。
- 条件を満たす確率が `0.80` 未満なら、`manual` では要目視、`gemini` では同じページと該当ルールだけをGoogleに送って位置・根拠・修正案を取得します。無料Jevからの自動課金・有料モデルへの切り替えはありません。
- 参考: [Decisions API (Gemini API)](https://aistudio.google.com/docs/decisions-api)

## 変換について

- Microsoft PowerPoint がインストールされていればそちらを優先して使います。
- 無い環境では LibreOffice headless（隔離された一時プロファイル）で変換しますが、
  フォントやレイアウトの再現度は PowerPoint より劣る場合があります。
  レイアウト検査の精度を優先するなら PowerPoint 版での変換を推奨します。
