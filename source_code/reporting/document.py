"""Native Word layout, source links, footnotes and unmodified screenshot crops."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.opc.packuri import PackURI
from docx.opc.part import Part
from docx.shared import Inches, Pt, RGBColor
from lxml import etree
from PIL import Image


def font(run, size=None, bold=False, italic=False):
    run.font.name="Times New Roman"
    run.font.bold=bold;run.font.italic=italic
    if size is not None:run.font.size=Pt(size)
    props=run._r.get_or_add_rPr()
    fonts=props.find(qn("w:rFonts"))
    if fonts is None:fonts=OxmlElement("w:rFonts");props.insert(0,fonts)
    for key in ["asciiTheme","hAnsiTheme","eastAsiaTheme","cstheme"]:fonts.attrib.pop(qn("w:"+key),None)
    for key in ["ascii","hAnsi","cs"]:fonts.set(qn("w:"+key),"Times New Roman")
    fonts.set(qn("w:eastAsia"),"PingFang SC")
    return run


class Paper:
    def __init__(self, identity):
        self.doc=Document();self.notes=[];self.table_count=0
        section=self.doc.sections[0]
        section.page_width=Inches(8.5);section.page_height=Inches(11)
        section.top_margin=section.bottom_margin=section.left_margin=section.right_margin=Inches(1)
        section.header_distance=section.footer_distance=Inches(.45)
        for name in ["Normal","Title","Subtitle","Heading 1","Heading 2","Caption","Header","Footer"]:
            style=self.doc.styles[name];style.font.name="Times New Roman";style.font.color.rgb=RGBColor(0,0,0)
            rpr=style.element.get_or_add_rPr();fonts=rpr.find(qn("w:rFonts"))
            if fonts is None:fonts=OxmlElement("w:rFonts");rpr.insert(0,fonts)
            for key in list(fonts.attrib):
                if "Theme" in key or "theme" in key:del fonts.attrib[key]
            fonts.set(qn("w:ascii"),"Times New Roman");fonts.set(qn("w:hAnsi"),"Times New Roman");fonts.set(qn("w:eastAsia"),"PingFang SC")
        normal=self.doc.styles["Normal"];normal.font.size=Pt(12)
        normal.paragraph_format.line_spacing=1.1;normal.paragraph_format.space_after=Pt(6)
        normal.paragraph_format.widow_control=True
        for name,size in [("Title",18),("Subtitle",13),("Heading 1",15),("Heading 2",12.5),("Caption",9.5),("Header",9),("Footer",9)]:
            style=self.doc.styles[name];style.font.size=Pt(size)
            style.paragraph_format.space_before=Pt(12 if name=="Heading 1" else 6 if name=="Heading 2" else 0)
            style.paragraph_format.space_after=Pt(6)
            if name.startswith("Heading"):style.paragraph_format.keep_with_next=True
        self.doc.styles["Title"].font.bold=True
        self.doc.styles["Subtitle"].font.italic=False
        self.doc.styles["Caption"].paragraph_format.line_spacing=1
        self.doc.styles["Caption"].paragraph_format.keep_with_next=False
        for border in self.doc.styles["Title"].element.xpath('./w:pPr/w:pBdr/w:bottom'):border.set(qn('w:val'),'nil')
        header=section.header.paragraphs[0];font(header.add_run("MiniMind-Travel"),9)
        footer=section.footer.paragraphs[0];font(footer.add_run("IERG4320 / IEMS5726A, 2026-27"),9)
        tab=OxmlElement("w:ptab")
        for key,value in [("alignment","right"),("relativeTo","margin"),("leader","none")]:tab.set(qn("w:"+key),value)
        footer.add_run()._r.append(tab)
        field=OxmlElement("w:fldSimple");field.set(qn("w:instr"),"PAGE");footer._p.append(field)
        props=self.doc.core_properties
        props.title="MiniMind-Travel: Local day-trip planning through supervised fine-tuning"
        props.author=identity["name"];props.last_modified_by=identity["name"]
        props.subject="Data Science in Practice course project"
        props.keywords="travel planning, supervised fine-tuning, data preprocessing, local deployment"
        props.comments="";props.category="Course report"
        props.created=props.modified=datetime.now(timezone.utc)
        self.note_root=OxmlElement("w:footnotes")
        for identifier,kind in [(-1,"separator"),(0,"continuationSeparator")]:
            note=OxmlElement("w:footnote");note.set(qn("w:id"),str(identifier));note.set(qn("w:type"),kind)
            p=OxmlElement("w:p");r=OxmlElement("w:r");r.append(OxmlElement("w:"+kind));p.append(r);note.append(p);self.note_root.append(note)
        self.note_part=Part(PackURI("/word/footnotes.xml"),"application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml",b"",self.doc.part.package)
        self.doc.part.relate_to(self.note_part,RT.FOOTNOTES)
        from docx.enum.style import WD_STYLE_TYPE
        if "Footnote Text" not in self.doc.styles:self.doc.styles.add_style("Footnote Text",WD_STYLE_TYPE.PARAGRAPH)
        style=self.doc.styles["Footnote Text"];style.font.name="Times New Roman";style.font.size=Pt(9)
        style.paragraph_format.line_spacing=1;style.paragraph_format.space_after=Pt(0)

    def heading(self,text,level=1,new_page=False):
        p=self.doc.add_paragraph(style=f"Heading {level}")
        p.paragraph_format.page_break_before=new_page
        font(p.add_run(text),bold=True)
        return p

    def p(self,text,note=None,size=None):
        p=self.doc.add_paragraph();font(p.add_run(text),size)
        if note:self.note(p,**note)
        return p

    def note(self,paragraph,text,title,url):
        identifier=len(self.notes)+1
        run=font(paragraph.add_run(),9)
        run.font.superscript=True
        ref=OxmlElement("w:footnoteReference");ref.set(qn("w:id"),str(identifier));run._r.append(ref)
        note=OxmlElement("w:footnote");note.set(qn("w:id"),str(identifier))
        p=OxmlElement("w:p");ppr=OxmlElement("w:pPr");style=OxmlElement("w:pStyle");style.set(qn("w:val"),"FootnoteText");ppr.append(style);p.append(ppr)
        r=OxmlElement("w:r");rp=OxmlElement("w:rPr");va=OxmlElement("w:vertAlign");va.set(qn("w:val"),"superscript");rp.append(va);r.append(rp);r.append(OxmlElement("w:footnoteRef"));p.append(r)
        def text_run(value):
            r=OxmlElement("w:r");t=OxmlElement("w:t");t.set(qn("xml:space"),"preserve");t.text=value;r.append(t);return r
        p.append(text_run(" "+text+" "))
        link=OxmlElement("w:hyperlink");link.set(qn("r:id"),self.note_part.relate_to(url,RT.HYPERLINK,is_external=True))
        r=text_run(title);rp=OxmlElement("w:rPr");color=OxmlElement("w:color");color.set(qn("w:val"),"1F4E79");rp.append(color);r.insert(0,rp);link.append(r);p.append(link)
        note.append(p);self.note_root.append(note);self.notes.append({"id":identifier,"text":text,"title":title,"url":url})

    def table(self,headers,rows,widths=None,size=10.5,caption=None):
        self.table_count+=1
        if caption:
            p=self.doc.add_paragraph(style="Caption");p.paragraph_format.keep_with_next=True
            font(p.add_run(f"Table {self.table_count}. {caption}"),9.5,italic=True)
        table=self.doc.add_table(rows=1,cols=len(headers));table.autofit=False
        widths=widths or [6.5/len(headers)]*len(headers)
        for col,width in zip(table.columns,widths):col.width=Inches(width)
        properties=table._tbl.tblPr
        borders=OxmlElement("w:tblBorders")
        for edge in ["top","left","bottom","right","insideH","insideV"]:
            border=OxmlElement("w:"+edge)
            for key,value in [("val","single"),("sz","4"),("color","D9D9D9")]:border.set(qn("w:"+key),value)
            borders.append(border)
        properties.append(borders)
        margins=OxmlElement("w:tblCellMar")
        for edge in ["top","left","bottom","right"]:
            element=OxmlElement("w:"+edge);element.set(qn("w:w"),"65");element.set(qn("w:type"),"dxa");margins.append(element)
        properties.append(margins)
        trpr=table.rows[0]._tr.get_or_add_trPr();trpr.append(OxmlElement("w:tblHeader"))
        for i,values in enumerate([headers]+list(rows)):
            row=table.rows[0] if i==0 else table.add_row()
            row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
            for j,(cell,value) in enumerate(zip(row.cells,values)):
                cell.width=Inches(widths[j]);cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
                p=cell.paragraphs[0];p.paragraph_format.space_after=Pt(0);p.paragraph_format.space_before=Pt(0);p.paragraph_format.line_spacing=1
                p.paragraph_format.keep_with_next=i==0
                font(p.add_run(str(value)),size,bold=i==0)
                if i==0:
                    shade=OxmlElement("w:shd");shade.set(qn("w:fill"),"EFEFEF");cell._tc.get_or_add_tcPr().append(shade)
        return table

    def picture(self,path,caption,width=6.5,crop=None):
        p=self.doc.add_paragraph();p.paragraph_format.space_after=Pt(0);p.paragraph_format.keep_with_next=True
        run=p.add_run();shape=run.add_picture(str(path),width=Inches(width))
        if crop:
            with Image.open(path) as image:original_w,original_h=image.size
            x,y,w,h=crop
            assert x>=0 and y>=0 and x+w<=original_w and y+h<=original_h
            shape.height=Inches(width*h/w)
            blip=shape._inline.graphic.graphicData.pic.blipFill
            rect=OxmlElement("a:srcRect")
            for key,value in [("l",x/original_w),("t",y/original_h),("r",(original_w-x-w)/original_w),("b",(original_h-y-h)/original_h)]:rect.set(key,str(round(value*100000)))
            blip.insert(1,rect)
        p=self.doc.add_paragraph(style="Caption");font(p.add_run(caption),9.5,italic=True)
        return p

    def ref(self,text,label,url):
        p=self.doc.add_paragraph();p.paragraph_format.space_after=Pt(4);p.paragraph_format.line_spacing=1
        font(p.add_run(text+" "),10)
        link=OxmlElement("w:hyperlink");link.set(qn("r:id"),self.doc.part.relate_to(url,RT.HYPERLINK,is_external=True))
        r=OxmlElement("w:r");pr=OxmlElement("w:rPr");f=OxmlElement("w:rFonts");f.set(qn("w:ascii"),"Times New Roman");f.set(qn("w:hAnsi"),"Times New Roman");pr.append(f);s=OxmlElement("w:sz");s.set(qn("w:val"),"20");pr.append(s);r.append(pr);t=OxmlElement("w:t");t.text=label;r.append(t);link.append(r);p._p.append(link)
        return p

    def save(self,path):
        self.note_part._blob=etree.tostring(self.note_root,encoding="UTF-8",xml_declaration=True,standalone=True)
        self.doc.save(path)
