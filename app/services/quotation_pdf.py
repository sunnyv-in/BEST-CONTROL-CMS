"""Render a private commercial quotation from its saved snapshot."""
from io import BytesIO
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.lib.enums import TA_RIGHT
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

def quotation_pdf(quote):
    p = quote.payload
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=36, rightMargin=36,
                            topMargin=36, bottomMargin=40, title=quote.number)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="Cell", fontName="Helvetica", fontSize=8.5, leading=11))
    styles.add(ParagraphStyle(name="Money", parent=styles["Cell"], alignment=TA_RIGHT))
    def para(value, style="BodyText"):
        return Paragraph(escape(str(value or "")).replace("\n", "<br/>"), styles[style])
    story = [para("BEST CONTROL", "Title"), para("WE KNIT THE POWER"),
             para("COMMERCIAL QUOTATION" + (" — DRAFT / NOT ISSUED" if quote.status == "draft" else ""), "Heading2"),
             para(f"{quote.number} | Enquiry BC-{quote.enquiry_id:06d}"),
             para(f"Issued: {quote.issued_at.date().isoformat() if quote.issued_at else 'Not issued'} | Valid until: {p['valid_until']}"),
             Spacer(1, 10)]
    seller = p["seller"]
    customer = p["customer"]
    story += [para("Supplier", "Heading3"), para(seller.get("address")), para(seller.get("email")),
              para(seller.get("phone")), para("GSTIN: " + seller["gstin"]) if seller.get("gstin") else Spacer(1, 1),
              para("Prepared for", "Heading3"), para(customer["name"]), para(customer.get("company")),
              para(customer["email"]), para(customer.get("address")), para("GSTIN: " + customer["gstin"]) if customer.get("gstin") else Spacer(1, 1),
              Spacer(1, 12)]
    header = ["Item / model / HSN", "Qty", "Unit INR", "Disc %", "GST %", "Total INR"]
    data = [[para(h, "Cell") for h in header]]
    for item in p["items"]:
        desc = "\n".join(filter(None, [item["description"], item["model"], "HSN " + item["hsn"] if item["hsn"] else ""]))
        data.append([para(desc,"Cell"), para(item["quantity"],"Money"), para(item["unit_price"],"Money"),
                     para(item["discount"],"Money"), para(item["gst"],"Money"), para(item["total"],"Money")])
    table = Table(data, colWidths=[182,44,83,47,47,120], repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#dcebe1")),
        ("VALIGN",(0,0),(-1,-1),"TOP"),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#f5f7f5")]),
        ("LINEBELOW",(0,0),(-1,-1),0.3,colors.HexColor("#cdd9d0")),("TOPPADDING",(0,0),(-1,-1),8),
        ("BOTTOMPADDING",(0,0),(-1,-1),8)]))
    story += [table,Spacer(1,12)]
    for label, key in [("Subtotal","subtotal"),("Discount","discount_total"),("Taxable amount","taxable_total"),
                       ("CGST","cgst"),("SGST","sgst"),("IGST","igst"),("Grand total (INR)","total")]:
        story.append(para(f"{label}: INR {p[key]}", "Heading3" if key=="total" else "BodyText"))
    for label, key in [("Payment terms","payment_terms"),("Delivery terms","delivery_terms"),("Additional terms","notes")]:
        if p.get(key):
            story += [para(label,"Heading3"),para(p[key])]
    story += [Spacer(1,10),para("This is a quotation, not a tax invoice.")]
    doc.build(story)
    return buf.getvalue()
