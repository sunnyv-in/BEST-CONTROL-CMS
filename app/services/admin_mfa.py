"""Mandatory TOTP, encrypted seeds, single-use codes and bounded CMS sessions."""
import os
import time
import re
import hmac
from datetime import datetime, timezone
from flask import current_app, session
from flask_login import login_user
from cryptography.fernet import Fernet, InvalidToken
import pyotp
from sqlalchemy import update
from sqlalchemy.exc import SQLAlchemyError
from app.extensions import db
from app.models.admin import Admin

def cipher():
    key=current_app.config.get("ADMIN_MFA_KEY") or os.getenv("ADMIN_MFA_KEY","")
    try:
        return Fernet(key.encode("ascii"))
    except (ValueError,UnicodeError,AttributeError):
        return None

def security_ready():
    key=current_app.secret_key
    return bool(isinstance(key,str) and len(key)>=48 and len(set(key))>=16 and cipher() is not None)

def matching_step(seed,code,now=None):
    if not isinstance(code,str) or not re.fullmatch(r"[0-9]{6}",code):
        return None
    step=int((time.time() if now is None else now)//30)
    otp=pyotp.TOTP(seed)
    for candidate in (step+1,step,step-1):
        if candidate>=0 and hmac.compare_digest(otp.at(candidate*30),code):
            return candidate
    return None

def enrolled(admin):
    return bool(admin.mfa_secret and admin.email_verified_at)

def consume_code(admin,code,now=None):
    if not security_ready() or not admin.is_active or not enrolled(admin):
        return False
    try:
        seed=cipher().decrypt(admin.mfa_secret.encode("ascii")).decode("ascii")
        step=matching_step(seed,code,now)
    except (InvalidToken,ValueError,UnicodeError,TypeError):
        return False
    if step is None:
        return False
    try:
        result=db.session.execute(update(Admin).where(Admin.id==admin.id,
            Admin.auth_version==admin.auth_version,Admin.is_active.is_(True),
            Admin.mfa_last_step<step,Admin.mfa_secret==admin.mfa_secret)
            .values(mfa_last_step=step).execution_options(synchronize_session=False))
        accepted=result.rowcount==1
        db.session.commit()
        return accepted
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Unable to verify administrator authenticator")
        return False

def enroll(admin,seed,step,email):
    if not security_ready():
        raise ValueError("Configure a strong SECRET_KEY and separate ADMIN_MFA_KEY first.")
    admin.email=email
    admin.email_verified_at=datetime.now(timezone.utc).replace(tzinfo=None)
    admin.mfa_secret=cipher().encrypt(seed.encode("ascii")).decode("ascii")
    admin.mfa_last_step=step
    admin.auth_version=(admin.auth_version or 0)+1

def start_session(admin,expected_id=None):
    session.clear()
    now=int(time.time())
    if not login_user(admin,remember=False,fresh=True):
        return False
    if expected_id is not None:
        # Bind the session to the credentials actually verified, not a concurrent reset.
        session["_user_id"]=expected_id
    session["mfa_at"]=now
    session["mfa_last"]=now
    session.permanent=True
    # Clear any remember cookie left from an earlier version.
    session["_remember"]="clear"
    return True

def session_valid(now=None):
    now=int(time.time() if now is None else now)
    started=session.get("mfa_at")
    last=session.get("mfa_last")
    if type(started) is not int or type(last) is not int or not (started<=last<=now):
        return False
    if now-started>=8*3600 or now-last>=30*60:
        return False
    session["mfa_last"]=now
    return True
