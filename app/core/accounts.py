"""User accounts + encrypted BYOK vault.

Users can bring their own platform/API keys (Meta, TikTok, YouTube, X,
OpenRouter, Postiz...) while Fookin Clipped's own app approvals are pending.
Keys are Fernet-encrypted at rest with VAULT_ENCRYPTION_KEY (env only);
the API only ever returns masked values. Without the env key, vault
writes are refused — never store plaintext secrets.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text, select

from config.settings import settings
from core.database import AsyncSessionLocal, Base


class User(Base):
    __tablename__ = "users"
    id = Column(String(36), primary_key=True)
    email = Column(String(320), unique=True, index=True, nullable=False)
    password_hash = Column(String(256), nullable=False)
    plan = Column(String(32), default="free")  # free | starter | pro
    clips_used_month = Column(Integer, default=0)
    usage_month = Column(String(7), default="")  # YYYY-MM
    stripe_customer_id = Column(String(128), nullable=True)
    is_admin = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class Session(Base):
    __tablename__ = "sessions"
    token_hash = Column(String(64), primary_key=True)
    user_id = Column(String(36), index=True, nullable=False)
    expires_at = Column(DateTime, nullable=False)


class VaultEntry(Base):
    __tablename__ = "vault_entries"
    id = Column(String(36), primary_key=True)
    user_id = Column(String(36), index=True, nullable=False)
    provider = Column(String(64), nullable=False)  # meta|tiktok|youtube|x|openrouter|postiz|...
    label = Column(String(128), default="")
    ciphertext = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)


PLAN_CLIP_LIMITS = {"free": 3, "creator": 100, "starter": 100, "pro": 300}


def _hash_password(password: str, salt: Optional[str] = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 600_000)
    return f"{salt}${digest.hex()}"


def _check_password(password: str, stored: str) -> bool:
    try:
        salt, _ = stored.split("$", 1)
    except ValueError:
        return False
    return hmac.compare_digest(_hash_password(password, salt), stored)


def _fernet():
    key = getattr(settings, "VAULT_ENCRYPTION_KEY", "")
    if not key:
        raise RuntimeError(
            "VAULT_ENCRYPTION_KEY not set — refusing to store keys unencrypted. "
            "Generate: python -c \"from cryptography.fernet import Fernet; "
            "print(Fernet.generate_key().decode())\" and put it in engine env."
        )
    from cryptography.fernet import Fernet
    return Fernet(key.encode())


async def register(email: str, password: str) -> Dict[str, Any]:
    email = email.strip().lower()
    if "@" not in email or len(password) < 8:
        raise ValueError("Valid email and 8+ character password required")
    async with AsyncSessionLocal() as s:
        existing = (await s.execute(select(User).where(User.email == email))).scalar_one_or_none()
        if existing:
            raise ValueError("Account already exists — log in")
        user = User(id=str(uuid.uuid4()), email=email,
                    password_hash=_hash_password(password))
        s.add(user)
        await s.commit()
        return await _new_session(s, user)


async def login(email: str, password: str) -> Dict[str, Any]:
    async with AsyncSessionLocal() as s:
        user = (await s.execute(
            select(User).where(User.email == email.strip().lower()))).scalar_one_or_none()
        if not user or not _check_password(password, user.password_hash):
            raise ValueError("Invalid email or password")
        return await _new_session(s, user)


async def _new_session(s, user: User) -> Dict[str, Any]:
    token = secrets.token_urlsafe(32)
    s.add(Session(token_hash=hashlib.sha256(token.encode()).hexdigest(),
                  user_id=user.id,
                  expires_at=datetime.utcnow() + timedelta(days=30)))
    await s.commit()
    return {"token": token, "user": public_user(user)}


def public_user(user: User) -> Dict[str, Any]:
    admin = bool(user.is_admin)
    return {"id": user.id, "email": user.email,
            "plan": "pro" if admin else user.plan,
            "clips_used_month": user.clips_used_month,
            "clip_limit": None if admin else PLAN_CLIP_LIMITS.get(user.plan, 3),
            "unlimited": admin,
            "is_admin": admin}


async def ensure_owner() -> Optional[str]:
    """Seed/promote the owner account from OWNER_EMAIL/OWNER_PASSWORD env.

    Created on startup if absent; promoted to admin+pro if it already
    exists (password untouched unless OWNER_RESET_PASSWORD=true).
    Returns owner email or None. Never logs the password.
    """
    email = (getattr(settings, "OWNER_EMAIL", "") or "").strip().lower()
    password = getattr(settings, "OWNER_PASSWORD", "") or ""
    if not email or "@" not in email:
        return None
    async with AsyncSessionLocal() as s:
        user = (await s.execute(select(User).where(User.email == email))).scalar_one_or_none()
        if user is None:
            if len(password) < 8:
                return None
            user = User(id=str(uuid.uuid4()), email=email,
                        password_hash=_hash_password(password),
                        plan="pro", is_admin=True)
            s.add(user)
        else:
            user.is_admin = True
            user.plan = "pro"
            if getattr(settings, "OWNER_RESET_PASSWORD", False) and len(password) >= 8:
                user.password_hash = _hash_password(password)
        await s.commit()
        return email


async def user_for_token(token: str) -> Optional[User]:
    if not token:
        return None
    async with AsyncSessionLocal() as s:
        sess = (await s.execute(select(Session).where(
            Session.token_hash == hashlib.sha256(token.encode()).hexdigest()
        ))).scalar_one_or_none()
        if not sess or sess.expires_at < datetime.utcnow():
            return None
        return (await s.execute(select(User).where(User.id == sess.user_id))).scalar_one_or_none()


async def check_and_count_clip(user: User) -> None:
    month = datetime.utcnow().strftime("%Y-%m")
    async with AsyncSessionLocal() as s:
        fresh = (await s.execute(select(User).where(User.id == user.id))).scalar_one()
        if fresh.usage_month != month:
            fresh.usage_month, fresh.clips_used_month = month, 0
        limit = PLAN_CLIP_LIMITS.get(fresh.plan, 3)
        if not fresh.is_admin and fresh.clips_used_month >= limit:
            raise ValueError(
                f"{fresh.plan.title()} plan limit reached ({limit} clips/month) — upgrade to keep clipping")
        fresh.clips_used_month += 1
        await s.commit()


async def vault_put(user: User, provider: str, secret: str, label: str = "") -> Dict[str, Any]:
    token = _fernet().encrypt(secret.encode()).decode()
    async with AsyncSessionLocal() as s:
        entry = VaultEntry(id=str(uuid.uuid4()), user_id=user.id,
                           provider=provider.lower().strip(), label=label,
                           ciphertext=token)
        s.add(entry)
        await s.commit()
        return _vault_public(entry)


async def vault_list(user: User) -> List[Dict[str, Any]]:
    async with AsyncSessionLocal() as s:
        rows = (await s.execute(select(VaultEntry).where(
            VaultEntry.user_id == user.id))).scalars().all()
        return [_vault_public(r) for r in rows]


async def vault_get(user: User, provider: str) -> Optional[str]:
    """Server-side only: decrypt for use in a publish/AI call. Never returned by API."""
    async with AsyncSessionLocal() as s:
        row = (await s.execute(select(VaultEntry).where(
            VaultEntry.user_id == user.id,
            VaultEntry.provider == provider.lower().strip(),
        ).order_by(VaultEntry.created_at.desc()))).scalars().first()
        if not row:
            return None
        return _fernet().decrypt(row.ciphertext.encode()).decode()


async def vault_delete(user: User, entry_id: str) -> bool:
    async with AsyncSessionLocal() as s:
        row = (await s.execute(select(VaultEntry).where(
            VaultEntry.id == entry_id, VaultEntry.user_id == user.id))).scalar_one_or_none()
        if not row:
            return False
        await s.delete(row)
        await s.commit()
        return True


def _vault_public(entry: VaultEntry) -> Dict[str, Any]:
    return {"id": entry.id, "provider": entry.provider, "label": entry.label,
            "masked": "••••••••", "created_at": entry.created_at.isoformat()}
