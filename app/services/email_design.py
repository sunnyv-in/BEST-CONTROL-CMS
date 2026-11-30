"""Branded transactional HTML email, with a plain-text alternative and embedded logo."""
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from html import escape
from pathlib import Path

LOGO = Path(__file__).resolve().parents[1] / "static" / "images" / "logo-icon.png"

TITLES = {
    "acknowledgement": ("REQUEST RECEIVED", "Thank you for contacting us"),
    "follow_up": ("CUSTOMER COMMUNICATION", "An update from BEST CONTROL"),
    "quotation": ("COMMERCIAL QUOTATION", "Your quotation is ready"),
}

def email_html(subject, body, purpose="follow_up", reference="", logo_cid=None, attachment_name=None):
    kicker, title = TITLES.get(purpose, TITLES["follow_up"])
    logo = (f'<img src="cid:{escape(logo_cid, quote=True)}" width="44" alt="BEST CONTROL logo" style="display:block;width:44px;height:auto;border:0;">'
            if logo_cid else "")
    paragraphs = "".join(
        '<p style="margin:0 0 16px;line-height:1.65;overflow-wrap:anywhere;">'
        + escape(part).replace("\n", "<br>") + "</p>"
        for part in body.replace("\r\n","\n").replace("\r","\n").split("\n\n") if part.strip()
    )
    details = ""
    if reference or attachment_name:
        reference_row = ('<div style="font-size:12px;color:#53675c;">Request reference</div>'
                         f'<div style="font-size:17px;font-weight:bold;color:#20533f;">{escape(reference)}</div>') if reference else ""
        attachment_row = ('<div style="font-size:12px;color:#53675c;margin-top:8px;">Attached quotation PDF</div>'
                          f'<div style="font-weight:bold;overflow-wrap:anywhere;">{escape(attachment_name)}</div>') if attachment_name else ""
        details = ('<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="border:1px solid #d9e6de;border-radius:10px;background:#f1f7f3;margin:0 0 22px;">'
                   '<tr><td style="padding:16px;">'+reference_row+attachment_row+'</td></tr></table>')
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"></head>
<body style="margin:0;padding:0;background:#f0f4f1;color:#17251f;font-family:Arial,Helvetica,sans-serif;">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#f0f4f1;"><tr><td align="center" style="padding:24px 10px;">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:620px;background:#ffffff;border:1px solid #dce5df;border-radius:14px;">
<tr><td style="padding:23px 26px;border-top:5px solid #563187;">
<table role="presentation" cellspacing="0" cellpadding="0"><tr><td style="padding-right:12px;">{logo}</td><td>
<div style="font-size:24px;line-height:1.2;font-weight:bold;color:#563187;">BEST CONTROL</div>
<div style="font-size:11px;font-weight:bold;letter-spacing:1.2px;color:#20533f;margin-top:4px;">WE KNIT THE POWER</div></td></tr></table></td></tr>
<tr><td style="padding:24px 26px;background:#e7f1eb;border-top:1px solid #dce5df;border-bottom:1px solid #dce5df;">
<div style="font-size:11px;font-weight:bold;letter-spacing:1.4px;color:#20533f;">{kicker}</div>
<h1 style="font-size:25px;line-height:1.25;color:#173d2e;margin:9px 0 0;">{title}</h1>
<div style="font-size:13px;color:#425a4c;margin-top:8px;overflow-wrap:anywhere;">{escape(subject)}</div></td></tr>
<tr><td style="padding:25px 26px;font-size:15px;line-height:1.6;">{details}{paragraphs}</td></tr>
<tr><td style="padding:18px 26px;background:#f5f8f6;border-top:1px solid #dce5df;font-size:12px;line-height:1.6;color:#425a4c;">
<strong style="color:#20533f;">BEST CONTROL</strong><br>Industrial &amp; custom transformer solutions<br>For questions, reply directly to this email.</td></tr>
</table></td></tr></table></body></html>"""

def build_email(sender, recipient, subject, body, reply_to=None, attachment=None, purpose="follow_up", reference=""):
    message = EmailMessage()
    message["From"] = formataddr(("BEST CONTROL", sender))
    message["To"] = recipient
    message["Subject"] = subject
    if reply_to:
        message["Reply-To"] = reply_to
    message.set_content(body)
    try:
        logo = LOGO.read_bytes()
    except OSError:
        logo = None
    cid = make_msgid(domain="bestcontrol.local") if logo else None
    message.add_alternative(email_html(subject, body, purpose, reference,
                                       cid[1:-1] if cid else None, attachment[0] if attachment else None), subtype="html")
    if logo:
        message.get_payload()[-1].add_related(logo, maintype="image", subtype="png", cid=cid, disposition="inline", filename="best-control-logo.png")
    if attachment:
        filename, content = attachment
        message.add_attachment(content, maintype="application", subtype="pdf", filename=filename)
    return message
