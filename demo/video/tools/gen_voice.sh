#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p public/voice
lines=(
  '英語なら、全部直す？8枚の図書館資料で試します。'
  'ルールは3つ。英語の使い分け、右下のページ番号、未入力文言。疑わしい項目だけを詳しく見ます。'
  '2枚目は表記違反。Checkは確認、Updateは更新と言い換えて、4枚目は合格です。'
  '3枚目。QRコードやAPIは専門用語なので、違反にしません。'
  '5枚目はページ番号がありません。6枚目は会場名の未入力が残っています。'
  '全ページに番号があるか、という聞き方では、1枚の画像から断定できません。'
  '24判定。合格16、違反3、要目視5。'
)
for i in "${!lines[@]}"; do
  n=$((i + 1))
  say -v Kyoko -r 185 -o "public/voice/s${n}.aiff" "${lines[$i]}"
  afconvert -f m4af -d aac "public/voice/s${n}.aiff" "public/voice/s${n}.m4a"
  rm -f "public/voice/s${n}.aiff"
done
afinfo public/voice/*.m4a 2>/dev/null | grep -E 'File|estimated duration' | paste - -
