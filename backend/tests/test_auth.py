import pytest
from conftest import login

@pytest.mark.asyncio
async def test_protected_endpoint_rejects_anonymous(client):
    assert (await client.get('/api/v1/dashboard')).status_code==401

@pytest.mark.asyncio
async def test_login_returns_user_and_csrf_cookie(client):
    r=await client.post('/api/v1/auth/login',json={'email':'admin@test.local','password':'CorrectHorseBatteryStaple!42'})
    assert r.status_code==200 and r.json()['user']['role']=='admin'
    assert r.json()['csrf_token'] and 'httponly' in r.headers.get('set-cookie','').lower()

@pytest.mark.asyncio
async def test_bad_password_rejected(client):
    r=await client.post('/api/v1/auth/login',json={'email':'admin@test.local','password':'incorrect'})
    assert r.status_code==401

@pytest.mark.asyncio
async def test_post_requires_csrf(admin_client):
    admin_client.headers.pop('x-csrf-token',None)
    r=await admin_client.post('/api/v1/tickets/TKT-01042/take-over')
    assert r.status_code==403

@pytest.mark.asyncio
async def test_operator_cannot_change_admin_settings(operator_client):
    r=await operator_client.patch('/api/v1/agent/config',json={'top_k':8})
    assert r.status_code==403

@pytest.mark.asyncio
async def test_operator_cannot_create_users(operator_client):
    r=await operator_client.post('/api/v1/users',json={'email':'new@test.local','name':'New','password':'LongPasswordForTest!23','role':'operator'})
    assert r.status_code==403

@pytest.mark.asyncio
async def test_admin_can_create_operator(admin_client):
    r=await admin_client.post('/api/v1/users',json={'email':'new-op@test.local','name':'New Operator','password':'LongPasswordForTest!23','role':'operator'})
    assert r.status_code==201 and r.json()['role']=='operator'

@pytest.mark.asyncio
async def test_logout_revokes_session(admin_client):
    assert (await admin_client.post('/api/v1/auth/logout')).status_code==200
    assert (await admin_client.get('/api/v1/auth/me')).status_code==401
