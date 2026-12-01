import time,asyncio
from collections import defaultdict,deque
from datetime import timedelta
from fastapi import APIRouter,Depends,HTTPException,Request,Response
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from ..db import get_db
from ..models import User,now
from ..schemas import LoginIn,UserOut
from ..security import COOKIE,CSRF_COOKIE,hash_password,verify_password,create_session,current_session,revoke_session

router=APIRouter(prefix='/api/v1/auth',tags=['auth'])
attempts=defaultdict(deque)
attempt_lock=asyncio.Lock()
DUMMY_PASSWORD_HASH=hash_password('SupportAI invalid login timing only')

@router.post('/login')
async def login(data:LoginIn,request:Request,response:Response,db:AsyncSession=Depends(get_db)):
    ip=request.client.host if request.client else 'unknown';q=attempts[ip];cutoff=time.monotonic()-300
    async with attempt_lock:
        while q and q[0]<cutoff:q.popleft()
        if len(q)>=10:raise HTTPException(429,'Too many login attempts; wait five minutes')
        q.append(time.monotonic())
    user=await db.scalar(select(User).where(User.email==data.email.lower()))
    valid=await run_in_threadpool(verify_password,data.password,user.password_hash if user else DUMMY_PASSWORD_HASH)
    if not user or not user.is_active or not valid:
        raise HTTPException(401,'Invalid email or password')
    async with attempt_lock:q.clear()
    csrf=await create_session(db,user,response);await db.commit()
    return {'user':UserOut.model_validate(user),'csrf_token':csrf}

@router.get('/me')
async def me(request:Request,user:User=Depends(current_session)):
    return {'user':UserOut.model_validate(user),'csrf_token':request.cookies.get(CSRF_COOKIE)}

@router.post('/logout')
async def logout(request:Request,response:Response,db:AsyncSession=Depends(get_db),_user:User=Depends(current_session)):
    await revoke_session(request,response,db);await db.commit();return {'ok':True}

async def bootstrap_admin(db:AsyncSession,email:str,password:str):
    if not email and not password:return
    if not email or len(password)<14:raise RuntimeError('Set BOOTSTRAP_ADMIN_EMAIL and a BOOTSTRAP_ADMIN_PASSWORD with at least 14 characters')
    existing=await db.scalar(select(User).where(User.email==email.lower()))
    if existing:return
    import uuid
    password_hash=await run_in_threadpool(hash_password,password)
    db.add(User(id=str(uuid.uuid4()),email=email.lower(),name='Workspace Admin',password_hash=password_hash,role='admin',is_active=True))
    await db.commit()
