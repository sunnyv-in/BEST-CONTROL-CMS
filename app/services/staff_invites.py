"""Owner-issued staff invitations. No public registration or owner recovery."""
import hashlib
import hmac
import re
import secrets
import time
from datetime import datetime, timezone
from flask import current_app
from sqlalchemy import update, delete
from werkzeug.security import generate_password_hash
from cryptography.fernet import InvalidToken
import pyotp
from app.extensions import db
from app.models.admin import Admin
from app.models.staff_invitation import StaffInvitation
from app.models.admin_security import AdminActivity
from app.services.admin_mfa import cipher, security_ready, matching_step, enrolled

LIFETIME=1800
MAX_ATTEMPTS=5
TOKEN=re.compile(r"^[A-Za-z0-9_-]{43}$")

def digest(value):
    return hashlib.sha256(value.encode("ascii")).hexdigest()

def otp_digest(token_hash,code):
    return hmac.new(current_app.secret_key.encode(),("staff-invite:"+token_hash+":"+code).encode(),hashlib.sha256).hexdigest()

def eligible(admin):
    return bool(admin and admin.is_active and admin.role in ("sales","catalogue") and not enrolled(admin))

def issue(admin,now=None):
    if not security_ready() or not eligible(admin):
        raise ValueError("Only active, unenrolled staff accounts can receive invitations.")
    token=secrets.token_urlsafe(32)
    otp=f"{secrets.randbelow(100_000_000):08d}"
    hashed=digest(token)
    db.session.execute(delete(StaffInvitation).where(StaffInvitation.admin_id==admin.id))
    db.session.add(StaffInvitation(admin_id=admin.id,version=admin.auth_version,
        token_hash=hashed,email_hash=otp_digest(hashed,otp),expires=int(time.time() if now is None else now)+LIFETIME,
        attempts=0,mfa_attempts=0))
    return token,otp

def active_invite(row,now):
    admin=db.session.get(Admin,row.admin_id) if row else None
    return bool(row and row.expires>now and eligible(admin) and admin.auth_version==row.version)

def verify_email(token,code,now=None):
    now=int(time.time() if now is None else now)
    if not security_ready() or not isinstance(token,str) or not TOKEN.fullmatch(token):
        return None
    hashed=digest(token)
    row=StaffInvitation.query.filter_by(token_hash=hashed).first()
    if not active_invite(row,now) or row.proof_hash or row.attempts>=MAX_ATTEMPTS:
        return None
    valid=isinstance(code,str) and bool(re.fullmatch(r"[0-9]{8}",code)) and hmac.compare_digest(row.email_hash,otp_digest(hashed,code))
    proof=secrets.token_urlsafe(32) if valid else None
    values={"attempts":StaffInvitation.attempts+1}
    if valid:
        values.update(proof_hash=digest(proof),seed=cipher().encrypt(pyotp.random_base32().encode()).decode(),email_hash="")
    result=db.session.execute(update(StaffInvitation).where(StaffInvitation.token_hash==hashed,
        StaffInvitation.version==row.version,StaffInvitation.expires>now,StaffInvitation.proof_hash.is_(None),
        StaffInvitation.attempts<MAX_ATTEMPTS).values(**values).execution_options(synchronize_session=False))
    accepted=result.rowcount==1 and valid
    db.session.commit()
    return proof if accepted else None

def proof_record(proof,now=None):
    now=int(time.time() if now is None else now)
    if not security_ready() or not isinstance(proof,str) or not TOKEN.fullmatch(proof):
        return None
    row=StaffInvitation.query.filter_by(proof_hash=digest(proof)).first()
    return row if active_invite(row,now) and row.seed and row.mfa_attempts<MAX_ATTEMPTS else None

def setup_key(proof,now=None):
    row=proof_record(proof,now)
    if not row:
        return None
    try:
        return cipher().decrypt(row.seed.encode()).decode("ascii")
    except (InvalidToken,ValueError,UnicodeError):
        return None

def activate(proof,password,code,now=None):
    now=int(time.time() if now is None else now)
    row=proof_record(proof,now)
    if not row or not isinstance(password,str) or not 12<=len(password)<=128:
        return False
    seed=setup_key(proof,now)
    if not seed:
        return False
    step=matching_step(seed,code,now)
    # The conditional write reserves an attempt and serializes the following
    # account update with invitation replacement/revocation in SQLite.
    reserved=db.session.execute(update(StaffInvitation).where(StaffInvitation.admin_id==row.admin_id,
        StaffInvitation.proof_hash==digest(proof),StaffInvitation.expires>now,
        StaffInvitation.version==row.version,StaffInvitation.mfa_attempts<MAX_ATTEMPTS)
        .values(mfa_attempts=StaffInvitation.mfa_attempts+1).execution_options(synchronize_session=False))
    if reserved.rowcount!=1:
        db.session.rollback()
        return False
    if step is None:
        db.session.commit()
        return False
    result=db.session.execute(update(Admin).where(Admin.id==row.admin_id,Admin.auth_version==row.version,
        Admin.is_active.is_(True),Admin.role.in_(("sales","catalogue")),Admin.mfa_secret.is_(None))
        .values(password_hash=generate_password_hash(password),mfa_secret=row.seed,mfa_last_step=step,
                email_verified_at=datetime.fromtimestamp(now,timezone.utc).replace(tzinfo=None),
                auth_version=Admin.auth_version+1).execution_options(synchronize_session=False))
    if result.rowcount!=1:
        db.session.rollback()
        return False
    db.session.add(AdminActivity(actor_id=row.admin_id,event="staff_invitation_activated",target="email and authenticator verified"))
    db.session.execute(delete(StaffInvitation).where(StaffInvitation.admin_id==row.admin_id))
    db.session.commit()
    return True
