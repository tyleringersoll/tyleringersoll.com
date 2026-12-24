"""Build the downloadable resume from data/content.js.

Install scripts/requirements-resume.txt, then run this script from any directory.
Recent roles retain their bullets; earlier experience is condensed to its summary
and first accomplishment. The website retains the complete history.

The layout borrows from the site: slate header, cyan signal, and the date/axis/role
timeline of the resume page. All text is real text, drawn in reading order, so
applicant tracking systems can parse it.
"""
import json
import math
import re
import subprocess
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate, Flowable, Frame, NextPageTemplate, PageBreak, PageTemplate, Paragraph,
)

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / "scripts" / "fonts"
OUTPUT = ROOT / "public" / "Tyler_Ingersoll_Resume.pdf"

pdfmetrics.registerFont(TTFont("Body", FONTS / "RobotoCondensed-Regular.ttf"))
pdfmetrics.registerFont(TTFont("Body-Bold", FONTS / "RobotoCondensed-Bold.ttf"))
pdfmetrics.registerFontFamily("Body", normal="Body", bold="Body-Bold", italic="Body", boldItalic="Body-Bold")

# Signal Flow palette. ACCENT is the light-mode blue, readable as text on white;
# CYAN and CORAL are only used on slate or for shapes.
SLATE = colors.HexColor("#151a1e")
INK = colors.HexColor("#1a1f24")
MUTED = colors.HexColor("#55606b")
RULE = colors.HexColor("#d3dae0")
CHIP = colors.HexColor("#eef2f5")
ACCENT = colors.HexColor("#005780")
CYAN = colors.HexColor("#00b7ff")
CORAL = colors.HexColor("#ff6f69")

PAGE_W, PAGE_H = letter
MARGIN = 42
CONTENT_W = PAGE_W - 2 * MARGIN
HEADER_H = 118
SLIM_H = 36
AXIS_X = 76      # timeline axis, measured from the left margin
TEXT_X = 92      # role text, measured from the left margin


def style(name, size, leading, font="Body", color=INK, **extra):
    return ParagraphStyle(name, fontName=font, fontSize=size, leading=leading, textColor=color, **extra)


BODY = style("body", 9.5, 12.3, spaceAfter=2.5)
INTRO = style("intro", 10.3, 14, color=MUTED, spaceAfter=2)
BULLET = style("bullet", 9.5, 12.3, leftIndent=10, bulletIndent=1, spaceAfter=1.6)
ROLE = style("role", 10.6, 13.4, font="Body-Bold", color=ACCENT, spaceAfter=2)
DATES = style("dates", 8.5, 13.4, color=MUTED)
COMPANY = style("company", 13, 16, font="Body-Bold", spaceBefore=6, spaceAfter=3, keepWithNext=True)


def clean(text):
    text = re.sub(r"&(?!#\d+;|#x[0-9a-fA-F]+;|[a-zA-Z]+;)", "&amp;", text)
    text = text.replace("<strong>", "<b>").replace("</strong>", "</b>")
    return re.sub(r"<br\s*/?>", "<br/>", text)


def tracked(canvas, x, y, text, font, size, color, spacing, align="left"):
    """Draw letter-spaced text."""
    if align == "right":
        x -= pdfmetrics.stringWidth(text, font, size) + spacing * (len(text) - 1)
    line = canvas.beginText(x, y)
    line.setFont(font, size)
    line.setFillColor(color)
    line.setCharSpace(spacing)
    line.textOut(text)
    line.setCharSpace(0)
    canvas.drawText(line)


class Section(Flowable):
    """Letter-spaced heading with a coral tick and a hairline to the margin."""

    keepWithNext = True

    def __init__(self, text, before=10, after=8):
        super().__init__()
        self.text, self.spaceBefore, self.spaceAfter = text.upper(), before, after

    def wrap(self, width, _height):
        self.width = width
        return width, 14

    def draw(self):
        c = self.canv
        c.setFillColor(CORAL)
        c.rect(0, 2, 14, 3, stroke=0, fill=1)
        tracked(c, 22, 0, self.text, "Body-Bold", 10, INK, 1.8)
        end = 22 + pdfmetrics.stringWidth(self.text, "Body-Bold", 10) + 1.8 * len(self.text) + 8
        c.setStrokeColor(RULE)
        c.setLineWidth(0.6)
        c.line(end, 3.5, self.width, 3.5)


class Role(Flowable):
    """Dates | axis with node | title and details, like the site's timeline."""

    def __init__(self, dates, title, details, last):
        super().__init__()
        self.dates = Paragraph(clean(dates), DATES)
        self.parts = [Paragraph(clean(title), ROLE), *details]
        self.last = last
        self.gap = 3 if last else 8

    def wrap(self, width, height):
        self.width = width
        self.dates.wrap(AXIS_X - 12, height)
        inner = width - TEXT_X
        self.sizes = [part.wrap(inner, height)[1] + part.getSpaceAfter() for part in self.parts]
        self.height = sum(self.sizes) + self.gap
        return width, self.height

    def draw(self):
        c = self.canv
        node_y = self.height - 8
        c.setStrokeColor(RULE)
        c.setLineWidth(1)
        c.line(AXIS_X, node_y, AXIS_X, self.gap if self.last else -8)
        c.setFillColor(colors.white)
        c.setStrokeColor(CYAN)
        c.setLineWidth(1.6)
        c.circle(AXIS_X, node_y, 3.4, stroke=1, fill=1)
        self.dates.drawOn(c, 0, self.height - self.dates.height - 1.4)
        y = self.height
        for part, size in zip(self.parts, self.sizes):
            part.drawOn(c, TEXT_X, y - part.height)
            y -= size


class Chips(Flowable):
    """A label in the date column, then wrapping skill chips."""

    SIZE, H, PAD, GAP = 9, 14, 7, 4

    def __init__(self, label, items):
        super().__init__()
        self.label, self.items, self.spaceAfter = label, items, 6

    def wrap(self, width, _height):
        self.placed, x, row = [], TEXT_X, 0
        for item in self.items:
            w = pdfmetrics.stringWidth(item, "Body", self.SIZE) + 2 * self.PAD
            if x + w > width:
                x, row = TEXT_X, row + 1
            self.placed.append((item, x, row, w))
            x += w + self.GAP
        self.height = (row + 1) * (self.H + self.GAP) - self.GAP
        return width, self.height

    def draw(self):
        c = self.canv
        c.setFont("Body-Bold", 9.5)
        c.setFillColor(ACCENT)
        c.drawString(0, self.height - 11, self.label)
        for item, x, row, w in self.placed:
            y = self.height - self.H - row * (self.H + self.GAP)
            c.setFillColor(CHIP)
            c.roundRect(x, y, w, self.H, 3, stroke=0, fill=1)
            c.setFillColor(INK)
            c.setFont("Body", self.SIZE)
            c.drawString(x + self.PAD, y + 3.9, item)


def waveform(canvas, x0, x1, mid, height):
    """Audio-style bars: a few drum hits, each with a sharp attack and a decay."""
    hits = [(0.04, 0.45), (0.17, 0.8), (0.30, 0.5), (0.42, 1.0), (0.56, 0.55), (0.68, 0.9), (0.80, 0.5), (0.90, 0.75)]
    step = 3.6
    count = int((x1 - x0) / step)
    canvas.setLineCap(1)
    canvas.setLineWidth(1.5)
    for i in range(count):
        t = i / count
        level = max((peak * math.exp(-(t - at) * 26) for at, peak in hits if t >= at), default=0)
        level *= 0.72 + 0.28 * math.sin(i * 2.3)
        bar = max(0.8, level * height / 2)
        canvas.setStrokeColor(CYAN, alpha=0.25 + 0.7 * min(1, level))
        x = x0 + i * step
        canvas.line(x, mid - bar, x, mid + bar)
    canvas.setStrokeAlpha(1)
    canvas.setLineCap(0)


CONTACTS = [
    ("hello@tyleringersoll.com", "mailto:hello@tyleringersoll.com"),
    ("tyleringersoll.com", "https://www.tyleringersoll.com"),
    ("linkedin.com/in/tyleringersoll", "https://www.linkedin.com/in/tyleringersoll"),
    ("github.com/tyleringersoll", "https://github.com/tyleringersoll"),
]


def footer(canvas, doc):
    x = MARGIN
    for lead, label, url in [
        ("Full history: ", "tyleringersoll.com/resume", "https://www.tyleringersoll.com/resume"),
        ("Projects: ", "ingersoll.dev", "https://ingersoll.dev"),
        ("Music: ", "tyleringersolldrums.com", "https://tyleringersolldrums.com"),
    ]:
        for text, color in [(lead, MUTED), (label, ACCENT)]:
            canvas.setFont("Body", 8.5)
            canvas.setFillColor(color)
            canvas.drawString(x, 24, text)
            width = pdfmetrics.stringWidth(text, "Body", 8.5)
            if text is label:
                canvas.linkURL(url, (x, 20, x + width, 34))
            x += width
        x += 16
    canvas.setFillColor(MUTED)
    canvas.drawRightString(PAGE_W - MARGIN, 24, f"{doc.page} / 2")


def first_page(canvas, doc):
    canvas.saveState()
    canvas.setFillColor(SLATE)
    canvas.rect(0, PAGE_H - HEADER_H, PAGE_W, HEADER_H, stroke=0, fill=1)
    canvas.setFillColor(colors.white)
    canvas.setFont("Body-Bold", 38)
    canvas.drawString(MARGIN - 1, PAGE_H - 54, data["meta"]["name"])
    tracked(canvas, MARGIN, PAGE_H - 74, "SOFTWARE ENGINEERING DIRECTOR", "Body-Bold", 10, CYAN, 1.7)
    canvas.setFont("Body", 9.5)
    for i, (label, url) in enumerate(CONTACTS):
        y = PAGE_H - 31 - i * 13.8
        width = pdfmetrics.stringWidth(label, "Body", 9.5)
        canvas.setFillColor(colors.HexColor("#d5dbe1"))
        canvas.drawRightString(PAGE_W - MARGIN, y, label)
        canvas.linkURL(url, (PAGE_W - MARGIN - width, y - 3, PAGE_W - MARGIN, y + 10))
    waveform(canvas, MARGIN, PAGE_W - MARGIN, PAGE_H - 98, 28)
    footer(canvas, doc)
    canvas.restoreState()


def later_page(canvas, doc):
    canvas.saveState()
    canvas.setFillColor(SLATE)
    canvas.rect(0, PAGE_H - SLIM_H, PAGE_W, SLIM_H, stroke=0, fill=1)
    canvas.setFillColor(colors.white)
    canvas.setFont("Body-Bold", 13)
    canvas.drawString(MARGIN, PAGE_H - 23, data["meta"]["name"])
    waveform(canvas, PAGE_W - MARGIN - 150, PAGE_W - MARGIN, PAGE_H - SLIM_H / 2, 18)
    footer(canvas, doc)
    canvas.restoreState()


data = json.loads(subprocess.check_output(
    ["node", "--input-type=module", "-e",
     "import data from './data/content.js'; process.stdout.write(JSON.stringify(data.content));"],
    cwd=ROOT, text=True,
))
resume = data["resume"]
employers = [entry for entry in resume if entry.get("roles")]


def details(paragraphs):
    return [
        Paragraph(clean(p.lstrip("• ")), BULLET, bulletText="•") if p.startswith("•") else Paragraph(clean(p), BODY)
        for p in paragraphs
    ]


def employer(entry, detailed):
    story.append(Paragraph(clean(entry["heading"]), COMPANY))
    for index, role in enumerate(entry["roles"]):
        title, _, dates = role["subheading"].partition(" · ")
        content = [p for p in role["content"] if not p.startswith("<strong>Tech:")]
        if detailed and entry is employers[0] and index > 0:
            # The earlier role summaries repeat the more specific bullets below.
            content = [p for p in content if p.startswith("•")]
        if not detailed:
            # Keep the original wording, with one supporting accomplishment.
            content = content[:2]
        story.append(Role(dates, title, details(content), index == len(entry["roles"]) - 1))


story = [NextPageTemplate("later"), Paragraph(clean(resume[0]["content"][0]), INTRO), Section("Recent experience")]
for entry in employers[:2]:
    employer(entry, detailed=True)

story += [PageBreak(), Section("Earlier experience", before=0)]
for entry in employers[2:]:
    employer(entry, detailed=False)

story.append(Section("Selected skills"))
skills = next(entry["skills"] for entry in resume if entry.get("skills"))
for label, key in [("Languages", "languages"), ("Frameworks", "frameworks"), ("Architecture", "concepts")]:
    story.append(Chips(label, skills[key]))

story.append(Section("Education"))
education = next(entry for entry in resume if entry["heading"] == "Education")
school, degree, focus, *_ = education["content"][0].split("<br>")
story.append(Paragraph(f"{clean(school)} &nbsp;·&nbsp; {clean(degree)} &nbsp;·&nbsp; {clean(focus)}", BODY))


def frame(name, header):
    return Frame(MARGIN, 38, CONTENT_W, PAGE_H - header - 38 - 14, id=name,
                 leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)


doc = BaseDocTemplate(str(OUTPUT), pagesize=letter, title="Tyler Ingersoll - Resume",
                      author="Tyler Ingersoll", lang="en-US", invariant=1)
doc.addPageTemplates([
    PageTemplate(id="first", frames=[frame("first", HEADER_H)], onPage=first_page),
    PageTemplate(id="later", frames=[frame("later", SLIM_H)], onPage=later_page),
])
doc.build(story)
if doc.page != 2:
    raise SystemExit(f"Expected 2 pages, got {doc.page}. Shorten content or adjust the type sizes.")
print(OUTPUT)
