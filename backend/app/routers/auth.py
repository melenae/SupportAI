import time
from collections import defaultdict,deque
from datetime import timedelta
from fastapi import APIRouter,Depends,HTTPException,Request,Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from ..db import get_db
from ..models import User,now
from ..schemas import LoginIn,UserOut
from ..security import COOKIE,CSRF_COOKIE,hash_password,verify_password,create_session,current_session,revoke_session

router=APIRouter(prefix='/api/v1/auth',tags=['auth'])
attempts=defaultdict(deque)

@router.post('/login')
async def login(data:LoginIn,request:Request,response:Response,db:AsyncSession=Depends(get_db)):
    ip=request.client.host if request.client else 'unknown';q=attempts[ip];cutoff=time.monotonic()-300
    while q and q[0]<cutoff:q.popleft()
    if len(q)>=10:raise HTTPException(429,'Too many login attempts; wait five minutes')
    user=await db.scalar(select(User).where(User.email==data.email.lower()))
    if not user or not user.is_active or not verify_password(data.password,user.password_hash):
        q.append(time.monotonic())
        raise HTTPException(401,'Invalid email or password')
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
    db.add(User(id=str(uuid.uuid4()),email=email.lower(),name='Workspace Admin',password_hash=hash_password(password),role='admin',is_active=True))
    await db.commit()
