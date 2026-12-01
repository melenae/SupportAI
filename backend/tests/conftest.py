import os,tempfile,uuid
from pathlib import Path

TEST_ROOT=Path(tempfile.gettempdir())/f'supportai-pytest-{uuid.uuid4().hex}'
TEST_ROOT.mkdir(parents=True,exist_ok=True)
os.environ['DATABASE_URL']=f'sqlite+aiosqlite:///{TEST_ROOT / "test.db"}'
os.environ['AI_PROVIDER']='mock'
os.environ['OPENAI_API_KEY']=''
os.environ['BOOTSTRAP_ADMIN_EMAIL']=''
os.environ['BOOTSTRAP_ADMIN_PASSWORD']=''

import pytest_asyncio
from sqlalchemy import select
from app.db import Base,engine,SessionLocal
from app.models import User
from app.security import hash_password
from app.seed import seed_demo
from app.main import app
from httpx import ASGITransport,AsyncClient

@pytest_asyncio.fixture(scope='session',autouse=True)
async def database():
    async with engine.begin() as conn:await conn.run_sync(Base.metadata.create_all)
    await seed_demo()
    async with SessionLocal() as db:
        db.add(User(id='test-admin',email='admin@test.local',name='Test Admin',password_hash=hash_password('CorrectHorseBatteryStaple!42'),role='admin',is_active=True))
        db.add(User(id='test-operator',email='operator@test.local',name='Test Operator',password_hash=hash_password('CorrectHorseBatteryStaple!42'),role='operator',is_active=True))
        await db.commit()
    yield
    await engine.dispose()

@pytest_asyncio.fixture
async def client(database):
    async with AsyncClient(transport=ASGITransport(app=app),base_url='http://testserver') as c:yield c

async def login(client,email='admin@test.local'):
    r=await client.post('/api/v1/auth/login',json={'email':email,'password':'CorrectHorseBatteryStaple!42'})
    assert r.status_code==200,r.text
    return r.json()['csrf_token']

@pytest_asyncio.fixture
async def admin_client(database):
    async with AsyncClient(transport=ASGITransport(app=app),base_url='http://testserver') as c:
        csrf=await login(c);c.headers['x-csrf-token']=csrf;yield c

@pytest_asyncio.fixture
async def operator_client(database):
    async with AsyncClient(transport=ASGITransport(app=app),base_url='http://testserver') as c:
        csrf=await login(c,'operator@test.local');c.headers['x-csrf-token']=csrf;yield c
