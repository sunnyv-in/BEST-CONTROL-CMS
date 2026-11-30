# Deployment runbook (owner approval required)

## Local acceptance
1. Stop Flask, back up the existing instance and uploads. Run db upgrade; verify head bc2026113012 (or later).
2. Run python -m unittest discover -s tests and python -m flask --app app.py release-readiness.
3. Verify owner/sales/catalogue role boundaries, password revocation, email/PDF, attachments, privacy links, all public pages and mobile navigation.
4. Run verify-backup on a private archive, then restore an isolated copy and test it. Keep encrypted off-device backups. Review docs/RELEASE_CHECKLIST.md and POLICY_REVIEW.md.

## Hosting decision
Use a managed Linux VPS or persistent-volume hosting that supports a production Python WSGI server, HTTPS reverse proxy, SQLite and persistent uploads. Do not use ephemeral filesystems or multiple independent replicas with this SQLite database. Choose a durable database/volume, enforce least-privilege OS permissions and ensure the web server cannot serve instance/, .env, backups, or unapproved upload paths. Keep the repository private until assets and history have been reviewed.
Use a supported WSGI server (e.g. Gunicorn on Linux) installed in the deployment environment, bind it to loopback behind the proxy, and configure worker timeouts for attachment scanning and SMTP. Do not enable Flask debug. Set appropriate request size limits, edge rate limits and trusted proxy handling; the app login limiter uses REMOTE_ADDR. Do not blindly trust X-Forwarded-For. A database migration and restore drill are required before taking traffic.
Generate a unique private SECRET_KEY (e.g. python -c "import secrets; print(secrets.token_urlsafe(64))"), configure the official SMTP account and domain authentication, HTTPS PUBLIC_SITE_URL, scanner executable and current signatures. Use .env.example as a variable guide, not a production secret file. Keep APP_ENV=development on isolated local machines only; never expose it publicly.
After approval, set RELEASE_ASSETS_REVIEWED=yes, APP_ENV=production, and verify the real domain with HTTPS, correct company identity, policy publication, backups and email delivery. Monitor logs and configure alerts. No hosting vendor, domain or payment has been selected by this repository.

## Discovery
After launch, verify Search Console, submit sitemap.xml, check robots.txt and indexing. Claim/verify Google Business Profile and exact pin; add approved photos and genuine reviews. Submit to Bing Webmaster Tools and allow public search crawlers (including OAI-SearchBot) through the hosting layer. See docs/BUSINESS_DISCOVERY.md. No ranking or indexing is guaranteed.

## Additional acceptance checks
- Run `python -m flask --app app.py test-attachment-scanner` after installing and updating ClamAV or a compatible scanner executable. It tests a clean file and the harmless EICAR signature; a host antivirus may intercept the test file first. Production customer uploads fail closed without the scanner. Other owner-uploaded files still require publication review.
- Run `python -m flask --app app.py restore-drill <archive> <new-private-directory>` to extract a verified data-only copy. Use a private directory outside the application and never point the command at live data. The copy contains confidential business data, no secrets or code. The command does not boot a restored CMS: a separate isolated application smoke test and protected offsite backup schedule remain required.
- Production requires valid MFA encryption key, HTTPS for admin requests, HSTS, secure cookies and no admin framing or referrer leakage. Configure the reverse proxy and WSGI server so HTTPS is recognized only from a trusted local proxy. Do not trust arbitrary forwarded headers. A managed identity gateway with phishing-resistant passkeys is recommended; local TOTP remains mandatory. No external gateway or domain has been provisioned.
