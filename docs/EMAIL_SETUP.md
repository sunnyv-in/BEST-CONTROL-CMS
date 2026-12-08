# Customer communication setup

After backing up the database, pull development/website and run:
    python -m flask --app app.py db heads
    python -m flask --app app.py db upgrade

Migration bc2026113005 introduced this feature. Apply all later migrations too. The migration adds communication history and nullable quotation consent timestamps. Existing messages are not emailed automatically.

Configure your chosen SMTP provider using the local .env file (already ignored by Git) or environment variables:
    SMTP_HOST=your-provider-smtp-host
    SMTP_PORT=587
    SMTP_USERNAME=your-sending-account
    SMTP_PASSWORD=your-provider-issued-credential
    SMTP_FROM=your-verified-sender-email
    SMTP_REPLY_TO=your-monitored-reply-email

Port 587 uses required STARTTLS; port 465 uses implicit TLS. Use the verified sender and credentials provided by your email provider. Do not paste secrets into chats, screenshots or GitHub. Configure the provider's SPF/DKIM/DMARC as appropriate for your domain before production. Do not enable automatic mail to real customers until the sender is verified and production rate limits are in place.

Restart Flask. Submit a contact form and quotation request using an email address you control. Check acknowledgement history and actual inbox/spam folder. In Admin > Contact messages or Quotation enquiries, open a request, compose an email, and send to the recorded address. SMTP acceptance is not final delivery. A failed or pending result may be ambiguous; verify before resending. The acknowledgement and owner alerts are recorded with the request and sent after commit. See [two-inbox setup and recovery](OWNER_ALERTS.md). Limits: up to five acknowledgement attempts per address and 100 overall per 24 hours; existing session throttling remains. Blocked attempts, missing configuration and known authentication rejections do not consume the acknowledgement allowance. Ambiguous transport failures still count. Maintain additional rate limits at the hosting layer.

Customer WhatsApp replies use click-to-chat. For automated internal notifications, see [Owner alerts](OWNER_ALERTS.md). Confirm the recipient country code, compose a reply and press Send in WhatsApp, then manually confirm in history. No automatic WhatsApp replies, inbound email/WhatsApp sync, or SMS gateway yet. Direct email/WhatsApp enquiries outside website forms cannot trigger website acknowledgements automatically. Use WhatsApp Business greeting messages or official API integration separately. Incoming email replies go to your configured Reply-To inbox, not the CMS.

Test invalid CSRF, anonymous admin access, missing SMTP, failed SMTP, successful SMTP, search/status filters, notes isolation and WhatsApp manual confirmation. Do not send real customer email during development testing.

Run isolated service tests (SMTP is mocked, no messages sent):
    python -m unittest discover -s tests -p test_communications.py
These tests use an in-memory database; they do not modify the local CMS database. They do not replace browser, migration or real sender acceptance tests.

## Logo and quotation email summary
Set EMAIL_LOGO_URL to the actual public HTTPS URL of the approved company logo when deployed. Leave blank locally: branded text remains and no image MIME attachment is generated. This avoids Gmail showing a separate logo attachment; remote images can still be blocked by recipient settings. Only the quotation PDF is attached. The quotation summary uses saved reference, customer, amount and validity. SMTP settings are unchanged.

## When Gmail accepts a receipt but it is missing from the inbox

An accepted acknowledgement has already been handed to the mail server. Search all folders in the customer mailbox for the request reference before sending another copy. If the message is in Spam, use **Not spam**. For Trash, restore it to the inbox and inspect filters and forwarding rules. Check the sending account for bounce notifications. See [Gmail missing messages](https://support.google.com/mail/answer/7015314).

Receipts use fixed company text and a server-generated reference. They contain no submitted names, links, remote logos or attachments. Quotations and follow-ups retain their separate designs. No message format can guarantee inbox placement.
