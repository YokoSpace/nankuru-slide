"""Resize Microsoft Print to PDF output to the original PPTX slide dimensions."""

import argparse
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile
from zlib import error as ZlibError


MAX_PAGES = 500
MAX_FILE = 256 * 1024**2
MAX_XML = 4 * 1024**2


def read_layout(pptx):
    if pptx.stat().st_size > MAX_FILE:
        raise ValueError("PPTXは256 MiB以内にしてください。")
    try:
        with ZipFile(pptx) as deck:
            entries = deck.infolist()
            if (len(entries) > 20000 or sum(item.file_size for item in entries) > 1024**3
                    or len(set(deck.namelist())) != len(entries)):
                raise ValueError("PPTXの展開サイズ、項目数または項目名が不正です。")
            with deck.open("ppt/presentation.xml") as stream:
                xml = stream.read(MAX_XML + 1)
            if len(xml) > MAX_XML or b"<!DOCTYPE" in xml or b"\x00" in xml:
                raise ValueError("PPTXの定義XMLが大きすぎるか、未対応の形式です。")
            root = ElementTree.fromstring(xml)
        count = len(root.findall("{*}sldIdLst/{*}sldId"))
        size = root.find("{*}sldSz")
        width = int(size.attrib["cx"])
        height = int(size.attrib["cy"])
    except (BadZipFile, ElementTree.ParseError, AttributeError, RuntimeError, LookupError, ZlibError, EOFError) as exc:
        raise ValueError("PPTXからスライド情報を取得できません。") from exc
    if not 1 <= count <= MAX_PAGES:
        raise ValueError(f"非表示を含めて1～{MAX_PAGES}枚のスライドが必要です。")
    if not all(914400 <= value <= 56 * 914400 for value in (width, height)):
        raise ValueError("スライドの各辺は1～56インチにしてください。")
    return width / 12700, height / 12700, count


def read_slide_size(pptx):
    return read_layout(pptx)[:2]


def slide_bounds(page, width, height):
    drawings = page.get_drawings(extended=True)
    if page.rotation == 0 and drawings:
        first = drawings[0]
        # The printer paints a solid background or clips a raster background before slide content.
        background = (first["type"] == "f" and first["seqno"] == 0) or first["type"] == "clip"
        items = first["items"]
        if background and len(items) == 1 and items[0][0] == "re":
            bounds = items[0][1]
            paper = page.rect
            visible = bounds & paper
            tolerance = 0.25  # Printer coordinate rounding in points
            aspect_error = abs(bounds.width * height - bounds.height * width) / max(width, height)
            fits_paper = (abs(bounds.width - paper.width) <= tolerance
                          or abs(bounds.height - paper.height) <= tolerance)
            actual_size = (abs(bounds.width - width) <= tolerance
                           and abs(bounds.height - height) <= tolerance)
            if (not visible.is_empty
                    and aspect_error <= tolerance
                    and (fits_paper or actual_size)
                    and abs((bounds.x0 + bounds.x1 - paper.width) / 2) <= tolerance
                    and abs((bounds.y0 + bounds.y1 - paper.height) / 2) <= tolerance
                    and all(abs(a - b) <= tolerance for a, b in zip(bounds, visible))):
                return visible
    raise ValueError(f"{page.number + 1}ページ目のスライドの境界を特定できません。"
                     "同じPPTXをフルページで印刷したPDFを指定してください。")


def crop_printed_pdf(pptx, printed_pdf, output_pdf, pymupdf):
    width, height, count = read_layout(pptx)
    if printed_pdf.stat().st_size > MAX_FILE:
        raise ValueError("印刷PDFが256 MiBを超えています。")
    with pymupdf.open(printed_pdf) as source, pymupdf.open() as result:
        if (not source.is_pdf or source.page_count != count
                or (source.metadata or {}).get("producer") != "Microsoft: Print To PDF"):
            raise ValueError("非表示を含む全スライドをMicrosoft Print to PDFで印刷してください。")
        for page in source:
            bounds = slide_bounds(page, width, height)
            target = result.new_page(width=width, height=height)
            target.show_pdf_page(target.rect, source, page.number, clip=bounds, keep_proportion=False)
        with TemporaryDirectory(dir=output_pdf.parent) as folder:
            staged = Path(folder) / "result.pdf"
            result.save(staged, garbage=3, deflate=True)
            if staged.stat().st_size > MAX_FILE:
                raise ValueError("出力PDFが256 MiBを超えています。")
            os.link(staged, output_pdf)  # Atomic publication without overwriting.


def main():
    parser = argparse.ArgumentParser(description="印刷PDFから用紙の余白を除き、PPTXのスライド寸法にそろえます。")
    parser.add_argument("pptx", type=Path, help="元のPPTX")
    parser.add_argument("printed_pdf", type=Path, help="Microsoft Print to PDFで印刷したPDF")
    parser.add_argument("output_pdf", type=Path, help="出力先のPDF")
    args = parser.parse_args()
    try:
        import pymupdf
    except ImportError:
        parser.error("PyMuPDFが必要です。uv run --with pymupdf で実行できます。")
    try:
        crop_printed_pdf(args.pptx, args.printed_pdf, args.output_pdf, pymupdf)
    except (OSError, ValueError, pymupdf.FileDataError) as error:
        parser.error(str(error))
    print(args.output_pdf)


if __name__ == "__main__":
    main()
