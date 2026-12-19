# /// script
# requires-python = ">=3.10"
# dependencies = ["PyMuPDF==1.27.2.3", "python-pptx==1.0.2"]
# ///

import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

import pymupdf
from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches


CASE_SIZES = {
    "16-9": (13 + 1 / 3, 7.5),
    "4-3": (10, 7.5),
    "portrait": (5, 8),
    "square": (6, 6),
    "custom": (20, 4.375),
}


def verify_case(name, width, height, root):
    deck = Presentation()
    deck.slide_width = Inches(width)
    deck.slide_height = Inches(height)
    deck.slides.add_slide(deck.slide_layouts[6])
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    if name == "square":
        slide._element.set("show", "0")  # Hidden slides retain their original page number.
    marker_size = Inches(0.2)
    for x, y in [(0, 0), (deck.slide_width - marker_size, deck.slide_height - marker_size)]:
        marker = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, y, marker_size, marker_size)
        marker.fill.solid()
        marker.fill.fore_color.rgb = RGBColor(200, 0, 0)
        marker.line.fill.background()
    text = "PowerPoint PDF smoke test"
    slide.shapes.add_textbox(Inches(0.5), Inches(0.5), Inches(4), Inches(1)).text = text
    source = root / f"{name}.pptx"
    output = source.with_suffix(".pdf")
    deck.save(source)

    if name == "square":
        # Saved print settings can exclude hidden slides even with an explicit range.
        original = root / "original.pptx"
        source.rename(original)
        with ZipFile(original) as src, ZipFile(source, "w") as dst:
            for entry in src.infolist():
                data = src.read(entry)
                if entry.filename == "ppt/presProps.xml":
                    props = etree.fromstring(data)
                    props.insert(0, etree.Element(f"{{{props.nsmap['p']}}}prnPr", hiddenSlides="0"))
                    data = etree.tostring(props)
                dst.writestr(entry, data)
    before = source.read_bytes()
    script = Path(__file__).resolve().parents[1] / "convert.py"
    subprocess.run([sys.executable, str(script), str(source), str(output)], check=True)
    assert source.read_bytes() == before, name
    with pymupdf.open(output) as pdf:
        assert len(pdf) == 2, (name, len(pdf))
        for page in pdf:
            assert abs(page.rect.width - width * 72) < 0.01, (name, page.rect)
            assert abs(page.rect.height - height * 72) < 0.01, (name, page.rect)
        assert pdf[1].get_text().strip() == text, (name, pdf[1].get_text())
        pixmap = pdf[1].get_pixmap()
        assert pixmap.pixel(3, 3) == (200, 0, 0), name
        assert pixmap.pixel(pixmap.width - 4, pixmap.height - 4) == (200, 0, 0), name
    print(f"PASS {name} ({width * 72:g} x {height * 72:g} pt)", flush=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="powerpoint-smoke-") as directory:
        for name, (width, height) in CASE_SIZES.items():
            verify_case(name, width, height, Path(directory))
