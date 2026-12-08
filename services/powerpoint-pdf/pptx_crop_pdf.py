"""Resize Microsoft Print to PDF output to the original PPTX slide dimensions."""

import argparse
from pathlib import Path
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile


def read_slide_size(pptx):
    try:
        with ZipFile(pptx) as deck:
            root = ElementTree.fromstring(deck.read("ppt/presentation.xml"))
        slide_size = root.find("{*}sldSz")
        if slide_size is not None:
            width = int(slide_size.attrib["cx"])
            height = int(slide_size.attrib["cy"])
            if width > 0 and height > 0:
                return width / 12700, height / 12700  # EMU per PDF point
    except (BadZipFile, ElementTree.ParseError, KeyError, ValueError, OverflowError):
        pass
    raise ValueError(f"PPTXからスライドの寸法を取得できません。 {pptx}")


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
    width, height = read_slide_size(pptx)
    with pymupdf.open(printed_pdf) as source, pymupdf.open() as result:
        if (not source.is_pdf or not source.page_count
                or (source.metadata or {}).get("producer") != "Microsoft: Print To PDF"):
            raise ValueError("Microsoft Print to PDFで印刷したPDFを指定してください。")
        for page in source:
            bounds = slide_bounds(page, width, height)
            target = result.new_page(width=width, height=height)
            target.show_pdf_page(target.rect, source, page.number, clip=bounds, keep_proportion=False)
        pdf_bytes = result.tobytes(garbage=4, deflate=True)
    stream = output_pdf.open("xb")
    try:
        with stream:
            stream.write(pdf_bytes)
    except OSError:
        output_pdf.unlink()
        raise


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
