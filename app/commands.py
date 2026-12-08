import click

from app.services.specification_seed import seed_specifications

from app.extensions import db

from app.services.document_seed import seed_documents


def register_commands(app):

    @app.cli.command("create-admin")
    @click.option("--username", prompt=True)
    @click.option("--email", prompt=True)
    @click.option("--full-name", prompt=True)
    @click.option(
        "--password",
        prompt=True,
        hide_input=True,
        confirmation_prompt=True,
    )
    def create_admin(username, email, full_name, password):

        from app.models import Admin

        if not 12 <= len(password) <= 128:
            raise click.ClickException("Use a password of 12–128 characters.")
        if username.lower().startswith("removed-"):
            raise click.ClickException("This username prefix is reserved.")
        existing = Admin.query.filter_by(username=username).first()

        if existing:
            click.echo("❌ Admin already exists.")
            return

        admin = Admin(
            username=username,
            email=email,
            full_name=full_name,
        )

        admin.set_password(password)

        db.session.add(admin)
        db.session.commit()

        click.echo("✅ Admin created successfully.")


    @app.cli.command("seed-specifications")
    def seed_specifications_command():

        seed_specifications()

        click.echo("✅ Specification Library seeded successfully.")

    @app.cli.command("seed-documents")
    def seed_documents_command():

        seed_documents()

        click.echo("✅ Document Library seeded successfully.")

    @app.cli.command("backup-local")
    @click.option("--output", default="backups", show_default=True)
    def backup_local(output):
        """Stop the web server before running this command."""
        from app.services.local_backup import create_backup
        try:
            path = create_backup(app, output)
        except (OSError, ValueError) as exc:
            raise click.ClickException(str(exc)) from exc
        click.echo(f"Verified backup created: {path}")

    @app.cli.command("reset-admin-password")
    @click.option("--username", prompt=True)
    @click.option("--password", prompt=True, hide_input=True, confirmation_prompt=True)
    def reset_admin_password(username, password):
        from app.models import Admin
        if len(password) < 12:
            raise click.ClickException("Use at least 12 characters.")
        admin = Admin.query.filter_by(username=username).first()
        if admin is None or admin.role not in ("owner","sales","catalogue"):
            raise click.ClickException("Admin not found.")
        admin.set_password(password)
        db.session.commit()
        click.echo("Password reset successfully.")


    @app.cli.command("cleanup-test-quotations")
    @click.option("--quote", "references", multiple=True, required=True,
                  help="Exact BCQ reference; repeat for each selected quotation.")
    @click.option("--apply", is_flag=True, help="Delete after preview, typed confirmation and verified backup.")
    def cleanup_test_quotations(references, apply):
        """Offline development cleanup; defaults to read-only preview."""
        import os
        import sqlite3
        from pathlib import Path
        from app.services.local_backup import create_backup
        from app.services.test_quote_cleanup import cleanup_quotes
        if os.getenv("APP_ENV", "").strip().lower() != "development":
            raise click.ClickException("Explicit APP_ENV=development is required. Never use on production.")
        if db.engine.url.get_backend_name() != "sqlite":
            raise click.ClickException("Only the local development SQLite database is supported.")
        try:
            database = Path(db.engine.url.database or "").resolve(strict=True)
            if database != (Path(app.instance_path) / "bestcontrol.db").resolve():
                raise ValueError("Only the instance/bestcontrol.db development database is supported.")
            # Release any idle ORM connection before the offline SQLite transaction.
            db.session.remove()
            records = cleanup_quotes(database, references)
            click.echo(f"Database: {database}")
            click.echo("Selected archived test quotations:")
            for row in records:
                click.echo(f"  {row['reference']}  {row['status']}")
            click.echo(f"Total: {len(records)}. Original enquiries, messages, communications and catalogue are retained.")
            if not apply:
                click.echo("Preview only. No records deleted. Add --apply to proceed.")
                return
            phrase = f"DELETE {len(records)} TEST QUOTATIONS"
            click.echo("Stop the Flask server before proceeding. This permanently deletes the selected test quotations.")
            if click.prompt(f"Type {phrase} to confirm", type=str) != phrase:
                raise click.ClickException("Confirmation did not match. Nothing deleted.")
            backup = create_backup(app, "backups")
            click.echo(f"Verified backup created: {backup}")
            cleanup_quotes(database, references, apply=True, expected=records)
            click.echo(f"Deleted {len(records)} test quotations. Commercial quotation numbers will not be reused.")
        except (OSError, ValueError, sqlite3.Error) as exc:
            raise click.ClickException(str(exc)) from exc


    @app.cli.command("verify-backup")
    @click.argument("archive",type=click.Path(exists=True,dir_okay=False))
    def verify_backup_command(archive):
        """Validate an archive and isolated SQLite snapshot without replacing live data."""
        from app.services.local_backup import verify_backup
        from zipfile import BadZipFile
        import sqlite3
        try:
            result=verify_backup(archive)
        except (OSError,ValueError,BadZipFile,sqlite3.Error) as exc:
            raise click.ClickException(str(exc)) from exc
        click.echo(f"Verified isolated database: {result['tables']} tables, {result['archive_files']} archive entries. Enquiry attachments checked. Live data unchanged.")


    @app.cli.command("release-readiness")
    def release_readiness():
        """Read-only configuration checks; never prints credentials or customer data."""
        from app.services.readiness import readiness
        from sqlalchemy.exc import SQLAlchemyError
        try:
            checks=readiness(app)
        except SQLAlchemyError as exc:
            raise click.ClickException("Database schema unavailable. Apply migrations first.") from exc
        for name,passed in checks:
            click.echo(("OK" if passed else "PENDING")+"  "+name)
        click.echo(f"{sum(passed for _,passed in checks)}/{len(checks)} configuration checks satisfied. External verification, browser tests and restore drills remain required.")


    @app.cli.command("enroll-admin-mfa")
    @click.option("--username",prompt=True)
    def enroll_admin_mfa(username):
        """Offline trusted-console enrollment or recovery. Stop the server first."""
        import secrets
        import hmac
        import time
        import smtplib
        import pyotp
        from email_validator import EmailNotValidError
        from app.models import Admin
        from app.models.admin_security import AdminActivity
        from app.services.admin_mfa import security_ready, matching_step, enroll
        from app.services.communications import email_address, smtp_send, mail_ready
        if not security_ready():
            raise click.ClickException("Configure a strong SECRET_KEY and a separate ADMIN_MFA_KEY in the private environment first.")
        admin=Admin.query.filter_by(username=username).first()
        if not admin or not admin.is_active or admin.role not in ("owner","sales","catalogue"):
            raise click.ClickException("Active account not found.")
        if not mail_ready():
            raise click.ClickException("SMTP must be configured for email ownership verification.")
        if not click.confirm("Enroll or replace the authenticator for this account from a trusted private console? Existing sessions will be revoked.",default=False):
            return
        try:
            address=email_address(click.prompt("Account email",default=admin.email))
        except EmailNotValidError as exc:
            raise click.ClickException("Invalid email address.") from exc
        if Admin.query.filter(Admin.id!=admin.id,db.func.lower(Admin.email)==address.lower()).first():
            raise click.ClickException("Email is already assigned to another account.")
        code=f"{secrets.randbelow(100_000_000):08d}"
        try:
            smtp_send(address,"BEST CONTROL CMS | Verify your email",
                      "Your administrator enrollment verification code is "+code+". It expires in 10 minutes. Do not share it with anyone. If unexpected, contact the system owner.",
                      purpose="security")
        except (OSError,smtplib.SMTPException,ValueError,EmailNotValidError) as exc:
            raise click.ClickException("Email verification could not be sent. No account changes made.") from exc
        deadline=time.monotonic()+600
        for _ in range(5):
            supplied=click.prompt("Email verification code",hide_input=True).strip()
            if time.monotonic()<=deadline and supplied.isascii() and hmac.compare_digest(code,supplied):
                break
        else:
            raise click.ClickException("Email verification failed. No account changes made.")
        seed=pyotp.random_base32()
        click.echo("On the account holder's phone, add a time-based account manually in an authenticator app.")
        click.echo("Account: BEST CONTROL CMS / "+admin.username)
        click.echo("Private setup key (never share, screenshot or record): "+seed)
        for _ in range(5):
            step=matching_step(seed,click.prompt("Current six-digit authenticator code",hide_input=True).strip())
            if step is not None:
                break
        else:
            raise click.ClickException("Authenticator verification failed. No account changes made.")
        enroll(admin,seed,step,address)
        db.session.add(AdminActivity(actor_id=admin.id,event="offline_mfa_enrolled",target="trusted console enrollment"))
        db.session.commit()
        click.echo("Enrollment complete. Wait for the next authenticator code before logging in.")


    @app.cli.command("test-smtp")
    @click.option("--recipient",prompt="Test recipient email")
    def test_smtp(recipient):
        """Send one non-secret diagnostic email; no account or invitation changes."""
        import smtplib
        from app.services.communications import mail_ready, smtp_send, email_address, smtp_failure_reason
        if not mail_ready():
            raise click.ClickException("SMTP configuration is incomplete.")
        try:
            recipient=email_address(recipient)
            smtp_send(recipient,"BEST CONTROL CMS | Email delivery test",
                      "This is a non-secret email delivery test. No verification code or account change is associated with this message.",
                      purpose="security")
        except (OSError,smtplib.SMTPException,ValueError) as exc:
            raise click.ClickException(smtp_failure_reason(exc)) from None
        click.echo("SMTP accepted the test email. Inbox delivery is not confirmed. Check the recipient inbox, Spam and All Mail.")


    @app.cli.command("restore-drill")
    @click.argument("archive",type=click.Path(exists=True,dir_okay=False))
    @click.argument("destination",type=click.Path())
    def restore_drill_command(archive,destination):
        """Extract verified data into a NEW isolated private directory."""
        from app.services.local_backup import restore_drill
        from zipfile import BadZipFile
        import sqlite3
        try:
            result=restore_drill(app,archive,destination)
        except (OSError,ValueError,BadZipFile,sqlite3.Error) as exc:
            raise click.ClickException(str(exc)) from None
        click.echo(f"Isolated data restored: {result['tables']} tables. Live data unchanged. Protect the restored files; no application or secrets were restored.")

    @app.cli.command("test-attachment-scanner")
    def test_attachment_scanner():
        """Check configured scanner against clean and standard antivirus test samples."""
        from app.services.enquiry_attachments import verify_scanner,AttachmentError
        try:
            verify_scanner()
        except AttachmentError as exc:
            raise click.ClickException(str(exc)) from None
        click.echo("Scanner accepted harmless clean file and rejected standard antivirus test signature. This is not a complete malware-detection guarantee.")

    @app.cli.command("owner-alerts")
    @click.option("--check-smtp", is_flag=True, help="Test TLS and sign-in without sending email.")
    @click.option("--drain", is_flag=True, help="Process queued owner alerts and customer acknowledgements.")
    @click.option("--reference", "request_ref", help="Read all attempts for one MSG or BC reference.")
    def owner_alerts_command(check_smtp, drain, request_ref):
        """Show recent form delivery results without exposing personal data or secrets."""
        import os
        from sqlalchemy import func
        from app.models import Communication, ContactMessage, QuoteRequest
        from app.services.owner_alerts import CHANNELS, drain_alerts, owner_email, whatsapp_settings
        from app.services.communications import (mail_configuration, mail_problem, smtp_connection,
                                                 smtp_failure_reason, send_queued_acknowledgement,
                                                 history_query, reference)
        from app.services.release_checks import public_origin

        if request_ref:
            if check_smtp or drain:
                raise click.ClickException("Use --reference by itself for a read-only history.")
            from app.services.communications import acknowledgement_history
            try:
                for line in acknowledgement_history(request_ref):
                    click.echo(line)
            except ValueError as error:
                raise click.ClickException(str(error)) from None
            return

        config = mail_configuration()
        problem = mail_problem(config)
        owner = owner_email()
        click.echo("Customer email: " + (problem or "settings present"))
        if owner:
            source = "OWNER_ALERT_EMAIL" if os.getenv("OWNER_ALERT_EMAIL", "").strip() else "verified CMS owner"
            click.echo("Owner email destination: " + source)
        else:
            click.echo("Owner email: set OWNER_ALERT_EMAIL to a valid address in the private .env file.")
        click.echo("WhatsApp: " + ("configured" if whatsapp_settings() else "setup required"))
        if not whatsapp_settings():
            required = ("OWNER_ALERT_WHATSAPP", "WHATSAPP_PHONE_NUMBER_ID", "WHATSAPP_ACCESS_TOKEN",
                        "WHATSAPP_API_VERSION", "WHATSAPP_ALERT_TEMPLATE")
            missing = [key for key in required if not os.getenv(key, "").strip()]
            click.echo("Missing: " + ", ".join(missing) if missing else "Check WhatsApp setting formats.")
        click.echo("HTTPS request links: " + ("enabled" if public_origin(app) else "off (does not block email)"))
        db.session.rollback()
        if check_smtp:
            if problem:
                raise click.ClickException(problem)
            try:
                with smtp_connection(config):
                    pass
            except (OSError, ValueError) as exc:
                raise click.ClickException(smtp_failure_reason(exc)) from None
            click.echo("SMTP sign-in succeeded." if config["username"] else "SMTP TLS succeeded. No login configured.")
            click.echo("The sign-in check sends no email.")
        if drain:
            for channel in CHANNELS:
                drain_alerts(channel)
            if not problem:
                queued = db.session.query(Communication.id).filter_by(
                    purpose="acknowledgement", channel="email", state="queued"
                ).order_by(Communication.id).limit(20).all()
                for (entry_id,) in queued:
                    send_queued_acknowledgement(entry_id)
        for kind, model in (("messages", ContactMessage), ("enquiries", QuoteRequest)):
            latest = model.query.order_by(model.id.desc()).first()
            if latest is None:
                click.echo(f"No saved {kind}.")
                continue
            results = {}
            for row in history_query(kind, latest).filter(Communication.purpose.in_(
                    ("acknowledgement", "owner_alert"))).order_by(Communication.id.desc()):
                if row.purpose == "acknowledgement":
                    if row.admin_id:
                        results.setdefault(("manual", "email"), row.state)
                    else:
                        # Older versions did not mark manual sends. Preserve the first outcome.
                        results[(row.purpose, row.channel)] = row.state
                else:
                    results.setdefault((row.purpose, row.channel), row.state)
            click.echo(f"Latest {reference(kind, latest)} ({latest.created_at:%Y-%m-%d %H:%M} UTC)")
            for label, key in (("Customer email", ("acknowledgement", "email")),
                               ("Owner email", ("owner_alert", "email")),
                               ("Owner WhatsApp", ("owner_alert", "whatsapp"))):
                click.echo(f"  {label}: {results.get(key, 'no attempt recorded')}")
            if ("manual", "email") in results:
                click.echo("  Latest manual acknowledgement: " + results[("manual", "email")])
        counts = db.session.query(Communication.channel, Communication.state, func.count()).filter_by(
            purpose="owner_alert").group_by(Communication.channel, Communication.state)
        for channel, state, count in counts:
            click.echo(f"Owner {channel} {state}: {count}")

    @app.cli.command("setup-owner-alerts")
    @click.option("--email", prompt="Owner notification email", help="Save the private owner address locally.")
    @click.option("--test-customer", help="Send two separate test emails. Use a mailbox you control.")
    def setup_owner_alerts(email, test_customer):
        """Set OWNER_ALERT_EMAIL in the project .env and optionally test both email roles."""
        import os
        import secrets
        from pathlib import Path
        from dotenv import dotenv_values, set_key
        from app.services.communications import (email_address, mail_configuration, mail_problem,
                                                 smtp_failure_reason, smtp_send)
        from app.services.owner_alerts import owner_email, whatsapp_settings

        try:
            target = email_address(email.strip())
            customer = email_address(test_customer.strip()) if test_customer else None
        except ValueError:
            raise click.ClickException("Check the email addresses. No changes were made.") from None
        if "${" in target:
            raise click.ClickException("This address cannot be stored in a dotenv file.")
        path = Path(app.root_path).parent / ".env"
        if path.is_symlink():
            raise click.ClickException("This .env is a symbolic link. Set OWNER_ALERT_EMAIL at its source.")
        try:
            previous = dotenv_values(path).get("OWNER_ALERT_EMAIL")
            active = os.getenv("OWNER_ALERT_EMAIL")
            if active and active not in (previous, target):
                raise click.ClickException("A separate OWNER_ALERT_EMAIL environment setting overrides .env. "
                                          "Update or remove that setting before continuing.")
            set_key(path, "OWNER_ALERT_EMAIL", target)
            if dotenv_values(path).get("OWNER_ALERT_EMAIL") != target:
                raise click.ClickException("Could not verify the new .env setting.")
        except (OSError, UnicodeError):
            raise click.ClickException("Could not update the project .env. Check permissions and encoding.") from None
        os.environ["OWNER_ALERT_EMAIL"] = target
        click.echo("Owner email saved locally. Restart the CMS to apply the change.")
        if not whatsapp_settings():
            click.echo("WhatsApp still needs setup. Run owner-alerts to see missing settings.")
        if not customer:
            return
        problem = mail_problem(mail_configuration())
        if problem:
            raise click.ClickException(problem)
        ref = "TEST-" + secrets.token_hex(4).upper()
        click.echo(f"Test reference {ref}. No customer record was created.")
        failed = False
        for label, address, purpose, title in (
            ("Customer", customer, "acknowledgement", "Customer acknowledgement test"),
            ("Owner", owner_email(), "owner_alert", "Owner notification test"),
        ):
            try:
                smtp_send(address, f"BEST CONTROL | {title} ({ref})",
                          f"{title}. This is a delivery check only. No action is required.",
                          purpose=purpose, request_ref=ref)
            except (OSError, ValueError) as exc:
                failed = True
                click.echo(f"{label} email: {smtp_failure_reason(exc)}")
            else:
                click.echo(f"{label} email: accepted by SMTP.")
        if failed:
            raise click.ClickException("At least one test email was not confirmed. Check the results above.")
        click.echo("Search each mailbox for the test reference, including spam. Inbox delivery is unverified.")
