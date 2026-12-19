import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

SCRIPT = Path(__file__).resolve().parents[1] / "pptx_crop_pdf.py"


@unittest.skipUnless(importlib.util.find_spec("pymupdf"), "PyMuPDF is required")
class CropPrintedPdf(unittest.TestCase):
    def setUp(self):
        import pymupdf

        self.pdf = pymupdf
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.deck = root / "deck.pptx"
        self.printed = root / "printed.pdf"
        self.output = root / "slide-size.pdf"
        self.write_deck()

    def write_deck(self, count=1):
        with ZipFile(self.deck, "w") as deck:
            deck.writestr("ppt/presentation.xml", f"""
                <p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
                  <p:sldIdLst>{'<p:sldId/>' * count}</p:sldIdLst>
                  <p:sldSz cx="4572000" cy="7315200"/>
                </p:presentation>
            """)

    def run_crop(self):
        return subprocess.run(
            [sys.executable, str(SCRIPT), str(self.deck), str(self.printed), str(self.output)],
            capture_output=True,
        )

    def test_portrait_crop_uses_canvas_and_keeps_text(self):
        with self.pdf.open() as pdf:
            pdf.set_metadata({"producer": "Microsoft: Print To PDF"})
            page = pdf.new_page(width=612, height=792)
            page.draw_rect(self.pdf.Rect(58.5, 0, 553.5, 792), color=None, fill=(1, 1, 1))
            page.draw_rect(self.pdf.Rect(58.5, 0, 80, 20), color=None, fill=(1, 0, 0))
            page.insert_text((100, 100), "Editable text")
            pdf.save(self.printed)

        result = self.run_crop()
        self.assertEqual(result.returncode, 0, result.stderr)
        with self.pdf.open(self.output) as pdf:
            self.assertEqual(pdf[0].mediabox, self.pdf.Rect(0, 0, 360, 576))
            self.assertEqual(pdf[0].get_pixmap().pixel(2, 2), (255, 0, 0))
            self.assertEqual(pdf[0].get_text().strip(), "Editable text")
        existing = self.output.read_bytes()
        self.assertNotEqual(self.run_crop().returncode, 0)
        self.assertEqual(self.output.read_bytes(), existing)

    def test_slide_boundary_can_be_the_first_clipping_path(self):
        with self.pdf.open() as pdf:
            pdf.set_metadata({"producer": "Microsoft: Print To PDF"})
            page = pdf.new_page(width=612, height=792)
            page.draw_rect(page.rect, color=None, fill=(0, 0, 1))
            # The printer clips full-slide backgrounds before painting them.
            stream = page.get_contents()[0]
            pdf.update_stream(stream, b"q 58.5 0 495 792 re W n\n" + pdf.xref_stream(stream) + b"\nQ")
            pdf.save(self.printed)

        result = self.run_crop()
        self.assertEqual(result.returncode, 0, result.stderr)
        with self.pdf.open(self.output) as pdf:
            self.assertEqual(pdf[0].mediabox, self.pdf.Rect(0, 0, 360, 576))
            self.assertEqual(pdf[0].get_pixmap().pixel(2, 2), (0, 0, 255))

    def test_missing_page_leaves_no_output(self):
        self.write_deck(2)
        with self.pdf.open() as pdf:
            pdf.set_metadata({"producer": "Microsoft: Print To PDF"})
            page = pdf.new_page(width=612, height=792)
            page.draw_rect(self.pdf.Rect(58.5, 0, 553.5, 792), color=None, fill=(1, 1, 1))
            pdf.save(self.printed)
        self.assertNotEqual(self.run_crop().returncode, 0)
        self.assertFalse(self.output.exists())

    def test_missing_boundary_on_later_page_leaves_no_output(self):
        self.write_deck(2)
        with self.pdf.open() as pdf:
            pdf.set_metadata({"producer": "Microsoft: Print To PDF"})
            page = pdf.new_page(width=612, height=792)
            page.draw_rect(self.pdf.Rect(58.5, 0, 553.5, 792), color=None, fill=(1, 1, 1))
            pdf.new_page(width=612, height=792).insert_text((100, 100), "No slide boundary")
            pdf.save(self.printed)

        self.assertNotEqual(self.run_crop().returncode, 0)
        self.assertFalse(self.output.exists())

    def test_centered_slide_shaped_artwork_is_not_the_boundary(self):
        with self.pdf.open() as pdf:
            pdf.set_metadata({"producer": "Microsoft: Print To PDF"})
            page = pdf.new_page(width=612, height=792)
            page.draw_rect(self.pdf.Rect(206, 236, 406, 556), color=None, fill=(0, 0, 1))
            page.insert_text((100, 100), "Outside the artwork")
            pdf.save(self.printed)

        self.assertNotEqual(self.run_crop().returncode, 0)
        self.assertFalse(self.output.exists())

    def test_centered_actual_size_slide_can_be_smaller_than_paper(self):
        with self.pdf.open() as pdf:
            pdf.set_metadata({"producer": "Microsoft: Print To PDF"})
            page = pdf.new_page(width=612, height=792)
            page.draw_rect(self.pdf.Rect(126, 108, 486, 684), color=None, fill=(0, 0, 1))
            page.insert_text((140, 130), "Actual-size slide")
            pdf.save(self.printed)

        result = self.run_crop()
        self.assertEqual(result.returncode, 0, result.stderr)
        with self.pdf.open(self.output) as pdf:
            self.assertEqual(pdf[0].mediabox, self.pdf.Rect(0, 0, 360, 576))
            self.assertEqual(pdf[0].get_pixmap().pixel(2, 2), (0, 0, 255))
            self.assertEqual(pdf[0].get_text().strip(), "Actual-size slide")
