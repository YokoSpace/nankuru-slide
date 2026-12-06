---
name: nankuru-setup
description: nankuruでPowerPoint検査を始めるための環境を整える。「/nankuru-setup」「nankuruを使えるようにして」「GeminiのAPIキーの設定」「無料で試したい」と頼まれたときや、doctorでNGが出たときに使う。nankuru Skillと同じ場所に置く。
---

# nankuruを導入する

`NK` は `../nankuru` の絶対パス。

1. 現状を確かめる。キーの値は表示されない。

   ```sh
   python3 "$NK/scripts/nankuru.py" doctor
   ```

2. NGの行だけ、[日本語の導入手順](../nankuru/references/setup-ja.md)の該当節に従って直す。Pythonの追加パッケージは `uv` で作業用の `.venv` に入れ、システムのPythonには入れない。PowerPointやLibreOfficeは `uv` では入らない。
3. APIキーはユーザー自身に端末で設定してもらう。会話に貼られたら使わず、再発行を勧める。
   - おすすめはGemini（`GEMINI_API_KEY`）。一次判定と、疑わしい箇所の詳しい解析の両方に使う。
   - Googleの手続きが面倒なら、OpenCodeの無料Jev（`OPENCODE_API_KEY`）。疑わしい箇所は人が目視する。
4. `doctor` がすべてOKになったら、[検査](../nankuru-test/SKILL.md)に進む。
