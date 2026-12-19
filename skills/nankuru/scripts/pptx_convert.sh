#!/bin/bash
set -euo pipefail

# 使い方:
#   ./pptx_convert.sh <input.pptx> <output_dir> [pdf|png|both] [dpi] [rest|local|windows|windows-ssh]
# 例:
#   ./pptx_convert.sh ./deck.pptx ./out png 150
#
# stdout には生成したファイルのパスのみを出力する。診断メッセージは stderr へ。

powerpoint_available() {
  [ -d "/Applications/Microsoft PowerPoint.app" ] && return 0
  [ -d "$HOME/Applications/Microsoft PowerPoint.app" ] && return 0
  osascript -e 'id of application "Microsoft PowerPoint"' >/dev/null 2>&1
}

find_soffice() {
  command -v soffice 2>/dev/null && return 0
  local app_bin="/Applications/LibreOffice.app/Contents/MacOS/soffice"
  [ -x "$app_bin" ] && printf '%s\n' "$app_bin"
}

if [ "${1:-}" = --doctor ] && [ "$#" -eq 1 ]; then
  if powerpoint_available; then
    echo "Microsoft PowerPoint"
  else
    find_soffice || true
  fi
  exit 0
fi

GUARD="$(dirname "$0")/conversion.py"
if [ "${1:-}" != --worker ]; then
  exec "${NANKURU_PYTHON:-python3}" "$GUARD" run "$0" "$@"
fi
WORK_DIR="$2"
shift 2

if [ "$#" -lt 2 ]; then
  echo "Usage: $0 <input.pptx> <output_dir> [pdf|png|both] [dpi] [rest|local|windows|windows-ssh]" >&2
  exit 1
fi

INPUT_FILE="$1"
OUTPUT_DIR="$2"
FORMAT="${3:-both}"   # デフォルトは pdf と png 両方出力
DPI="${4:-150}"       # AIチェック用なら 150dpi で十分（文字が潰れず軽量）

BACKEND="${5:-local}"
case "$BACKEND" in
  rest|local|windows|windows-ssh) ;;
  *) echo "Error: Unknown backend: $BACKEND" >&2; exit 1 ;;
esac

case "$FORMAT" in
  pdf|png|both) ;;
  *)
    echo "Error: Unknown format: $FORMAT (pdf|png|both)" >&2
    exit 1
    ;;
esac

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
OUT_PDF="$ABS_OUT_DIR/${STEM}.pdf"

# 古い生成物との混在を避けるため、出力先に衝突がある場合は拒否する
if { [ "$FORMAT" = "pdf" ] || [ "$FORMAT" = "both" ]; } && [ -e "$OUT_PDF" ]; then
  echo "Error: Output file already exists: $OUT_PDF" >&2
  exit 1
fi
if { [ "$FORMAT" = "png" ] || [ "$FORMAT" = "both" ]; } && compgen -G "$ABS_OUT_DIR/slide-*.png" >/dev/null; then
  echo "Error: Old slide-*.png files exist in $ABS_OUT_DIR; remove them first." >&2
  exit 1
fi

WORK_PPTX="$WORK_DIR/$BASE_NAME"
WORK_PDF="$WORK_DIR/${STEM}.pdf"

cp "$ABS_INPUT" "$WORK_PPTX"

uri_encode_path() {
  "${NANKURU_PYTHON:-python3}" - "$1" <<'PY' 2>/dev/null || printf '%s' "$1" | sed -e 's/ /%20/g'
import sys
import urllib.parse
sys.stdout.write(urllib.parse.quote(sys.argv[1]))
PY
}

# 1. PPTX -> PDF（PowerPoint 優先、無ければ LibreOffice headless）
if [ "$BACKEND" = rest ]; then
  "${NANKURU_PYTHON:-python3}" "$(dirname "$0")/rest_converter.py" "$WORK_PPTX" "$WORK_PDF"
elif [ "$BACKEND" != local ]; then
  CLIENT="$(dirname "$0")/../../../services/powerpoint-pdf/client.py"
  if ! "${NANKURU_PYTHON:-python3}" "$CLIENT" "$WORK_PPTX" "$WORK_PDF" --backend "$BACKEND" >&2; then
    echo "Error: Windows PowerPoint変換に失敗しました。--verbose で詳細を確認してください。" >&2
    exit 1
  fi
elif powerpoint_available; then
  echo "Converting with Microsoft PowerPoint: $WORK_PPTX" >&2
  osascript - "$WORK_PPTX" "$WORK_PDF" <<'EOF'
on run argv
  set inFile to POSIX file (item 1 of argv)
  set outFile to (POSIX file (item 2 of argv)) as text
  tell application "Microsoft PowerPoint"
    set thePresentation to missing value
    try
      with timeout of 100 seconds
        set thePresentation to open inFile
        save thePresentation in outFile as save as PDF
      end timeout
      with timeout of 10 seconds
        close thePresentation saving no
      end timeout
    on error errText number errNo
      if thePresentation is not missing value then
        try
          with timeout of 10 seconds
            close thePresentation saving no
          end timeout
        end try
      end if
      error errText number errNo
    end try
  end tell
end run
EOF
elif SOFFICE_BIN="$(find_soffice)" && [ -n "$SOFFICE_BIN" ]; then
  PROFILE_DIR="$WORK_DIR/lo-profile"
  mkdir -p "$PROFILE_DIR"
  echo "Converting with LibreOffice (headless): $WORK_PPTX" >&2
  "$SOFFICE_BIN" --headless "-env:UserInstallation=file://$(uri_encode_path "$PROFILE_DIR")" \
    --convert-to pdf --outdir "$WORK_DIR" "$WORK_PPTX" >&2
else
  echo "Error: Microsoft PowerPoint も LibreOffice (soffice) も見つかりません。" >&2
  exit 1
fi

if [ ! -f "$WORK_PDF" ]; then
  echo "Error: Failed to convert PPTX to PDF." >&2
  exit 1
fi

if [ "$BACKEND" != rest ]; then
  "${NANKURU_PYTHON:-python3}" "$GUARD" verify "$WORK_PPTX" "$WORK_PDF"
fi

# 2. PDF の配置
if [ "$FORMAT" = "pdf" ] || [ "$FORMAT" = "both" ]; then
  cp "$WORK_PDF" "$OUT_PDF"
  echo "$OUT_PDF"
fi

# 3. PNG への変換（スライドごとに連番出力: slide-1.png, slide-2.png...）
if [ "$FORMAT" = "png" ] || [ "$FORMAT" = "both" ]; then
  if command -v pdftoppm >/dev/null 2>&1; then
    pdftoppm -png -r "$DPI" "$WORK_PDF" "$ABS_OUT_DIR/slide"
  else
    "${NANKURU_PYTHON:-python3}" - "$WORK_PDF" "$ABS_OUT_DIR" "$DPI" <<'PY'
import sys

try:
    import pymupdf
except ImportError:
    print("Error: pdftoppm も pymupdf も見つかりません。"
          "'brew install poppler' または仮想環境で 'uv pip install pymupdf' を実行してください。",
          file=sys.stderr)
    sys.exit(1)

pdf_path, out_dir, dpi = sys.argv[1], sys.argv[2], int(sys.argv[3])
doc = pymupdf.open(pdf_path)
zoom = dpi / 72.0
matrix = pymupdf.Matrix(zoom, zoom)
pad = len(str(doc.page_count))
for index, page in enumerate(doc, start=1):
    pix = page.get_pixmap(matrix=matrix)
    pix.save(f"{out_dir}/slide-{index:0{pad}d}.png")
doc.close()
PY
  fi
  "${NANKURU_PYTHON:-python3}" "$GUARD" png "$WORK_PPTX" "$ABS_OUT_DIR"
  ls -1 "$ABS_OUT_DIR"/slide-*.png
fi
