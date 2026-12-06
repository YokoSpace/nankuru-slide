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
   - おすすめはGemini（`GEMINI_API_KEY`）。一次判定のGemini Decisionにだけ使う。疑わしい箇所は、このエージェント自身が画像を見る。
   - Googleの手続きが面倒なら、OpenCodeの無料モデル。送った資料が学習に使われる場合があると、選ぶ前に伝える。
4. `doctor` がすべてOKになったら、[ルール設定](../nankuru-rule/SKILL.md)に進み、その後で[検査](../nankuru-test/SKILL.md)に進む。
