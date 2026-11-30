"""Compact branded A4 quotations rendered from saved commercial data."""
from io import BytesIO
from pathlib import Path
from decimal import Decimal
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.lib.enums import TA_RIGHT, TA_CENTER
from reportlab.lib.utils import ImageReader
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether
from app.services.quotation_terms import price_notice

GREEN = colors.HexColor("#20533f")
PURPLE = colors.HexColor("#563187")
INK = colors.HexColor("#14221e")
MUTED = colors.HexColor("#35483f")
LINE = colors.HexColor("#d9e3dc")
PALE = colors.HexColor("#edf4ef")
AMBER = colors.HexColor("#fff5df")
AMBER_LINE = colors.HexColor("#d6ac64")
AMBER_INK = colors.HexColor("#624316")
LOGO = Path(__file__).resolve().parents[1] / "static" / "images" / "logo-icon.png"

def inr(value):
    whole, fraction = f"{Decimal(str(value)):.2f}".split(".")
    tail, prefix = whole[-3:], whole[:-3]
    groups = []
    while prefix:
        groups.insert(0, prefix[-2:])
        prefix = prefix[:-2]
    return ",".join(groups + [tail]) + "." + fraction

def quotation_pdf(quote):
    p = quote.payload
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=36, rightMargin=36,
                            topMargin=98, bottomMargin=48, title=quote.number,
                            author="BEST CONTROL")
    styles = {}
    for name, font, size, leading, color, align in [
        ("body","Helvetica",9,12,INK,0),
        ("small","Helvetica",8,10.5,MUTED,0),
        ("label","Helvetica-Bold",8.5,11,GREEN,0),
        ("hsn","Helvetica-Bold",8,10.5,INK,TA_CENTER),
        ("serial","Helvetica",8,10.5,INK,TA_CENTER),
        ("bold","Helvetica-Bold",10,13,INK,0),
        ("cell","Helvetica",8,10.5,INK,0),
        ("number","Helvetica",8,10.5,INK,TA_RIGHT),
        ("head","Helvetica-Bold",7.5,10,colors.white,0),
        ("head_number","Helvetica-Bold",7.5,10,colors.white,TA_RIGHT),
        ("head_center","Helvetica-Bold",7.5,10,colors.white,TA_CENTER),
        ("total","Helvetica-Bold",11,14,colors.white,TA_RIGHT),
        ("total_label","Helvetica-Bold",10,14,colors.white,0),
        ("sign_label","Helvetica-Bold",8,11,GREEN,TA_RIGHT),
        ("sign_caption","Helvetica",8,10.5,MUTED,TA_RIGHT),
    ]:
        styles[name] = ParagraphStyle(name, fontName=font, fontSize=size, leading=leading,
                                      textColor=color, alignment=align, splitLongWords=1)
    styles["term_heading"] = ParagraphStyle("term_heading", parent=styles["bold"], fontSize=9.5, leading=12, keepWithNext=True, spaceBefore=3, spaceAfter=1)
    styles["section_heading"] = ParagraphStyle("section_heading", parent=styles["label"], keepWithNext=True, spaceAfter=3)
    styles["term_body"] = ParagraphStyle("term_body", parent=styles["body"], leading=11.5, allowWidows=0, allowOrphans=0, spaceAfter=1)
    styles["notice_label"] = ParagraphStyle("notice_label", parent=styles["label"], textColor=AMBER_INK, spaceAfter=3)
    styles["notice_body"] = ParagraphStyle("notice_body", parent=styles["term_body"], textColor=INK)
    def para(value, style="body"):
        return Paragraph(escape(str(value if value is not None else "")).replace("\n","<br/>"), styles[style])
    def block(label, data, name):
        values = [para(label,"label"),para(name,"bold")]
        for val in data:
            if val:
                values.append(para(val))
        return values
    seller, customer = p["seller"],p["customer"]
    mode = {"none":"No GST charged","intra":"Intra-state / CGST + SGST","inter":"Inter-state / IGST"}.get(p["tax_mode"],p["tax_mode"])
    meta = Table([[para("ENQUIRY","label"),para("ISSUED","label"),para("VALID UNTIL","label"),para("TAX TREATMENT","label")],
                  [para(f"BC-{quote.enquiry_id:06d}"),para(quote.issued_at.date().isoformat() if quote.issued_at else "Not issued"),
                   para(p["valid_until"]),para(mode)]],colWidths=[100,100,105,206])
    meta.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),PALE),("VALIGN",(0,0),(-1,-1),"TOP"),
                              ("TOPPADDING",(0,0),(-1,0),6),("BOTTOMPADDING",(0,-1),(-1,-1),6)]))
    parties = Table([[block("SUPPLIER",[seller.get("address"),"GSTIN: "+seller["gstin"] if seller.get("gstin") else "",
                         seller.get("email"),seller.get("phone")],"BEST CONTROL"),
                      block("PREPARED FOR",[customer.get("company"),customer.get("address"),
                         "GSTIN: "+customer["gstin"] if customer.get("gstin") else "",customer.get("email"),customer.get("phone")],customer.get("name",""))]],
                    colWidths=[255.5,255.5])
    parties.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"TOP"),("BOX",(0,0),(-1,-1),0.5,LINE),
                                  ("LINEAFTER",(0,0),(0,0),0.5,LINE),("LEFTPADDING",(0,0),(-1,-1),10),
                                  ("TOPPADDING",(0,0),(-1,-1),7),("BOTTOMPADDING",(0,0),(-1,-1),7)]))
    story=[meta,Spacer(1,8),parties,Spacer(1,10),para("PRODUCT & PRICING DETAILS","section_heading"),Spacer(1,4)]
    header=["#","Description / Model","HSN code","Qty","Unit INR","Disc %","Taxable INR","GST %","Total INR"]
    data=[[para(h, "head_center" if i in (0,2) else "head" if i==1 else "head_number") for i,h in enumerate(header)]]
    for index,item in enumerate(p["items"],1):
        description = escape(item["description"]).replace("\n", "<br/>")
        if item.get("model"):
            description += '<br/><font size="7.5" color="#35483f">Model: ' + escape(item["model"]) + '</font>'
        data.append([para(index,"serial"),Paragraph(description,styles["cell"]),para(item.get("hsn") or "—","hsn"),para(item["quantity"],"number"),
                     para(inr(item["unit_price"]),"number"),para(f"{Decimal(str(item['discount'])):.2f}","number"),
                     para(inr(item["taxable"]),"number"),para(item["gst"],"number"),para(inr(item["total"]),"number")])
    table=Table(data,colWidths=[18,151,48,29,57,33,63,33,79],repeatRows=1,hAlign="LEFT")
    table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),GREEN),("VALIGN",(0,0),(-1,-1),"TOP"),
                              ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,PALE]),
                              ("BOX",(0,0),(-1,-1),0.5,LINE),("LINEBELOW",(0,0),(-1,-1),0.35,LINE),("VALIGN",(0,0),(-1,0),"MIDDLE"),("LEFTPADDING",(0,0),(-1,-1),4),
                              ("RIGHTPADDING",(0,0),(-1,-1),4),("TOPPADDING",(0,0),(-1,-1),6),
                              ("BOTTOMPADDING",(0,0),(-1,-1),6)]))
    story += [table,Spacer(1,6)]
    # Commercial terms sit between the item table and the final financial summary.
    term_rows = [[para("COMMERCIAL TERMS","label"), ""]]
    for label,key in [("Payment","payment_terms"),("Delivery","delivery_terms"),("Additional terms","notes")]:
        if p.get(key):
            lines = [line for line in str(p[key]).splitlines() if line.strip()]
            if lines:
                term_rows.append([para(label,"label"),para("\n".join(lines),"term_body")])
    if len(term_rows) > 1:
        terms = Table(term_rows, colWidths=[90,421], repeatRows=1, splitInRow=1, hAlign="LEFT")
        terms.setStyle(TableStyle([
            ("SPAN",(0,0),(-1,0)),("BACKGROUND",(0,0),(-1,0),PALE),
            ("BOX",(0,0),(-1,-1),0.6,LINE),("LINEBELOW",(0,0),(-1,-1),0.35,LINE),
            ("LINEAFTER",(0,1),(0,-1),0.35,LINE),("VALIGN",(0,0),(-1,-1),"TOP"),
            ("LEFTPADDING",(0,0),(-1,-1),8),("RIGHTPADDING",(0,0),(-1,-1),8),
            ("TOPPADDING",(0,0),(-1,-1),4),("BOTTOMPADDING",(0,0),(-1,-1),4),
        ]))
        story += [terms,Spacer(1,8)]
    # Compact, bordered two-column breakdown. All values come from the saved payload.
    total_rows=[[para("FINANCIAL SUMMARY (INR)","label"),"","",""]]
    for left,right in [(("Subtotal","subtotal"),("CGST","cgst")),
                       (("Discount","discount_total"),("SGST","sgst")),
                       (("Taxable amount","taxable_total"),("IGST","igst"))]:
        total_rows.append([para(left[0],"small"),para(inr(p[left[1]]),"number"),
                           para(right[0],"small"),para(inr(p[right[1]]),"number")])
    total_rows.append([para("GRAND TOTAL (INR)","total_label"),"","",para(inr(p["total"]),"total")])
    totals=Table(total_rows,colWidths=[133,122.5,133,122.5],hAlign="LEFT")
    totals.setStyle(TableStyle([
        ("SPAN",(0,0),(-1,0)),("BACKGROUND",(0,0),(-1,0),PALE),
        ("SPAN",(0,-1),(2,-1)),("BACKGROUND",(0,-1),(-1,-1),GREEN),
        ("BOX",(0,0),(-1,-1),0.6,LINE),("LINEBELOW",(0,0),(-1,-2),0.35,LINE),
        ("LINEAFTER",(1,1),(1,-2),0.35,LINE),("VALIGN",(0,0),(-1,-1),"MIDDLE"),
        ("LEFTPADDING",(0,0),(-1,-1),8),("RIGHTPADDING",(0,0),(-1,-1),8),
        ("TOPPADDING",(0,0),(-1,-1),3),("BOTTOMPADDING",(0,0),(-1,-1),3),
    ]))
    story.append(KeepTogether([totals]))
    notice = price_notice(p, quote.status)
    warnings = []
    if quote.status == "draft":
        warnings.append("DRAFT ONLY — NOT AN ISSUED COMMERCIAL OFFER.")
    elif quote.status in ("expired", "rejected"):
        warnings.append("Quotation status: " + quote.status.upper() + ". Contact BEST CONTROL for current terms.")
    if notice:
        warnings.append(notice)
    signature = [Spacer(1,6),para("For BEST CONTROL","sign_label"),Spacer(1,14),
                 para("Authorized signatory","sign_caption")]
    if warnings:
        notice_box = Table([[para("PRICE VALIDITY / MARKET CONDITIONS" if notice else "IMPORTANT NOTICE","notice_label")],
                            [para("\n".join(warnings),"notice_body")]],colWidths=[511],hAlign="LEFT")
        notice_box.setStyle(TableStyle([
            ("BACKGROUND",(0,0),(-1,-1),AMBER),("BOX",(0,0),(-1,-1),0.6,AMBER_LINE),
            ("LINEBEFORE",(0,0),(0,-1),2,AMBER_LINE),("VALIGN",(0,0),(-1,-1),"TOP"),
            ("LEFTPADDING",(0,0),(-1,-1),8),("RIGHTPADDING",(0,0),(-1,-1),8),
            ("TOPPADDING",(0,0),(-1,-1),3),("BOTTOMPADDING",(0,0),(-1,-1),3),
        ]))
        story.append(KeepTogether([Spacer(1,8),notice_box,*signature]))
    else:
        story.append(KeepTogether(signature))
    def page(canvas, doc):
        w,h=A4
        canvas.saveState()
        canvas.setFillColor(GREEN)
        canvas.rect(36,h-83,w-72,2,fill=1,stroke=0)
        canvas.setFillColor(PURPLE)
        canvas.rect(36,h-83,72,2,fill=1,stroke=0)
        left=36
        if LOGO.is_file():
            try:
                image=ImageReader(str(LOGO))
                iw,ih=image.getSize()
                scale=min(46/iw,46/ih)
                canvas.drawImage(image,left,h-65,width=iw*scale,height=ih*scale,mask="auto")
                left+=54
            except (OSError,ValueError):
                pass
        canvas.setFillColor(PURPLE)
        canvas.setFont("Helvetica-Bold",23)
        canvas.drawString(left,h-42,"BEST CONTROL")
        canvas.setFillColor(MUTED)
        canvas.setFont("Helvetica-Bold",9)
        canvas.drawString(left,h-58,"WE KNIT THE POWER")
        canvas.setFillColor(GREEN)
        canvas.setFont("Helvetica-Bold",17)
        canvas.drawRightString(w-36,h-39,"QUOTATION")
        canvas.setFont("Helvetica-Bold",11)
        canvas.drawRightString(w-36,h-54,quote.number)
        if quote.status=="draft":
            canvas.setFillColor(colors.HexColor("#9a3b30"))
            canvas.setFont("Helvetica-Bold",8)
            canvas.drawRightString(w-36,h-67,"DRAFT / NOT ISSUED")
        canvas.setStrokeColor(LINE)
        canvas.line(36,36,w-36,36)
        canvas.setFillColor(MUTED)
        canvas.setFont("Helvetica",8)
        canvas.drawString(36,23,"This is a quotation, not a tax invoice.")
        canvas.drawRightString(w-36,23,f"{quote.number}  |  Page {doc.page}")
        canvas.restoreState()
    doc.build(story,onFirstPage=page,onLaterPages=page)
    return buf.getvalue()
