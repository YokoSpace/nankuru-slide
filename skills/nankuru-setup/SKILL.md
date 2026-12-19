---
name: nankuru-setup
description: nankuruでPowerPoint検査を始めるための環境を整える。「/nankuru-setup」「nankuruを使えるようにして」「GeminiのAPIキーの設定」「無料で試したい」と頼まれたときや、doctorでNGが出たときに使う。nankuru Skillと同じ場所に置く。
---

# nankuruを導入する

元の資料の親フォルダ（新規は保存予定先、導入のみなら現在の作業フォルダ）で実行する。作業コピーの検査でも起点は変えない。`PY` は導入時の仮想環境の Python の絶対パス（例 `PY="$PWD/.venv/bin/python"`）。仮想環境を使わないときだけ `PY=python3` とする。

`NK` は `../nankuru` の絶対パス。

1. 一次判定の経路を選び、`NANKURU_PROVIDER` に `gemini`、`typesafe`、`opencode-free` のいずれかを設定する。無料モデルは送信内容が学習に使われる可能性を選択前に伝える。別のシェルでは経路名を再設定し、検査にも同じ経路名と `PY` を引き継ぐ。キーは記録しない。

   ```sh
   "$PY" "$NK/scripts/nankuru.py" doctor --provider "$NANKURU_PROVIDER"
   ```

2. NGの行だけ、[日本語の導入手順](../nankuru/references/setup-ja.md)の該当節に従って直す。Pythonの追加パッケージは `uv` で作業用の `.venv` に入れ、システムのPythonには入れない。PowerPointやLibreOfficeは `uv` では入らない。
3. APIキーはユーザー自身に端末で設定してもらう。会話に貼られたら使わず、再発行を勧める。
   - おすすめはGemini（`GEMINI_API_KEY`）。一次判定のGemini Decisionにだけ使う。疑わしい箇所は、このエージェント自身が画像を見る。
   - Googleの手続きが面倒なら、OpenCodeの無料モデル。送った資料が学習に使われる場合があると、選ぶ前に伝える。
4. 同じ経路で再診断し、NGがなければ導入のみの依頼はここで終了する。既存資料の検査は[検査](../nankuru-test/SKILL.md)、新規作成は[作成](../nankuru-make/SKILL.md)に進む。
