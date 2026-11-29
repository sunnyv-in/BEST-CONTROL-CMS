# Product PDF management
1. Back up the database and uploads. Stop Flask.
2. Pull development/website and run `flask --app app.py db upgrade`.
3. Start Flask and open Admin > Products > Edit > Manage documents. Save product edits before leaving the editor.
4. Upload PDFs (15 MB maximum), download for review, then explicitly approve. Old documents default private. Replacing a file resets approval. Unpublish removes public access. No PDFs are automatically approved.
5. Check a published product: only approved documents from private storage are available. An unpublished product, inactive category or private PDF must return 404 to anonymous download requests.
6. Back up instance/product_documents as well as the database and uploads.

New files are stored in instance/product_documents (or PRODUCT_DOCUMENT_DIR app config). Existing static PDF files are retained for audit. An approved legacy PDF is copied into private storage with a new random name. Flask denies direct legacy document URLs; production reverse proxy/CDN must also deny /static/uploads/documents/ and never serve instance/. The repository is public and contains tracked legacy uploads; this change cannot revoke prior exposure. Audit and remove confidential files from current Git trees and history with owner approval; do not deploy until that is complete. Remove unreferenced files through a separate audited cleanup. Upload checks enforce extension, signature and size, not malware scanning. Only trusted admin users should upload and approve.