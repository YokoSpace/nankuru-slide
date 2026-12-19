# /// script
# requires-python = ">=3.10"
# dependencies = ["python-pptx>=1,<2", "pillow>=10"]
# ///

"""架空の市立図書館メモ風8枚デッキを生成する。--extended では11枚の extended.pptx を生成する。

LibreOffice が日本語フォントを描けない環境向けに、各文字列は
/System/Library/Fonts のヒラギノ角ゴシックを Pillow で透明PNG化して貼る。
元の文字列は図形の代替名とノートに保持する。"""

import io
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

LABEL_DPI = 240  # ラベル画像の解像度（PDF出力120dpiの2倍で縮小描画）
BOLD_WEIGHT = 6
REGULAR_WEIGHT = 3

CREAM = RGBColor(0xF6, 0xF1, 0xE4)
TEAL = RGBColor(0x15, 0x5E, 0x63)
TEAL_LIGHT = RGBColor(0x9C, 0xBF, 0xBC)
VERMILLION = RGBColor(0xC7, 0x3E, 0x1D)

SLIDES = [
    ("窓口を待たない図書館へ",
     "予約から受け取りまでを、短く。",
     "市立こもれび図書館　運営会議用の架空資料"),
    ("予約案内を見直す",
     "予約の流れを Check する",
     "窓口の案内を Update する。"),
    ("自動貸出機の使い方",
     "QRコードで貸出手続きを開始",
     "予約システムと貸出端末は API で連携します。"),
    ("窓口の案内を統一",
     "予約の流れを確認する",
     "窓口の案内を更新する。"),
    ("返却口の案内",
     "入口に返却先を掲示",
     "閉館後も迷わず返却できます。"),
    ("来月の説明会",
     "開催場所：［会場名を入力］",
     "午前の部と午後の部を予定しています。"),
    ("説明会のご案内",
     "開催場所：中央閲覧室",
     "案内は貸出カウンターで配布します。"),
    ("次の運営会議までに",
     "窓口の掲示を差し替える",
     "担当者は掲示後に館内を一周し、案内を確認します。"),
]
NO_NUMBER_PAGE = 5

_ttc_cache = {}
_font_cache = {}


def ttc_path(weight):
    want = f"ヒラギノ角ゴシック W{weight}.ttc"
    if weight not in _ttc_cache:
        for candidate in Path("/System/Library/Fonts").iterdir():
            if unicodedata.normalize("NFC", candidate.name) == want:
                _ttc_cache[weight] = candidate
                break
        else:
            raise FileNotFoundError(f"{want} が /System/Library/Fonts に見つかりません")
    return _ttc_cache[weight]


def font(weight, size_pt):
    px = round(size_pt * LABEL_DPI / 72)
    key = (weight, px)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(str(ttc_path(weight)), px)
    return _font_cache[key]


def bar(slide, left, top, width, height, color):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.fill.background()
    shape.shadow.inherit = False


def label(slide, value, size_pt, color, *, bold, top_in, left_in=None, right_in=None):
    face = font(BOLD_WEIGHT if bold else REGULAR_WEIGHT, size_pt)
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    x0, y0, x1, y1 = probe.textbbox((0, 0), value, font=face)
    pad = round(size_pt * LABEL_DPI / 72 * 0.15)
    img = Image.new("RGBA", (x1 - x0 + pad * 2, y1 - y0 + pad * 2), (0, 0, 0, 0))
    ImageDraw.Draw(img).text((pad - x0, pad - y0), value, font=face,
                             fill=tuple(color) + (255,))
    stream = io.BytesIO()
    img.save(stream, format="PNG")
    stream.seek(0)
    w_in = img.width / LABEL_DPI
    if right_in is not None:
        left_in = right_in - w_in
    pic = slide.shapes.add_picture(stream, Inches(left_in), Inches(top_in),
                                   Inches(w_in), Inches(img.height / LABEL_DPI))
    pic.name = value
    return pic


def build(path, extended=False):
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]
    for index, (title, thesis, detail) in enumerate(SLIDES, start=1):
        slide = prs.slides.add_slide(blank)
        bar(slide, 0, 0, prs.slide_width, prs.slide_height, CREAM)
        bar(slide, 0, 0, prs.slide_width, Inches(0.09), VERMILLION)
        bar(slide, Inches(0.9), Inches(0.95), Inches(0.14), Inches(0.85), VERMILLION)
        label(slide, title, 40, TEAL, bold=True, top_in=0.78, left_in=1.25)
        bar(slide, Inches(1.27), Inches(2.15), Inches(3.2), Inches(0.035), TEAL)
        label(slide, thesis, 30, VERMILLION, bold=True, top_in=3.0, left_in=0.9)
        label(slide, detail, 18, TEAL, bold=False, top_in=4.35, left_in=0.9)
        bar(slide, Inches(0.9), Inches(6.95), Inches(11.5), Inches(0.02), TEAL_LIGHT)
        lines = [title, thesis, detail]
        if index != NO_NUMBER_PAGE:
            number = f"{index:02d}"
            label(slide, number, 22, TEAL, bold=True, top_in=6.45, right_in=12.9)
            lines.append(number)
        slide.notes_slide.notes_text_frame.text = "\n".join(lines)
    if extended:
        for number, title in [(9, "予約手続き"), (10, "月別貸出冊数"), (11, "次回の説明会")]:
            slide = prs.slides.add_slide(blank)
            label(slide, title, 36, TEAL, bold=True, top_in=0.7, left_in=1)
            if number == 9:
                for i, cells in enumerate([("担当", "対応"), ("受付", "予約を Check する"),
                                           ("案内", "［会場名を入力］")]):
                    bar(slide, Inches(1), Inches(2+i), Inches(10), Inches(.025), TEAL)
                    for x, value in zip((1.2, 5), cells):
                        label(slide, value, 16, TEAL, bold=False, top_in=2.2+i, left_in=x)
            elif number == 10:
                for i, count in enumerate((30, 50, 80)):
                    bar(slide, Inches(3), Inches(2+i), Inches(count/12), Inches(.55), TEAL)
                    label(slide, f"{i+1}月", 16, TEAL, bold=True, top_in=2+i, left_in=1)
                    label(slide, str(count), 14, TEAL, bold=False, top_in=2+i, left_in=3.1+count/12)
                label(slide, "注：APIで集計", 9, TEAL, bold=False, top_in=6, left_in=1)
            else:
                label(slide, "申込方法は窓口でご案内します", 28, TEAL, bold=False, top_in=3, left_in=1)
                label(slide, "開催場所：［会場名を入力］", 9, TEAL, bold=False, top_in=6, left_in=1)
            if number != 9:
                label(slide, str(number), 18, TEAL, bold=True, top_in=6.5, right_in=12.9)
    prs.save(path)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--extended", action="store_true")
    extended = parser.parse_args().extended
    build(Path(__file__).with_name("extended.pptx" if extended else "library.pptx"), extended)
