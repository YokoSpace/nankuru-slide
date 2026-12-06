#!/bin/bash
set -euo pipefail

# 使い方:
#   ./pptx_convert.sh <input.pptx> <output_dir> [pdf|png|both] [dpi]
# 例:
#   ./pptx_convert.sh ./deck.pptx ./out png 150

if [ "$#" -lt 2 ]; then
  echo "Usage: $0 <input.pptx> <output_dir> [pdf|png|both] [dpi]" >&2
  exit 1
fi

INPUT_FILE="$1"
OUTPUT_DIR="$2"
FORMAT="${3:-both}"   # デフォルトは pdf と png 両方出力
DPI="${4:-150}"       # AIチェック用なら 150dpi で十分（文字が潰れず軽量）

if [ ! -f "$INPUT_FILE" ]; then
  echo "Error: Input file not found: $INPUT_FILE" >&2
  exit 1
fi

# 絶対パス化と出力ディレクトリ作成
ABS_INPUT="$(cd "$(dirname "$INPUT_FILE")" && pwd)/$(basename "$INPUT_FILE")"
mkdir -p "$OUTPUT_DIR"
ABS_OUT_DIR="$(cd "$OUTPUT_DIR" && pwd)"

BASE_NAME="$(basename "$ABS_INPUT")"
STEM="${BASE_NAME%.*}"

# PowerPointのサンドボックス回避用・ユニークな一時作業フォルダ
OFFICE_TMP_ROOT="$HOME/Library/Group Containers/UBF8T346G9.Office/tmp_pptx_convert"
mkdir -p "$OFFICE_TMP_ROOT"
WORK_DIR="$(mktemp -d "$OFFICE_TMP_ROOT/job.XXXXXX")"
trap 'rm -rf "$WORK_DIR"' EXIT

WORK_PPTX="$WORK_DIR/$BASE_NAME"
WORK_PDF="$WORK_DIR/${STEM}.pdf"

cp "$ABS_INPUT" "$WORK_PPTX"

# 1. Microsoft PowerPoint で PDF に変換
osascript - "$WORK_PPTX" "$WORK_PDF" <<'EOF'
on run argv
  set inFile to POSIX file (item 1 of argv)
  set outFile to (POSIX file (item 2 of argv)) as text
  tell application "Microsoft PowerPoint"
    open inFile
    save active presentation in outFile as save as PDF
    close active presentation saving no
  end tell
end run
EOF

if [ ! -f "$WORK_PDF" ]; then
  echo "Error: Failed to convert PPTX to PDF." >&2
  exit 1
fi

# 2. PDF の配置
if [ "$FORMAT" = "pdf" ] || [ "$FORMAT" = "both" ]; then
  cp "$WORK_PDF" "$ABS_OUT_DIR/${STEM}.pdf"
  echo "$ABS_OUT_DIR/${STEM}.pdf"
fi

# 3. PNG への変換（スライドごとに連番出力: slide-1.png, slide-2.png...）
if [ "$FORMAT" = "png" ] || [ "$FORMAT" = "both" ]; then
  if ! command -v pdftoppm >/dev/null 2>&1; then
    echo "Error: pdftoppm not found. Run 'brew install poppler'." >&2
    exit 1
  fi
  pdftoppm -png -r "$DPI" "$WORK_PDF" "$ABS_OUT_DIR/slide"
  ls -1 "$ABS_OUT_DIR"/slide-*.png
fi
