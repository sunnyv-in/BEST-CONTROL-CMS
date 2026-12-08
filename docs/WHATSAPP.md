# WhatsApp product sharing

For automated owner notifications about submitted forms, see [Owner alerts](OWNER_ALERTS.md).

Local PowerShell: set BUSINESS_WHATSAPP_NUMBER to the temporary international-format number and run python app.py. The local URL is included in the message but is not publicly reachable. No database migration is required.

For deployment set PUBLIC_SITE_URL=https://bestcontrol.in (only when the actual website and product URLs are publicly accessible over HTTPS). Configure the verified official business number separately. Do not commit personal phone numbers or confidential uploads. Review all publicly published gallery photos before launch.

Click-to-chat prefills text only; it cannot attach media or send automatically. Product pages provide Open Graph title, description, URL and primary image; WhatsApp controls the actual preview, which can be cached or disabled. The public product page does not expose message-copy or photo-download controls. Very long encoded messages use a compact click-to-chat link to the complete product page. Publicly displayed photographs may still be saved using browser features.

Test normal and long descriptions, missing images, local URLs, public HTTPS URL, both phone formats, and a live WhatsApp preview.