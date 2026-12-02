import sys
from docx import Document
from docx.shared import Pt, RGBColor, Cm
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
p = sys.argv[1]; d = Document(p)
for s in d.sections: s.left_margin = s.right_margin = Cm(2); s.top_margin = s.bottom_margin = Cm(2)
for name, size, col in [('Normal',10.5,None),('Body Text',10.5,None),('First Paragraph',10.5,None),('Compact',9.5,None),('Heading 1',18,(0x0b,0x3b,0x5a)),('Heading 2',14,(0x0b,0x6e,0x99)),('Title',26,(0x0b,0x3b,0x5a)),('Subtitle',13,(0x47,0x55,0x69))]:
    try:
        st = d.styles[name]; st.font.name = 'Calibri'; st.font.size = Pt(size)
        if col: st.font.color.rgb = RGBColor(*col)
    except KeyError: pass
for t in d.tables:
    b = OxmlElement('w:tblBorders')
    for e in ('top','left','bottom','right','insideH','insideV'):
        x = OxmlElement(f'w:{e}'); x.set(qn('w:val'),'single'); x.set(qn('w:sz'),'4'); x.set(qn('w:color'),'B8C4D4'); b.append(x)
    t._tbl.tblPr.append(b)
    for c in t.rows[0].cells:
        sh = OxmlElement('w:shd'); sh.set(qn('w:val'),'clear'); sh.set(qn('w:fill'),'0B6E99'); c._tc.get_or_add_tcPr().append(sh)
        for para in c.paragraphs:
            for r in para.runs: r.font.color.rgb = RGBColor(255,255,255); r.font.bold = True
    for row in t.rows:
        for c in row.cells:
            for para in c.paragraphs:
                for r in para.runs: r.font.size = Pt(9)
d.save(p)
