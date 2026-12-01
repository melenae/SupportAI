import hashlib, hmac, secrets
from datetime import timedelta
from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from .config import settings
from .db import get_db
from .models import User, WebSession, now

COOKIE="supportai_session"
CSRF_COOKIE="supportai_csrf"

def hash_password(password: str) -> str:
    salt=secrets.token_bytes(16)
    digest=hashlib.scrypt(password.encode(),salt=salt,n=2**15,r=8,p=1,dklen=64,maxmem=128*1024*1024)
    return "scrypt$"+salt.hex()+"$"+digest.hex()

def verify_password(password: str, encoded: str) -> bool:
    try:
        algo,salt_hex,digest_hex=encoded.split("$",2)
        if algo!="scrypt": return False
        actual=hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt_hex),n=2**15,r=8,p=1,dklen=64,maxmem=128*1024*1024)
        return hmac.compare_digest(actual,bytes.fromhex(digest_hex))
    except (ValueError,TypeError): return False

async def create_session(db: AsyncSession,user: User,response: Response):
    raw=secrets.token_urlsafe(32); csrf=secrets.token_urlsafe(24)
    token_hash=hashlib.sha256(raw.encode()).hexdigest()
    db.add(WebSession(token_hash=token_hash,user_id=user.id,csrf_token=csrf,expires_at=now()+timedelta(hours=settings.session_ttl_hours)))
    response.set_cookie(COOKIE,raw,max_age=settings.session_ttl_hours*3600,httponly=True,secure=settings.cookie_secure,samesite="lax",path="/")
    response.set_cookie(CSRF_COOKIE,csrf,max_age=settings.session_ttl_hours*3600,httponly=False,secure=settings.cookie_secure,samesite="lax",path="/")
    return csrf

async def current_session(request: Request,db: AsyncSession=Depends(get_db)):
    raw=request.cookies.get(COOKIE)
    if not raw: raise HTTPException(401,"Authentication required")
    token_hash=hashlib.sha256(raw.encode()).hexdigest()
    session=await db.get(WebSession,token_hash)
    expiry=session.expires_at
    if expiry and expiry.tzinfo is None:expiry=expiry.replace(tzinfo=now().tzinfo)
    if not session or not expiry or expiry<=now():
        if session: await db.delete(session); await db.commit()
        raise HTTPException(401,"Session expired")
    user=await db.get(User,session.user_id)
    if not user or not user.is_active: raise HTTPException(401,"Account unavailable")
    if request.method not in {"GET","HEAD","OPTIONS"}:
        csrf_cookie=request.cookies.get(CSRF_COOKIE); csrf_header=request.headers.get("x-csrf-token")
        if not csrf_cookie or not csrf_header or not hmac.compare_digest(csrf_cookie,session.csrf_token) or not hmac.compare_digest(csrf_header,session.csrf_token):
            raise HTTPException(403,"CSRF validation failed")
        origin=request.headers.get("origin")
        if origin and origin.rstrip("/")!=str(request.base_url).rstrip("/"):
            raise HTTPException(403,"Cross-origin request rejected")
    return user

def require_role(*roles):
    async def dependency(user: User=Depends(current_session)):
        if user.role not in roles: raise HTTPException(403,"Insufficient permissions")
        return user
    return dependency

async def revoke_session(request: Request,response: Response,db: AsyncSession):
    raw=request.cookies.get(COOKIE)
    if raw: await db.execute(delete(WebSession).where(WebSession.token_hash==hashlib.sha256(raw.encode()).hexdigest()))
    response.delete_cookie(COOKIE,path="/");response.delete_cookie(CSRF_COOKIE,path="/")
