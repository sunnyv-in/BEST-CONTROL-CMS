# Commercial quotations

Install the new PDF dependency with python -m pip install -r requirements.txt, back up the database, and run python -m flask --app app.py db upgrade. Expected head bc2026113006.

Open a quotation enquiry, click Create commercial quotation, set supplier address, customer address where required, line items, HSN, actual prices, discounts, applicable GST rates and tax mode, payment terms, delivery and expiry. Save the draft to calculate totals. Download and review the draft PDF before issuing the saved version. Issued commercial details are locked in the normal admin workflow; create a linked revision for changes. The new revision has a new unique number. Email is sent only after an explicit admin action and logged in the original enquiry history. Verify inbox delivery; SMTP acceptance alone is not delivery proof. Do not resend ambiguous results without checking history.

GST rates and applicability are owner/accountant decisions, not automatically determined. This is not a GST invoice. The PDF uses text branding and built-in Latin fonts; review special characters, pagination and business details before issuing. The initial implementation does not support freight as a separate tax calculation, automatic expiration jobs, electronic signatures, customer acceptance links, or direct manual quotations without an enquiry. Review those only if needed. Run python -m unittest discover -s tests before launch. No live emails are sent by pricing tests.

## GST and branded layout update
Choose tax treatment above the items. No GST mode retains the entered rate in gst_rate but applies zero in gst; switch to intra or inter to edit rates. Older drafts whose rates were already zeroed require re-entry. Live totals are integer-paise previews; save to confirm. Download and issue use the last saved draft. The branded PDF uses the repository's existing logo-icon.png, repeats header/footer, shows effective rates and splits long quotations across pages. Previously issued commercial payloads are not changed, but regenerated PDFs use the updated layout. Review the PDF in your local browser. No schema migration required. Run pricing and PDF regression tests before acceptance.

### Compact signature layout
Reduced excess vertical spacing and right-aligned the signature block. A two-line quotation with standard sample terms should fit one A4 page; longer quotes continue to paginate normally. Added a one-page regression case. This changes presentation only, not saved pricing or tax treatment.

### Unified quotation review and HSN layout
The editor uses one summary panel with a saved/unsaved status; live totals update there and PDF/issue actions are blocked while edits remain unsaved. The list has search/status filters, direct PDF links, revision references and formatted INR amounts. PDF tables now have a dedicated HSN code column; missing codes display a dash, never a guessed classification. Updated brand hierarchy uses the existing logo and purple/green accents. No migration needed; previously issued payloads remain unchanged. Regenerated PDFs use the new styling.

### Quotation Trash and customer email design
Delete moves a quotation to recoverable Trash, preserving the original status, number, enquiry, revisions and communication history. Restore before editing or sending. This does not cancel an issued offer; there is no permanent deletion. The migration bc2026113007 adds archive metadata. PDF headings and figures now use matching alignment. All transactional email uses branded HTML with a plain-text alternative, inline logo and existing PDF attachments. Existing messages are unchanged. Test delivery with controlled addresses only.

## A4 flow, market-price terms and permanent draft deletion
Migration bc2026113008 introduces a persistent quotation number counter. Permanent deletion is available only for standalone never-issued drafts in Trash, with typed reference confirmation; issued or linked revisions are protected. The original enquiry and communications remain, and backups or downloaded PDFs are not erased. No bulk purge is provided. New drafts and newly issued quotations carry the standard market-price notice; pre-existing issued payloads do not receive new terms retroactively. PDF description columns and commercial terms flow across A4 pages. Review print and run tests before launch.
