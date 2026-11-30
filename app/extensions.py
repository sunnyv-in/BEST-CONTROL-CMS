from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_migrate import Migrate

db = SQLAlchemy()

login_manager = LoginManager()

login_manager.login_view = "admin.login"
login_manager.login_message = "Please log in to continue."
login_manager.login_message_category = "warning"

migrate = Migrate()


@login_manager.user_loader
def load_user(user_id):
    # Import here to avoid circular imports
    from app.models import Admin

    try:
        ident,version=user_id.split(":",1)
        admin=db.session.get(Admin,int(ident))
        if admin and admin.is_active and admin.auth_version==int(version):
            return admin
    except (ValueError,AttributeError):
        pass
    return None