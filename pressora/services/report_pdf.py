"""Local A4 vector renderer. No names in filenames or document properties."""
from datetime import datetime
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Circle, Drawing, Line, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import (KeepTogether, LongTable, PageBreak, Paragraph, SimpleDocTemplate,
                                TableStyle)

from pressora.agent.health_reports import Kind, LIMIT, local
from pressora.agent.report_text import (distribution, exclusions, history_row, intro, metric_lines,
                                        schedule, sections)

TEAL = colors.HexColor("#00756F")
INK = colors.HexColor("#163643")
MINT = colors.HexColor("#E5F5F2")
RULE = colors.HexColor("#CEDFDF")
WIDTH = 488


def paragraph(value, heading=False, small=False):
    size = 9 if small else 14 if heading else 11
    style = ParagraphStyle("text", fontName="Helvetica-Bold" if heading else "Helvetica",
                           fontSize=size, leading=size + 4, textColor=TEAL if heading else INK,
                           spaceBefore=7 if heading else 0, spaceAfter=4, keepWithNext=heading)
    return Paragraph(escape(str(value)), style)


def scatter(m):
    points = [(datetime.fromisoformat(t).timestamp(), v) for t, v in m["points"]]
    canvas = Drawing(WIDTH, 115)
    values = [v for _, v in points]
    low, high = min(values), max(values)
    first, last = points[0][0], points[-1][0]
    for y, label in ((25, low), (97, high)) if low != high else ((61, low),):
        canvas.add(Line(48, y, WIDTH-8, y, strokeColor=RULE))
        canvas.add(String(43, y-3, f"{label:.5g}", fontSize=9, fillColor=INK, textAnchor="end"))
    for stamp, value in points:
        x = 54 + 420*(stamp-first)/(last-first) if last > first else 260
        y = 25 + 72*(value-low)/(high-low) if high > low else 61
        canvas.add(Circle(x, y, 2.6, fillColor=TEAL, strokeColor=None))
    canvas.add(String(48, 6, local(m["points"][0][0]), fontSize=9, fillColor=INK))
    if last != first:
        canvas.add(String(WIDTH-8, 6, local(m["points"][-1][0]), textAnchor="end", fontSize=9, fillColor=INK))
    return canvas


def bars(items, total):
    canvas = Drawing(WIDTH, 18*len(items)+4)
    for i, (label, value) in enumerate(items):
        y = canvas.height-17-18*i
        canvas.add(String(0, y, label, fontSize=10, fillColor=INK))
        canvas.add(Rect(125, y, 268, 9, fillColor=MINT, strokeColor=None))
        canvas.add(Rect(125, y, 268*value/total, 9, fillColor=TEAL, strokeColor=None))
        canvas.add(String(WIDTH, y, f"{value} ({100*value/total:.1f}%)", textAnchor="end",
                          fontSize=10, fillColor=INK))
    return canvas


def render(snapshot, patient):
    d = snapshot.read(patient)
    result = BytesIO()
    doc = SimpleDocTemplate(result, pagesize=A4, leftMargin=46, rightMargin=46, topMargin=80,
                            bottomMargin=62, title=d["title"], author="Pressora", invariant=1)
    professional = d["title"] == Kind.DOCTOR

    def frame(c, document):
        c.saveState()
        c.setFillColor(TEAL)
        c.setFont("Helvetica-Bold", 16)
        c.drawString(50, 799, "Pressora")
        c.setFillColor(INK)
        c.setFont("Helvetica", 9)
        c.drawRightString(545, 800, "Generated " + local(d["generated"]) + " · Asia/Amman")
        c.drawString(50, 779, d["selection"] + "  /  " + d["period"])
        c.setStrokeColor(RULE)
        c.line(50, 769, 545, 769)
        c.line(50, 50, 545, 50)
        c.drawString(50, 34, "Private health information   /   Clinical assessment unavailable")
        c.drawRightString(545, 34, f"Page {document.page}")
        c.restoreState()

    story = [paragraph(d["title"], True), paragraph(intro(d)), paragraph(exclusions(d)),
             paragraph(LIMIT), paragraph("What the readings show", True)]
    for f in d["findings"]:
        story.append(paragraph(f["text"]))
    a = d["schedule"]
    story.extend([paragraph("Measurement routine", True), paragraph(schedule(d))])
    if a["expected"]:
        story.append(bars([("Completed", a["completed"]), ("Uncompleted", a["missed"])], a["expected"]))
    story.append(paragraph("Each dot represents a recorded value. Target counts use the limits saved at the time."))
    for m in d["metrics"]:
        block = [paragraph(f"{m['label']} ({m['unit']})", True)]
        block += [paragraph(s) for s in metric_lines(m, professional)]
        if m["points"]:
            block.append(scatter(m))
        if m["comparisons"]:
            block.append(bars(distribution(m), m["comparisons"]))
        story.append(KeepTogether(block))
    for title, lines in sections(d):
        story += [paragraph(title, True), *[paragraph(s) for s in lines]]
    if professional and d["history"]:
        header = ["Local date and time", "Systolic (mmHg)", "Diastolic (mmHg)", "Pulse (bpm)"]
        widths = [102, 130, 130, 126]

        def cell(text, width):
            if stringWidth(text, "Helvetica", 9) <= width - 12:
                return text
            return paragraph(text, small=True)

        # Bound the amount of remaining table data ReportLab copies on each split.
        for offset in range(0, len(d["history"]), 300):
            rows = [header]
            for row in d["history"][offset:offset+300]:
                rows.append([cell(c, w) for c, w in zip(history_row(row), widths)])
            table = LongTable(rows, colWidths=widths, repeatRows=1, splitByRow=1)
            table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), MINT),
                                       ("FONT", (0, 0), (-1, -1), "Helvetica", 9, 13),
                                       ("TEXTCOLOR", (0, 0), (-1, -1), INK),
                                       ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                       ("LINEBELOW", (0, 0), (-1, -1), .5, RULE)]))
            story.extend([PageBreak(), paragraph("Eligible readings and archived targets", True), table])
    doc.build(story, onFirstPage=frame, onLaterPages=frame)
    return result.getvalue()


def save_new(path, content):
    path = Path(path)
    if path.suffix.lower() != ".pdf":
        path = Path(str(path) + ".pdf")
    with path.open("xb") as output:
        try:
            output.write(content)
            output.flush()
        except OSError:
            output.close()
            path.unlink(missing_ok=True)
            raise
    return path

