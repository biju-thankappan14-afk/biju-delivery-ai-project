"""Export approved/reviewable Markdown reports to PDF and DOCX."""
from io import BytesIO
import re


def markdown_to_docx(markdown_text, title="DeliveryPilot AI Report"):
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Inches(0.65)
    section.bottom_margin = Inches(0.65)
    styles = doc.styles
    styles['Normal'].font.name = 'Aptos'
    styles['Normal'].font.size = Pt(9)
    styles['Title'].font.color.rgb = RGBColor(16, 42, 67)
    lines = markdown_text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line:
            i += 1; continue
        if line.startswith('|'):
            table_lines = []
            while i < len(lines) and lines[i].strip().startswith('|'):
                table_lines.append(lines[i].strip()); i += 1
            rows = []
            for raw in table_lines:
                cells = [c.strip() for c in raw.strip('|').split('|')]
                if all(re.fullmatch(r':?-{2,}:?', c or '-') for c in cells):
                    continue
                rows.append(cells)
            if rows:
                width = max(len(r) for r in rows)
                table = doc.add_table(rows=1, cols=width)
                table.style = 'Light Shading Accent 1'
                for j, value in enumerate(rows[0]): table.rows[0].cells[j].text = value
                for row in rows[1:]:
                    cells = table.add_row().cells
                    for j in range(width): cells[j].text = row[j] if j < len(row) else ''
            continue
        if line.startswith('# '): doc.add_heading(line[2:], 0)
        elif line.startswith('## '): doc.add_heading(line[3:], 1)
        elif line.startswith('### '): doc.add_heading(line[4:], 2)
        elif line.startswith('- ') or line.startswith('* '): doc.add_paragraph(line[2:], style='List Bullet')
        elif re.match(r'^\d+\.\s', line): doc.add_paragraph(re.sub(r'^\d+\.\s', '', line), style='List Number')
        elif line.startswith('> '): doc.add_paragraph(line[2:], style='Quote')
        else:
            clean = re.sub(r'\*\*(.*?)\*\*', r'\1', line)
            clean = re.sub(r'`(.*?)`', r'\1', clean)
            doc.add_paragraph(clean)
        i += 1
    output = BytesIO(); doc.save(output); return output.getvalue()


def markdown_to_pdf(markdown_text, title="DeliveryPilot AI Report"):
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, ListFlowable, ListItem
    from xml.sax.saxutils import escape
    output = BytesIO()
    doc = SimpleDocTemplate(output, pagesize=A4, rightMargin=17*mm, leftMargin=17*mm, topMargin=17*mm, bottomMargin=17*mm)
    base = getSampleStyleSheet()
    base.add(ParagraphStyle(name='DPTitle', parent=base['Title'], textColor=colors.HexColor('#102A43'), fontSize=21, leading=25, alignment=TA_LEFT, spaceAfter=12))
    base.add(ParagraphStyle(name='DPH2', parent=base['Heading2'], textColor=colors.HexColor('#243B53'), fontSize=13, leading=16, spaceBefore=10, spaceAfter=5))
    base.add(ParagraphStyle(name='DPBody', parent=base['BodyText'], fontSize=8.7, leading=12, spaceAfter=5))
    story=[]; lines=markdown_text.splitlines(); i=0
    while i < len(lines):
        line=lines[i].strip()
        if not line: i+=1; continue
        if line.startswith('|'):
            raw=[]
            while i<len(lines) and lines[i].strip().startswith('|'):
                raw.append(lines[i].strip()); i+=1
            data=[]
            for r in raw:
                cells=[c.strip() for c in r.strip('|').split('|')]
                if all(re.fullmatch(r':?-{2,}:?', c or '-') for c in cells): continue
                data.append([Paragraph(escape(c), base['DPBody']) for c in cells])
            if data:
                cols=max(len(r) for r in data); data=[r+[Paragraph('',base['DPBody'])]*(cols-len(r)) for r in data]
                t=Table(data, repeatRows=1, hAlign='LEFT')
                t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#D9E2EC')),('TEXTCOLOR',(0,0),(-1,0),colors.HexColor('#102A43')),('GRID',(0,0),(-1,-1),0.35,colors.HexColor('#BCCCDC')),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),5),('RIGHTPADDING',(0,0),(-1,-1),5),('TOPPADDING',(0,0),(-1,-1),4),('BOTTOMPADDING',(0,0),(-1,-1),4)]))
                story.extend([t,Spacer(1,7)])
            continue
        if line.startswith('# '): story.append(Paragraph(escape(line[2:]),base['DPTitle']))
        elif line.startswith('## '): story.append(Paragraph(escape(line[3:]),base['DPH2']))
        elif line.startswith('### '): story.append(Paragraph(escape(line[4:]),base['Heading3']))
        elif line.startswith(('- ','* ')): story.append(Paragraph('• '+escape(line[2:]),base['DPBody']))
        elif re.match(r'^\d+\.\s',line): story.append(Paragraph(escape(line),base['DPBody']))
        else:
            clean=escape(line).replace('&lt;br/&gt;',' ')
            clean=re.sub(r'\*\*(.*?)\*\*',r'<b>\1</b>',clean)
            clean=re.sub(r'\*(.*?)\*',r'<i>\1</i>',clean)
            story.append(Paragraph(clean,base['DPBody']))
        i+=1
    doc.build(story)
    return output.getvalue()
