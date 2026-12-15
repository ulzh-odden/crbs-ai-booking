# -*- coding: utf-8 -*-
"""共用 docx 排版工具（青岛科技大学实验报告风格）"""
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

HEI, SONG = "黑体", "宋体"
GRAY = RGBColor(0x59, 0x59, 0x59)


class Doc:
    def __init__(self):
        self.doc = Document()
        sec = self.doc.sections[0]
        sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
        sec.left_margin, sec.right_margin = Cm(2.6), Cm(2.4)
        sec.top_margin, sec.bottom_margin = Cm(2.4), Cm(2.2)
        st = self.doc.styles["Normal"]
        st.font.name = SONG
        st.font.size = Pt(10.5)
        st.element.rPr.rFonts.set(qn("w:eastAsia"), SONG)

    # ---------------- 基础 ----------------
    def run(self, para, text, font=SONG, size=10.5, bold=False, color=None):
        r = para.add_run(text)
        r.font.name = font
        r.font.size = Pt(size)
        r.bold = bold
        r._element.rPr.rFonts.set(qn("w:eastAsia"), font)
        if color is not None:
            r.font.color.rgb = color
        return r

    def p(self, text="", font=SONG, size=10.5, bold=False, align=None, space_after=3,
          space_before=0, color=None, indent=False):
        para = self.doc.add_paragraph()
        if align == "center":
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif align == "right":
            para.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        para.paragraph_format.space_after = Pt(space_after)
        para.paragraph_format.space_before = Pt(space_before)
        para.paragraph_format.line_spacing = 1.28
        if indent:
            para.paragraph_format.first_line_indent = Pt(size * 2)
        self.run(para, text, font, size, bold, color)
        return para

    def title(self, text):
        return self.p(text, HEI, 18, True, "center", space_after=6, space_before=10)

    def subtitle(self, text):
        return self.p(text, HEI, 12, False, "center", space_after=8)

    def h1(self, text):
        return self.p(text, HEI, 14, True, space_before=12, space_after=6)

    def h2(self, text):
        return self.p(text, HEI, 12, True, space_before=8, space_after=4)

    def body(self, text):
        return self.p(text, SONG, 10.5, indent=True)

    def bullet(self, text):
        para = self.doc.add_paragraph()
        para.paragraph_format.space_after = Pt(2)
        para.paragraph_format.line_spacing = 1.28
        para.paragraph_format.left_indent = Pt(21)
        para.paragraph_format.first_line_indent = Pt(-10.5)
        self.run(para, text)

    def caption(self, text):
        return self.p(text, SONG, 9, True, "center", space_before=4, space_after=2)

    def note(self, text):
        return self.p(text, SONG, 8.5, color=GRAY, space_after=6)

    def page_break(self):
        self.doc.add_page_break()

    # ---------------- 表格 ----------------
    def table(self, headers, rows, font_size=9, widths=None, align_center=True):
        t = self.doc.add_table(rows=1, cols=len(headers))
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        trPr = t.rows[0]._tr.get_or_add_trPr()
        th = OxmlElement("w:tblHeader")
        th.set(qn("w:val"), "true")
        trPr.append(th)
        for i, htext in enumerate(headers):
            cell = t.rows[0].cells[i]
            cell.text = ""
            para = cell.paragraphs[0]
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            para.paragraph_format.space_after = Pt(1)
            self.run(para, str(htext), SONG, font_size, True)
        for row in rows:
            cells = t.add_row().cells
            for i, val in enumerate(row):
                cells[i].text = ""
                para = cells[i].paragraphs[0]
                para.paragraph_format.space_after = Pt(1)
                para.paragraph_format.line_spacing = 1.1
                if align_center and len(str(val)) <= 12:
                    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
                self.run(para, str(val), SONG, font_size)
        if widths:
            for i, w in enumerate(widths):
                t.columns[i].width = Cm(w)
                for row in t.rows:
                    row.cells[i].width = Cm(w)
        return t

    def cover_info(self, rows, widths=(2.6, 5.4, 2.6, 5.2)):
        t = self.doc.add_table(rows=len(rows), cols=4)
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        for r, row in enumerate(rows):
            for c, val in enumerate(row):
                cell = t.rows[r].cells[c]
                cell.text = ""
                para = cell.paragraphs[0]
                para.alignment = WD_ALIGN_PARAGRAPH.CENTER
                para.paragraph_format.space_after = Pt(1)
                self.run(para, str(val), SONG, 10, c % 2 == 0)
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
        return t

    def save(self, path):
        self.doc.save(path)
        return path
