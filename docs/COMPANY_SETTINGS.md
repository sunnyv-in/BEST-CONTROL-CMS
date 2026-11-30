# Company settings and contact inbox

Back up instance/bestcontrol.db and uploads with Flask stopped. Pull development/website, check db heads reports bc2026113003 as the only head, then run python -m flask --app app.py db upgrade. Restart Flask.

Open Admin > Company settings. Enter only public business contacts and reviewed company copy. The environment WhatsApp number is used until the first save; after that the CMS number controls the button (blank disables it). No temporary personal numbers are seeded. Do not commit private contact details or databases.

Test: send a contact message with consent; verify MSG reference, admin inbox, status and notes. Contact messages are stored in the database, not emailed yet. Test invalid forms, CSRF and anonymous admin access, plus WhatsApp with saved, blank and environment-only configurations. Cookie/session throttling and honeypot are basic defenses; production rate limits and privacy notice remain required. Featured products must be published in active categories and explicitly featured. Review all uploaded assets and product data before launch.
