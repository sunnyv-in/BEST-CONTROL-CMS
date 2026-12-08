# New website request alerts

Each saved **Contact** message or **Request a Quote** submission creates an owner email and WhatsApp alert record. Existing, modified and custom transformer requests use the same route. Datasheet requests submitted there also count. Opening a chat, calling, downloading a document or emailing directly bypasses these forms. Old requests and manual acknowledgement resends do not trigger alerts.

## Enable email

1. Stop Flask and pull the latest `development/website` code. This feature uses the existing communications table. It adds no dependency or migration.
2. Keep the [SMTP configuration](EMAIL_SETUP.md) in your private `.env`. If exactly one active owner has a verified email, that address is selected automatically. Set `OWNER_ALERT_EMAIL` to override the selection or resolve multiple owners. A malformed override disables email alerts until corrected.
3. Restart Flask. Check the configuration from the CMS folder with the virtual environment active.

```powershell
python -m flask --app app.py owner-alerts
```

The command checks settings locally without sending anything or printing destinations or secrets. Check that the intended owner has access to the selected mailbox. An email includes the request type, reference and quotation quantity if applicable. With a configured HTTPS `PUBLIC_SITE_URL`, the email links to the protected CMS record. Otherwise, search for the reference after signing in.

## Enable WhatsApp

Keep the public click-to-chat number unchanged. The alert **recipient** is your own opted-in WhatsApp number. The **sender** is a separate number registered with Meta's WhatsApp Business Platform. A normal WhatsApp app or a public chat link alone cannot send these alerts. Review provider fees and set account spending controls before enabling production traffic.

1. In Meta's developer dashboard, add WhatsApp to your business app. Get the sender's numeric phone number ID, a token with messaging access, and a supported Graph API version from API Setup. Use a protected production token for unattended operation.
2. In WhatsApp Manager, create a text-only template with two positional body variables. Use the language code matching the approved version. An example body is below.

   > BEST CONTROL received a new website request. Type {{1}}. Reference {{2}}. Sign in to the CMS to review it.

   Use `Contact message` and `MSG-000001` as sample values. Wait for approval. See [Meta's template request example](https://www.postman.com/meta/whatsapp-business-platform/request/o65u5m5/send-message-template-text).
3. Fill in the following keys in the private server environment. Replace all example values. Do not commit credentials or paste tokens into chat.

```dotenv
OWNER_ALERT_WHATSAPP=91XXXXXXXXXX
WHATSAPP_PHONE_NUMBER_ID=YOUR_NUMERIC_SENDER_ID
WHATSAPP_ACCESS_TOKEN=YOUR_PRIVATE_TOKEN
WHATSAPP_API_VERSION=vXX.0
WHATSAPP_ALERT_TEMPLATE=your_approved_template_name
WHATSAPP_ALERT_LANGUAGE=en_US
```

4. Restart Flask and run the configuration check again. Submit a contact message and a quotation with an address you control. Verify the owner inbox, WhatsApp and the separate customer acknowledgement. Check matching references and confirm that the requests remain New. Check WhatsApp Manager for delivery issues. The CMS only sends the type and reference to WhatsApp. It never forwards customer text, contact details, drawings or private notes.

## Delivery and recovery

Each channel runs independently in a background thread after the request commits. Run a persistent, thread-enabled WSGI server. The request and alert records share a database transaction, so rolled-back submissions send nothing. Only owners see the alert rows in **Communication history**. Customer replies and acknowledgement limits stay separate.

| State | Meaning |
| --- | --- |
| Queued | Saved and waiting for a worker. |
| Pending | Claimed for submission. Check the provider if it remains here after a restart. |
| Accepted | SMTP accepted the email or Meta returned a message ID. Final delivery is unverified. |
| Not confirmed | The provider rejected the request or the result was ambiguous. Check the provider before taking action. |
| Not configured | Check the channel settings and owner address. New submissions use the corrected settings after restart. |

The next submission also processes older queued jobs. For automatic recovery after downtime, schedule the following command every minute in the production environment. It claims up to 20 queued rows per channel and skips previously attempted or unconfigured rows. Run it only against the intended database with the intended destination settings. Keep external sending disabled on restored test copies.

```powershell
python -m flask --app app.py owner-alerts --drain
```

A crash during submission can leave a pending result. The CMS avoids automatically resending an ambiguous result to prevent duplicates. Review provider records and application logs before resolving pending attempts. Monitor public form traffic, especially when using paid messages. The existing public form limits apply to both routes.
