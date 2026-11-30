"""Staff contact correction and irreversible account retirement."""
import secrets
from sqlalchemy import delete,update,func
from werkzeug.security import generate_password_hash
from app.extensions import db
from app.models.admin import Admin
from app.models.staff_invitation import StaffInvitation
from app.services.communications import email_address

STAFF_ROLES=("sales","catalogue")

def change_staff(admin,action,value):
    if admin.role not in STAFF_ROLES:
        raise ValueError("Only staff accounts can be changed.")
    disabled=False
    fields=dict(password_hash=generate_password_hash(secrets.token_urlsafe(48)),
                mfa_secret=None,mfa_last_step=-1,email_verified_at=None,
                auth_version=Admin.auth_version+1)
    if action=="email":
        if not isinstance(value,str) or len(value)>120:
            raise ValueError("Enter a valid email address.")
        address=email_address(value.strip())
        if len(address)>120 or address.casefold()==admin.email.casefold():
            raise ValueError("Enter a different valid email address.")
        if Admin.query.filter(Admin.id!=admin.id,func.lower(Admin.email)==address.lower()).first():
            raise ValueError("Email already belongs to another account.")
        disabled=bool(admin.mfa_secret or admin.email_verified_at)
        if disabled and admin.is_active:
            raise ValueError("Disable an enrolled account before changing email.")
        fields["email"]=address
    elif action=="remove":
        if value!=admin.username:
            raise ValueError("Confirm permanent removal of the selected employee.")
        # Disable and retire atomically, including never-enrolled accounts.
        suffix=secrets.token_hex(16)
        fields.update(username="removed-"+suffix,email="removed-"+suffix+"@example.invalid",
                      full_name=f"Removed staff #{admin.id}",role="removed",is_active=False)
    else:
        raise ValueError("Unknown staff action.")
    conditions=[Admin.id==admin.id,Admin.role.in_(STAFF_ROLES),Admin.auth_version==admin.auth_version]
    if disabled:
        conditions.append(Admin.is_active.is_(False))
    result=db.session.execute(update(Admin).where(*conditions).values(**fields).execution_options(synchronize_session=False))
    if result.rowcount!=1:
        raise ValueError("Account changed. Reload and retry.")
    db.session.execute(delete(StaffInvitation).where(StaffInvitation.admin_id==admin.id))
    db.session.expire(admin)
