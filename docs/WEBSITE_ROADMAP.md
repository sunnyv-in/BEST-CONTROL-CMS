# BEST CONTROL public website roadmap

Approved working direction: preserve Flask, Jinja, CSS, vanilla JS, SQLAlchemy, Flask-Login and Flask-Migrate. Use SQLite locally; consider PostgreSQL in production. Develop on development/website and keep main unchanged until reviewed and tested.

## Design rules
- Premium floating graphite navigation, restrained green accents, off-white background, existing logo and authentic product photography.
- Spacious catalogue/homepage; compact product detail overview with readable text. Do not make global changes to solve a page-specific issue.
- Short catalogue descriptions; complete published descriptions and specifications on the detail page.
- Dynamic CMS data; no invented product specifications, company claims, certificates or contacts.
- Related products by category and active shared industry; category matches prioritized.
- Separate public website from future internal inventory, HR, attendance, payroll and manufacturing application.

## Phase 1 — Product experience
- [x] Implement compact detail overview, full description, specification section, image zoom, same-category related products (code committed; browser verification pending).
- [x] Product document publishing controls and gated downloads (code implemented; migration, browser and security tests pending). All existing records default private. Legacy static URLs blocked by Flask; remove tracked legacy files from repository/history and deny direct static serving at reverse proxy before launch.
- [x] Product-industry many-to-many mapping, admin selection, public industry pages and catalogue filter (implemented; migration and runtime acceptance pending).
- Deferred for post-launch: product comparison and advanced voltage/VA filters (owner prioritizes core launch).
- [x] Dynamic featured homepage products and CMS industries (implemented; acceptance pending).
- [ ] Functional tests and desktop/mobile acceptance.

## Phase 2 — Enquiries and quotations
- [ ] QuoteRequest validation and reference number; initial model and migration now synchronized from owner, merged revision cf4c562be96b.
- [x] Existing, modification and custom website enquiry forms using current QuoteRequest table; basic CSRF, consent and session throttling; runtime acceptance pending.
- [x] Private drawing attachments for all quotation journeys (implementation committed; migration bc2026113009 and runtime acceptance pending). Production uploads require malware scanning. Durable consent timestamps implemented; robust spam protection remains pending.
- [x] Initial admin enquiry inbox and status/notes editing (runtime acceptance pending).
- [x] Commercial quotation drafts from enquiries, decimal INR pricing, owner-entered GST, terms, immutable issued snapshots, linked revisions, private PDF and SMTP delivery (code implemented; local acceptance pending).
- [ ] Secure storage, CSRF, spam protection and tests.

## Phase 3 — Public pages and navigation
- [x] Home, Products, Industries, About, Resources, Contact, Request Quote links and organized footer (implemented; runtime acceptance pending).
- [x] Footer admin login/dashboard link (code committed).
- [x] CMS-managed company contact, WhatsApp number, homepage introduction and About overview (implemented; migration and testing pending).
- [x] Public Resources page, approved gallery/certificates, testimonial section on About, company catalogue upload and approval, approved product document library (code committed; acceptance pending).
- [ ] Expand manufacturing content using owner-reviewed copy and photography.
- [ ] Restore functional navigation links as pages become available; no dead CTAs.

## Phase 4 — Admin CMS
- [x] First branded admin workspace redesign, persistent sidebar and save toolbar, overview quick actions (code committed; browser acceptance pending).
- [x] Direct private PDF attachments, duplicate slug handling and full-description editor (code committed; verify locally).
- [x] Company settings and separate general contact inbox, consent timestamp and status tracking (implemented; testing pending).
- [x] Issued quotation workflow; [ ] standalone customer CRM (deferred if not needed for launch).
- [ ] Fix placeholder admin links, user roles and permissions, audit logs and media management.

## Phase 5 — Communication
- [x] Product-specific WhatsApp click-to-chat with full description, specs, application tags and page URL; image Open Graph preview. Public product UI has no message-copy or photo-download controls. Configure BUSINESS_WHATSAPP_NUMBER and PUBLIC_SITE_URL in production. Test live preview after upload audit; very long messages use a compact product-link fallback.
- [x] SMTP acknowledgements for saved website contact/quotation requests, admin reply composer and communication history (SMTP setup, delivery tests and production abuse prevention pending).
- [x] Issued quotation PDF email delivery with enquiry communication log (test pending).
- [ ] Inbound email synchronization and official WhatsApp automation (post-launch).
- [x] CMS-managed business number; saved blank disables WhatsApp, environment fallback applies only before first save.
- [x] Per-request outgoing communication history, manual WhatsApp follow-up links and confirmation.
- [ ] Optional official WhatsApp API integration, inbound conversations and robust delivery tracking.

## Phase 6 — Release readiness
- [ ] Urgent: remove personal/test uploads from public storage and review Git history; owner must approve data deletion.
- [ ] Harden auth, upload validation, CSRF, secret configuration and permissions.
- [ ] Backups and restore, migration checks, automated tests, accessibility, responsive/browser QA, SEO and sitemap, performance.
- [ ] Production configuration, database, HTTPS, domain and deployment.

## Working method
Complete each milestone on the development branch, verify actual browser behavior and test data, then obtain owner review before merging. No background work is implied. Do not expose documents solely because their product is published.

- Latest fixes: visible PDF links/empty states and searchable category directory, product-specific request quotation CTA and navbar CTA. No new migration.

- Product customer actions refined: clean quotation and WhatsApp buttons, icon-based technical/PDF controls, request datasheet if no approved PDFs; removed public photo-download and message-preview tools. Browser acceptance pending.

- Launch-first decision: defer product comparison and optional filters. Contact page, footer and navbar updated. Next: approved public media/resources and catalogue, then issued quotations and release QA. Do not publish unaudited legacy assets.

- All existing company media, certificates and testimonials default unpublished; use Admin > Publish resources. Editing resets approval. Direct anonymous static access to these folders is denied by Flask, but production static server restrictions and Git history cleanup remain mandatory. Company catalogue is private until separately approved. Next core milestone: issued quotation generation and release validation.

- Communication workspace: searchable inboxes, status counts, dedicated customer detail view and internal notes separate from replies. Consent timestamps added for new quotation requests; legacy consent timestamps remain unknown. Existing records are not automatically emailed. SMTP accepted does not mean delivered. No secrets stored in database or Git.

- Initial release checks: production HTTPS domain/strong secret/review confirmation gate, secure cookies, noindex development and admin, sitemap and robots.txt, local SQLite+uploads backup command, admin password reset CLI. Remaining launch blockers: data and Git history audit, restore drill, automated/browser tests, privacy notice, production hosting and official accounts. These checks do not constitute a complete security audit.

- Refine commercial quotation editor: explicit tax treatment, preserved GST inputs, live pricing preview and branded A4 PDF. Re-enter GST rates lost in older drafts. Local acceptance pending.

- Final quotation polish: owner reported issue/send workflow working. Bordered A4 terms, financial breakdown and market notice; hosted email logo configuration with text fallback. Full automated and browser acceptance, privacy notice, private technical attachments, upload audit, restore drill, security and deployment remain launch gates. Do not infer launch readiness from quotation testing alone.

- Business overview with live request/quotation metrics and activity, independent public website design settings, scheduled homepage banners, approved client names and richer homepage sections, and wider quotation form with contact panel (implemented; migration bc2026113010 and browser acceptance pending). Security, policies, upload audit, restore and production launch remain pending.

- Homepage flow refinement: detached floating non-sticky navbar, first-screen hero, separate automatically advancing product range, increased section spacing and normal vertical browsing (code committed; owner browser review pending). Complete public content and security/release gates next.

- Shared website/CMS palette, dedicated clients section and compact product browsing refinement (code committed; owner browser review pending). Genuine client names, logos, and company content remain owner tasks.
