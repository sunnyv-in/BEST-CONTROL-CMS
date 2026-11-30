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
        if admin is None:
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
