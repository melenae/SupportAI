import asyncio,getpass,uuid
from sqlalchemy import select
from .db import SessionLocal
from .models import User
from .security import hash_password

async def create_admin():
    email=input('Admin email: ').strip().lower();name=input('Admin name: ').strip() or 'Workspace Admin'
    password=getpass.getpass('Password (14+ characters): ')
    if len(password)<14:raise SystemExit('Password must contain at least 14 characters')
    async with SessionLocal() as db:
        if await db.scalar(select(User).where(User.email==email)):raise SystemExit('That email already exists')
        db.add(User(id=str(uuid.uuid4()),email=email,name=name,password_hash=hash_password(password),role='admin',is_active=True));await db.commit()
    print('Admin account created.')

if __name__=='__main__':asyncio.run(create_admin())
