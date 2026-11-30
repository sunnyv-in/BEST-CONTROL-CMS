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
