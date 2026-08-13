from __future__ import annotations

import html
import re
import shutil
from pathlib import Path

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    Image,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
)
from reportlab.platypus.tableofcontents import TableOfContents


REPO_ROOT = Path(__file__).resolve().parents[1]
BOOK_PATH = REPO_ROOT / "book.md"
OUTPUT_DIR = REPO_ROOT / "output" / "pdf"
OUTPUT_PATH = OUTPUT_DIR / "류다마오의-부를-향한-여정-한국어판.pdf"
ROOT_MIRROR_PATH = REPO_ROOT / OUTPUT_PATH.name

PAGE_SIZE = (145 * mm, 210 * mm)
LEFT_MARGIN = 17 * mm
RIGHT_MARGIN = 15 * mm
TOP_MARGIN = 18 * mm
BOTTOM_MARGIN = 18 * mm


def register_fonts() -> tuple[str, str]:
    regular_candidates = [
        Path(r"C:\Windows\Fonts\malgun.ttf"),
        Path(r"C:\Windows\Fonts\malgunsl.ttf"),
    ]
    bold_candidates = [
        Path(r"C:\Windows\Fonts\malgunbd.ttf"),
        Path(r"C:\Windows\Fonts\malgun.ttf"),
    ]

    regular_path = next((path for path in regular_candidates if path.exists()), None)
    bold_path = next((path for path in bold_candidates if path.exists()), None)
    if regular_path is None or bold_path is None:
        raise FileNotFoundError("A Korean TrueType font could not be found.")

    pdfmetrics.registerFont(TTFont("BookKorean", str(regular_path)))
    pdfmetrics.registerFont(TTFont("BookKoreanBold", str(bold_path)))
    return "BookKorean", "BookKoreanBold"


class KoreanBookDocTemplate(BaseDocTemplate):
    def __init__(self, filename: str, regular_font: str, **kwargs):
        super().__init__(filename, **kwargs)
        self.regular_font = regular_font
        frame = Frame(
            LEFT_MARGIN,
            BOTTOM_MARGIN,
            PAGE_SIZE[0] - LEFT_MARGIN - RIGHT_MARGIN,
            PAGE_SIZE[1] - TOP_MARGIN - BOTTOM_MARGIN,
            id="book-frame",
        )
        self.addPageTemplates(
            [PageTemplate(id="book", frames=[frame], onPage=self.draw_page_chrome)]
        )

    def draw_page_chrome(self, canvas, doc):
        canvas.saveState()
        canvas.setTitle("류다마오의 부를 향한 여정")
        canvas.setAuthor("류신")
        if doc.page > 1:
            canvas.setStrokeColor(colors.HexColor("#B8B1A6"))
            canvas.setLineWidth(0.35)
            canvas.line(
                LEFT_MARGIN,
                PAGE_SIZE[1] - 13 * mm,
                PAGE_SIZE[0] - RIGHT_MARGIN,
                PAGE_SIZE[1] - 13 * mm,
            )
            canvas.setFillColor(colors.HexColor("#686158"))
            canvas.setFont(self.regular_font, 7.2)
            canvas.drawString(
                LEFT_MARGIN,
                PAGE_SIZE[1] - 10.8 * mm,
                "류다마오의 부를 향한 여정",
            )
            canvas.drawCentredString(PAGE_SIZE[0] / 2, 9.5 * mm, str(doc.page - 1))
        canvas.restoreState()

    def afterFlowable(self, flowable):
        if not isinstance(flowable, Paragraph):
            return
        style_name = flowable.style.name
        if style_name not in {"BookH1", "BookH2"}:
            return
        level = 0 if style_name == "BookH1" else 1
        text = flowable.getPlainText()
        self.notify("TOCEntry", (level, text, self.page))


def inline_markup(text: str) -> str:
    escaped = html.escape(text, quote=False)
    escaped = escaped.replace("&lt;br&gt;", "<br/>").replace("&lt;br/&gt;", "<br/>")
    escaped = re.sub(
        r"\[([^\]]+)\]\((https?://[^)]+)\)",
        r'<link href="\2" color="#315D73">\1</link>',
        escaped,
    )
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", escaped)
    escaped = re.sub(r"`([^`]+)`", r'<font name="BookKoreanBold">\1</font>', escaped)
    return escaped


def make_styles(regular_font: str, bold_font: str):
    base = getSampleStyleSheet()
    styles = {
        "body": ParagraphStyle(
            "BookBody",
            parent=base["BodyText"],
            fontName=regular_font,
            fontSize=9.3,
            leading=15.2,
            alignment=TA_JUSTIFY,
            textColor=colors.HexColor("#231F1A"),
            spaceAfter=5.3,
            wordWrap="CJK",
            allowWidows=0,
            allowOrphans=0,
        ),
        "center": ParagraphStyle(
            "BookCenter",
            parent=base["BodyText"],
            fontName=regular_font,
            fontSize=9.3,
            leading=15.2,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#231F1A"),
            spaceAfter=5.3,
            wordWrap="CJK",
        ),
        "quote": ParagraphStyle(
            "BookQuote",
            parent=base["BodyText"],
            fontName=regular_font,
            fontSize=8.9,
            leading=14.5,
            alignment=TA_LEFT,
            leftIndent=7 * mm,
            rightIndent=5 * mm,
            borderColor=colors.HexColor("#A79579"),
            borderWidth=0,
            borderPadding=(2 * mm, 0, 2 * mm, 3 * mm),
            textColor=colors.HexColor("#4B4339"),
            backColor=colors.HexColor("#F6F2EB"),
            spaceBefore=2 * mm,
            spaceAfter=3 * mm,
            wordWrap="CJK",
        ),
        "list": ParagraphStyle(
            "BookList",
            parent=base["BodyText"],
            fontName=regular_font,
            fontSize=9.2,
            leading=14.8,
            alignment=TA_LEFT,
            leftIndent=5 * mm,
            firstLineIndent=-3.5 * mm,
            spaceAfter=4.5,
            wordWrap="CJK",
        ),
        "h1": ParagraphStyle(
            "BookH1",
            parent=base["Heading1"],
            fontName=bold_font,
            fontSize=18,
            leading=26,
            alignment=TA_LEFT,
            textColor=colors.HexColor("#243D45"),
            spaceBefore=0,
            spaceAfter=9 * mm,
            wordWrap="CJK",
            keepWithNext=True,
        ),
        "h2": ParagraphStyle(
            "BookH2",
            parent=base["Heading2"],
            fontName=bold_font,
            fontSize=13,
            leading=19,
            textColor=colors.HexColor("#385C67"),
            spaceBefore=5 * mm,
            spaceAfter=3.5 * mm,
            wordWrap="CJK",
            keepWithNext=True,
        ),
        "h3": ParagraphStyle(
            "BookH3",
            parent=base["Heading3"],
            fontName=bold_font,
            fontSize=10.5,
            leading=16,
            textColor=colors.HexColor("#5D5040"),
            spaceBefore=4 * mm,
            spaceAfter=2 * mm,
            wordWrap="CJK",
            keepWithNext=True,
        ),
        "title": ParagraphStyle(
            "BookTitle",
            parent=base["Title"],
            fontName=bold_font,
            fontSize=20,
            leading=29,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#243D45"),
            spaceAfter=5 * mm,
            wordWrap="CJK",
        ),
        "subtitle": ParagraphStyle(
            "BookSubtitle",
            parent=base["BodyText"],
            fontName=regular_font,
            fontSize=10.5,
            leading=16,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#655D54"),
            spaceAfter=3 * mm,
            wordWrap="CJK",
        ),
        "toc_title": ParagraphStyle(
            "TocTitle",
            parent=base["Heading1"],
            fontName=bold_font,
            fontSize=18,
            leading=24,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#243D45"),
            spaceAfter=7 * mm,
        ),
    }
    return styles


def make_image(image_path: Path, max_width: float, max_height: float):
    with PILImage.open(image_path) as image_source:
        pixel_width, pixel_height = image_source.size
    scale = min(max_width / pixel_width, max_height / pixel_height, 1.0)
    rendered = Image(str(image_path), width=pixel_width * scale, height=pixel_height * scale)
    rendered.hAlign = "CENTER"
    return rendered


def markdown_to_flowables(markdown_text: str, styles: dict):
    flowables = []
    blocks = [
        block.strip()
        for block in re.split(r"(?:\r?\n){2,}", markdown_text.strip())
        if block.strip()
    ]
    centered = False
    h1_seen = False
    content_width = PAGE_SIZE[0] - LEFT_MARGIN - RIGHT_MARGIN

    for block in blocks:
        if block.startswith('<div align="center">'):
            centered = True
            continue
        if block == "</div>":
            centered = False
            continue

        heading_match = re.match(r"^(#{1,3})\s+(.+)$", block, re.S)
        if heading_match:
            level = len(heading_match.group(1))
            heading_text = inline_markup(heading_match.group(2).strip())
            if level == 1:
                if h1_seen:
                    flowables.append(PageBreak())
                h1_seen = True
                flowables.append(Paragraph(heading_text, styles["h1"]))
            elif level == 2:
                flowables.append(Paragraph(heading_text, styles["h2"]))
            else:
                flowables.append(Paragraph(heading_text, styles["h3"]))
            continue

        image_match = re.fullmatch(r"!\[([^\]]*)\]\(([^)]+)\)", block)
        if image_match:
            image_path = (REPO_ROOT / image_match.group(2)).resolve()
            if not image_path.exists():
                raise FileNotFoundError(f"Image not found: {image_path}")
            flowables.append(Spacer(1, 2 * mm))
            flowables.append(make_image(image_path, content_width, 130 * mm))
            if image_match.group(1):
                flowables.append(
                    Paragraph(inline_markup(image_match.group(1)), styles["center"])
                )
            flowables.append(Spacer(1, 2.5 * mm))
            continue

        if block.startswith(">"):
            quote_text = "<br/>".join(
                inline_markup(line.removeprefix(">").strip())
                for line in block.splitlines()
            )
            flowables.append(Paragraph(quote_text, styles["quote"]))
            continue

        block_lines = block.splitlines()
        is_list = all(
            re.match(r"^(?:[-*]|\d+[.．])\s*", line.strip()) for line in block_lines
        )
        if is_list:
            for line in block_lines:
                list_match = re.match(r"^((?:[-*]|\d+[.．]))\s*(.*)$", line.strip())
                if list_match:
                    flowables.append(
                        Paragraph(
                            f"{html.escape(list_match.group(1))}　{inline_markup(list_match.group(2))}",
                            styles["list"],
                        )
                    )
            continue

        cleaned_lines = [
            line
            for line in block_lines
            if not line.startswith("<div") and line.strip() != "</div>"
        ]
        if not cleaned_lines:
            continue
        paragraph_text = "<br/>".join(inline_markup(line) for line in cleaned_lines)
        flowables.append(
            Paragraph(paragraph_text, styles["center"] if centered else styles["body"])
        )

    return flowables


def build_pdf():
    regular_font, bold_font = register_fonts()
    styles = make_styles(regular_font, bold_font)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    doc = KoreanBookDocTemplate(
        str(OUTPUT_PATH),
        regular_font=regular_font,
        pagesize=PAGE_SIZE,
        leftMargin=LEFT_MARGIN,
        rightMargin=RIGHT_MARGIN,
        topMargin=TOP_MARGIN,
        bottomMargin=BOTTOM_MARGIN,
        title="류다마오의 부를 향한 여정",
        author="류신",
        subject="중국어 간체판에서 완역한 한국어판",
    )

    story = [
        Spacer(1, 5 * mm),
        Paragraph("류다마오의<br/>부를 향한 여정", styles["title"]),
        Paragraph("한국어판", styles["subtitle"]),
        Spacer(1, 3 * mm),
        make_image(REPO_ROOT / "assets" / "cover.png", 95 * mm, 95 * mm),
        Spacer(1, 7 * mm),
        Paragraph("류신 지음", styles["subtitle"]),
        Paragraph("중국어 간체판에서 완역", styles["subtitle"]),
        PageBreak(),
        Paragraph("목차", styles["toc_title"]),
    ]

    toc = TableOfContents()
    toc.levelStyles = [
        ParagraphStyle(
            "TocLevel1",
            fontName=bold_font,
            fontSize=9.5,
            leading=15,
            leftIndent=0,
            firstLineIndent=0,
            textColor=colors.HexColor("#2D4C55"),
            wordWrap="CJK",
        ),
        ParagraphStyle(
            "TocLevel2",
            fontName=regular_font,
            fontSize=8.3,
            leading=13,
            leftIndent=6 * mm,
            firstLineIndent=0,
            textColor=colors.HexColor("#514A42"),
            wordWrap="CJK",
        ),
    ]
    story.extend([toc, PageBreak()])
    story.extend(markdown_to_flowables(BOOK_PATH.read_text(encoding="utf-8"), styles))

    doc.multiBuild(story)
    shutil.copy2(OUTPUT_PATH, ROOT_MIRROR_PATH)
    print(f"Built {OUTPUT_PATH}")
    print(f"Mirrored {ROOT_MIRROR_PATH}")


if __name__ == "__main__":
    build_pdf()
