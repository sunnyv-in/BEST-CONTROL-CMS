# BEST CONTROL launch checklist

## Local acceptance
- [ ] Stop Flask; run backup-local; retain encrypted/private off-device copy.
- [ ] Install requirements, apply migrations; verify one head and current revision.
- [ ] Run python -m unittest discover -s tests.
- [ ] Test all public pages on desktop and mobile, navbar, filters, gallery, contact and quotation journeys.
- [ ] Verify draft quotation pricing, issue, PDF, attachment, revision and status.
- [ ] Test contact/quotation acknowledgement and follow-up with controlled email accounts.
- [ ] Confirm anonymous access cannot retrieve admin-only PDFs or unpublished media.
- [ ] Review all product names, specifications, images, company claims and certificates with owner. Remove personal/test records from publication; do not delete original files without an approved backup.
- [ ] Review tracked assets and Git history for credentials, identity documents and customer data. Rotate exposed credentials. If sensitive material is tracked, plan removal and history cleanup before publishing. .gitignore does not erase history.
- [ ] Restore backup into an isolated copy and verify records and attachments.
- [ ] Approve privacy notice, retention policy, and contact consent wording; confirm production spam controls, upload scanning, authentication rate limits and access controls.

## Backup
With Flask stopped:
    python -m flask --app app.py backup-local
The private backups directory contains the verified ZIP of SQLite plus upload trees and private document storage. No .env is included. For restore, stop Flask, retain the current files separately, inspect the archive, extract into an isolated project copy, and verify data and migrations before replacing production files. Restore credentials separately. Custom document directory configuration may require mapping the archive folder to the configured location. This is not an automated restore or encrypted backup system.

## Production
- [ ] Select hosting, WSGI server, database/volume and HTTPS reverse proxy.
- [ ] Set a unique high-entropy SECRET_KEY, official SMTP account, official WhatsApp and PUBLIC_SITE_URL to the live HTTPS origin.
- [ ] Replace personal test contacts and revoke temporary app password. Configure SPF/DKIM/DMARC with provider.
- [ ] Restrict direct reverse-proxy static access to private upload folders; serve approved assets through Flask. Set request size limits and rate limiting on login and public forms.
- [ ] Configure monitoring, recurring backups, restore tests and dependency updates.
- [ ] Only after owner review of assets and repository history, set RELEASE_ASSETS_REVIEWED=yes and APP_ENV=production. Production mode requires HTTPS origin and strong secret, enables secure cookies and noindex for admin. It is a guardrail, not proof of security.
- [ ] Use a production WSGI server; do not run debug Flask on the internet.
- [ ] Verify sitemap.xml and robots.txt on the live domain, search indexing, TLS, and actual email delivery.
- [ ] Merge development/website to main only after acceptance and owner approval.

- [ ] Verify [owner email and WhatsApp alerts](OWNER_ALERTS.md) with controlled requests. Check both destinations and monitor the queue.

Customer CRM, automatic customer WhatsApp replies and product comparison remain separate enhancements.

## Technical attachments launch gate
- [ ] Apply migration bc2026113009; verify optional upload and admin-only download, invalid files and size limits, scanner failure handling and backup/restore of instance/enquiry_drawings.
- [ ] Configure and validate ClamAV scanner, fresh signatures, private volume permissions, disk quotas, request limits/rate limits and retention. Production uploads remain disabled without a scanner. See docs/ENQUIRY_ATTACHMENTS.md.

## Account security acceptance
- [ ] Back up before applying bc2026113011. Existing accounts become owners; old sessions expire. Create separate sales and catalogue accounts and verify direct URL access is denied across roles. Test password changes, disabled accounts, logout POST/CSRF, and login throttling. Review activity traces; they are not a tamper-proof business audit. Owner creation/reset remains offline CLI. Configure edge rate limiting and trusted proxy/IP handling before deployment (the app limiter uses REMOTE_ADDR; do not blindly trust forwarded headers).

## Policy and restore verification
- [ ] Apply bc2026113012; review and publish privacy and terms via owner settings. Production contact/enquiry POST is blocked without both published policies. Confirm actual retention, vendors, and legal requirements; see docs/POLICY_REVIEW.md.
- [ ] Run `python -m flask --app app.py verify-backup <archive>` on a private backup. It verifies archive CRC, an isolated SQLite integrity check and enquiry drawing hashes. It does not replace live data or prove a complete disaster recovery. Perform full restore drill separately.

- [ ] Run `python -m flask --app app.py release-readiness` for configuration checks. Complete external verification and full browser acceptance separately. See docs/DEPLOYMENT_RUNBOOK.md.

## Mandatory MFA
- Apply bc2026113013 only after stopping server and backing up. Install requirements, configure independent private SECRET_KEY and ADMIN_MFA_KEY, then enroll an active owner at the trusted console. All pre-MFA sessions are invalid and password-only login is disabled in all environments. Read docs/ADMIN_MFA.md. Test full login, code reuse, expiration, staff creation, password change and disabled account behavior. SMS is not implemented; mobile authenticator OTP is mandatory. Email verification is enrollment-only, not an authentication factor. Phishing-resistant WebAuthn/passkeys or managed identity gateway and edge rate limiting remain recommended before production.

## Final automated security checks
- All state-changing requests use application-wide Flask-WTF CSRF protection; legacy forms now include tokens. Verify legacy create/edit/delete forms in a browser and never disable CSRF for production.
- GitHub Actions runs the full suite on Linux/Python 3.12 and Windows/Python 3.14 and a separate dependency vulnerability audit. A passing audit is not a security certification; resolve findings and audit service errors before release.

## Expanded security acceptance and post-launch growth

Owner-requested roadmap: finish remaining website content, local acceptance and release preparation first. Verify the security controls below before exposing the production website. Complete live-domain discovery, analytics and optimization immediately after deployment; prepare any required consent and tracking configuration before launch. Unchecked items require verification; they are not claims of completed implementation.

### Security review (20 controls)
- [ ] Keep API keys and secrets server-side, outside public files and source control.
- [ ] Audit Git history for secrets; rotate exposed credentials and coordinate any necessary history cleanup.
- [ ] Keep database credentials private. A public database key is not applicable to the current server-side Flask/SQLite architecture; never expose SQLite or its files to clients.
- [ ] Verify application-level row/record authorization. Native database row-level security is not available in SQLite; reassess if migrating to PostgreSQL or a hosted database.
- [ ] Encrypt sensitive data according to its threat model, including MFA secrets and confidential backups; protect keys separately and assess storage encryption.
- [ ] Enforce server-side authentication and role authorization for every protected endpoint.
- [ ] Check record-level access, including direct IDs, private attachments and quotations.
- [ ] Reject field tampering, unauthorized state transitions and mass assignment; derive sensitive values server-side.
- [ ] Verify secure production session cookies, expiry, revocation and CSRF.
- [ ] Verify password hashing and safe reset/enrollment flows.
- [ ] Verify login throttling, including production proxy/IP handling.
- [ ] Verify bot/spam protection and public form abuse limits.
- [ ] Review SQL queries for parameterization and safe ORM use.
- [ ] Validate all untrusted inputs server-side.
- [ ] Verify output escaping and review any unsafe HTML/JavaScript rendering.
- [ ] Restrict uploads by type, size, authorization and malware scanning; verify private storage.
- [ ] Minimize API/JSON responses and prevent disclosure of secrets or unnecessary private fields.
- [ ] Verify production security headers, including HSTS and appropriate content/framing protections.
- [ ] Enforce HTTPS on production traffic and verify trusted reverse proxy configuration.
- [ ] Run dependency vulnerability audits and resolve or document findings.

### Live-domain discovery, analytics and optimization
- [ ] Verify Google Search Console ownership on the official domain.
- [ ] Validate and submit sitemap.xml.
- [ ] Inspect representative public URLs in Search Console and monitor indexing reports; investigate exclusions without promising indexing.
- [ ] Check live robots.txt, canonical URLs, noindex directives and crawler access; keep private/admin routes protected.
- [ ] Connect Google Analytics 4 using the approved measurement ID and privacy/consent configuration; never send PII.
- [ ] Configure and test conversion/key events for successful enquiry and contact submissions, and appropriate phone/WhatsApp clicks; distinguish clicks from confirmed leads.
- [ ] Run Lighthouse on key public pages on mobile and desktop; review performance, accessibility, best practices and SEO, then retest after fixes.
- [ ] Build relevant, legitimate backlinks through business partners, industry directories and trade associations; avoid paid link schemes or spam.
- [ ] Complete ongoing technical/on-page SEO and AEO (answer engine optimization): accurate business identity, useful application content, metadata, internal links, appropriate structured data, Google Business Profile/Maps, Bing Webmaster Tools and public AI crawler access. No ranking, indexing or AI citation guarantees.

### Source security hardening
- Public contact and quotation request bodies are bounded before global CSRF parsing. Public form POSTs share a persistent per-IP budget (12 per 15-minute window), separate from account login throttling. Cookie resets do not reset it. Edge limits, bot controls and trusted proxy handling remain necessary; shared NATs may share the budget.
- Production rejects insecure requests, including public endpoints; configure the HTTPS reverse proxy to redirect HTTP and convey the scheme only through a trusted connection.
- New admin image uploads, including raw product gallery fields and company media replacements, require a supported extension matching a decodable, bounded single-frame image. Certificate PDFs receive basic header/EOF checks. Animated images are no longer accepted for new uploads. This is not malware scanning or a review of existing assets.
- Verify actual browser uploads, contact/enquiry workflows, and HTTPS handling on deployment. Do not mark the full security audit complete solely from unit tests.
- Direct product and industry image URLs require a published product in an active category or an active industry, respectively, unless accessed by owner/catalogue staff. Gated responses are not cacheable; previously downloaded copies cannot be revoked. The reverse proxy must pass these upload URLs through Flask rather than serve files directly. Tracked assets remain accessible to anyone with repository access; review Git history and publication permissions separately.

### Local security evidence (owner-reported, 1 December 2026 IST)
- Local dependency audit reported no known vulnerabilities after the four package upgrades; 94 automated tests passed twice at bf59665. This is point-in-time evidence, not a full security assessment.
- Local backup verified (27 tables, 65 archive entries) and isolated data-only restoration passed. Full restored-application smoke test and encrypted off-device backup schedule remain outstanding.
- ClamAV clean-file scan worked from Python; Defender removed the EICAR test file. Independent malware detection and scheduled signature updates remain production gates. Do not disable host antivirus.
- The Git commands found no tracked .env, database or private key files in the checked paths, and no history for .env, backups/ and instance/. A comprehensive history secret scan and review of tracked legacy assets are still required. Owner deferred session/MFA credential rotation to deployment; revoke the previously exposed email app password promptly.
- Reviewed source paths use role guards, CSRF, server-calculated quotation totals, parent-record scoped document/attachment access and bound ORM filters. Reviewed public story/policy templates escape text and structured data uses tojson. These targeted reviews do not establish coverage of every endpoint or template. Admin CDN integrity/self-hosting and a tested Content Security Policy remain release tasks.
- Added isolated production configuration/transport/header regression tests. Verify live TLS, proxy trust, secure cookies and protected asset routing separately. No hosting or domain has been provisioned here.
