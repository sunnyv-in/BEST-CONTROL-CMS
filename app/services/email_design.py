"""Branded transactional HTML email with plain text and optional hosted logo."""
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid
from html import escape
from urllib.parse import urlsplit
import os
import ipaddress

TITLES = {
    "owner_alert": ("OWNER ALERT", "New website request"),
    "security": ("ACCOUNT SECURITY", "Verify your administrator email"),
    "acknowledgement": ("REQUEST RECEIVED", "Thank you for contacting us"),
    "follow_up": ("CUSTOMER COMMUNICATION", "An update from BEST CONTROL"),
    "quotation": ("COMMERCIAL QUOTATION", "Your quotation is ready"),
}

def hosted_logo_url(value):
    """Only use explicitly configured public HTTPS assets; never fetch them here."""
    try:
        url = urlsplit(value or "")
        host = (url.hostname or "").lower()
        if (url.scheme != "https" or not host or "." not in host or url.username or url.password
                or url.fragment or host == "localhost" or host.endswith((".local", ".localhost", ".internal", ".test"))
                or any(ch.isspace() or ord(ch) < 32 for ch in value)):
            return ""
        try:
            ipaddress.ip_address(host)
        except ValueError:
            return value
        return ""  # Require a real domain name rather than a literal IP.
    except ValueError:
        return ""

def email_html(subject, body, purpose="follow_up", reference="", logo_url=None, attachment_name=None, quotation_summary=None):
    kicker, title = TITLES.get(purpose, TITLES["follow_up"])
    if purpose == "acknowledgement":
        # Keep the receipt readable without remote assets, tracking or marketing copy.
        content = "".join("<p>" + escape(part).replace("\n", "<br>") + "</p>"
                          for part in body.split("\n\n") if part.strip())
        return (f'<!doctype html><html lang="en"><head><title>{escape(subject)}</title></head>'
                '<body style="font:16px/1.5 Arial,sans-serif;color:#17251f">'
                f'<h1 style="font-size:20px;color:#20533f">{title}</h1>{content}</body></html>')
    logo_url = hosted_logo_url(logo_url)
    logo = (f'<td style="padding-right:12px;"><img src="{escape(logo_url, quote=True)}" width="44" alt="BEST CONTROL logo" style="display:block;width:44px;height:auto;border:0;"></td>'
            if logo_url else "")
    summary = quotation_summary if purpose == "quotation" else None
    if summary:
        # The plain-text alternative and communication log retain the complete text.
        body = body.replace(f"Quotation total: INR {summary['total']}\nValid until: {summary['valid_until']}\n\n", "", 1)
    review = ""
    if purpose == "owner_alert":
        text, _, link = body.rpartition("\n")
        if link.startswith("https://"):
            body = text.rsplit("\n\n", 1)[0]
            review = (f'<p><a href="{escape(link, quote=True)}" style="color:#20533f;font-weight:bold">'
                      'Review request in BEST CONTROL CMS</a></p>')
    paragraphs = "".join(
        '<p style="margin:0 0 16px;line-height:1.65;overflow-wrap:anywhere;">'
        + escape(part).replace("\n", "<br>") + "</p>"
        for part in body.replace("\r\n","\n").replace("\r","\n").split("\n\n") if part.strip()
    )
    details = ""
    if reference or attachment_name or summary:
        reference_row = ('<div style="font-size:12px;color:#53675c;">Request reference</div>'
                         f'<div style="font-size:17px;font-weight:bold;color:#20533f;">{escape(reference)}</div>') if reference else ""
        summary_rows = ""
        if summary:
            summary_rows = '<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin-top:8px;">'
            for label,key in [("Quotation number","number"),("Customer","customer"),("Valid until","valid_until"),("Total (INR)","total")]:
                summary_rows += ('<tr><td style="padding:7px 8px 7px 0;border-bottom:1px solid #d9e6de;font-size:12px;color:#53675c;vertical-align:top;">'
                                 + label + '</td><td align="right" style="padding:7px 0;border-bottom:1px solid #d9e6de;font-size:14px;font-weight:bold;color:#20533f;overflow-wrap:anywhere;">'
                                 + escape(str(summary[key])) + '</td></tr>')
            summary_rows += '</table>'
        attachment_row = ('<div style="font-size:12px;color:#53675c;margin-top:8px;">Attached quotation PDF</div>'
                          f'<div style="font-weight:bold;overflow-wrap:anywhere;">{escape(attachment_name)}</div>') if attachment_name else ""
        details = ('<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="border:1px solid #d9e6de;border-radius:10px;background:#f1f7f3;margin:0 0 22px;">'
                   '<tr><td style="padding:16px;">'+reference_row+summary_rows+attachment_row+'</td></tr></table>')
    footer = ("Sign in to the CMS to reply to this customer." if purpose == "owner_alert"
              else "For questions, reply directly to this email.")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"></head>
<body style="margin:0;padding:0;background:#f0f4f1;color:#17251f;font-family:Arial,Helvetica,sans-serif;">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#f0f4f1;"><tr><td align="center" style="padding:24px 10px;">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:620px;background:#ffffff;border:1px solid #dce5df;border-radius:14px;">
<tr><td style="padding:23px 26px;border-top:5px solid #563187;">
<table role="presentation" cellspacing="0" cellpadding="0"><tr>{logo}<td>
<div style="font-size:24px;line-height:1.2;font-weight:bold;color:#563187;">BEST CONTROL</div>
<div style="font-size:11px;font-weight:bold;letter-spacing:1.2px;color:#20533f;margin-top:4px;">WE KNIT THE POWER</div></td></tr></table></td></tr>
<tr><td style="padding:24px 26px;background:#e7f1eb;border-top:1px solid #dce5df;border-bottom:1px solid #dce5df;">
<div style="font-size:11px;font-weight:bold;letter-spacing:1.4px;color:#20533f;">{kicker}</div>
<h1 style="font-size:25px;line-height:1.25;color:#173d2e;margin:9px 0 0;">{title}</h1>
<div style="font-size:13px;color:#425a4c;margin-top:8px;overflow-wrap:anywhere;">{escape(subject)}</div></td></tr>
<tr><td style="padding:25px 26px;font-size:15px;line-height:1.6;">{details}{paragraphs}{review}</td></tr>
<tr><td style="padding:18px 26px;background:#f5f8f6;border-top:1px solid #dce5df;font-size:12px;line-height:1.6;color:#425a4c;">
<strong style="color:#20533f;">BEST CONTROL</strong><br>Industrial &amp; custom transformer solutions<br>{footer}</td></tr>
</table></td></tr></table></body></html>"""

def build_email(sender, recipient, subject, body, reply_to=None, attachment=None, purpose="follow_up", reference="", quotation_summary=None):
    message = EmailMessage()
    message["From"] = formataddr(("BEST CONTROL", sender))
    message["To"] = recipient
    message["Subject"] = subject
    message["Date"] = formatdate(usegmt=True)
    message["Message-ID"] = make_msgid(domain=sender.rsplit("@",1)[-1])
    if reply_to:
        message["Reply-To"] = reply_to
    if purpose == "acknowledgement":
        message["Auto-Submitted"] = "auto-generated"
    message.set_content(body)
    # Security messages are deliberately plain text, without remote images or tracking.
    if purpose == "security":
        return message
    message.add_alternative(email_html(subject, body, purpose, reference,
                                       os.getenv("EMAIL_LOGO_URL", "").strip(),
                                       attachment[0] if attachment else None,
                                       quotation_summary=quotation_summary), subtype="html")
    if attachment:
        filename, content = attachment
        message.add_attachment(content, maintype="application", subtype="pdf", filename=filename)
    return message
