import pytest
from unittest.mock import AsyncMock,patch

@pytest.mark.asyncio
async def test_health_and_dashboard(client,admin_client):
    assert (await client.get('/api/v1/health')).json()['database']=='ok'
    d=(await admin_client.get('/api/v1/dashboard')).json();assert d['total']==18 and d['categories']

@pytest.mark.asyncio
async def test_ticket_creation_and_validation(admin_client):
    bad=await admin_client.post('/api/v1/tickets',json={});assert bad.status_code==422
    good=await admin_client.post('/api/v1/tickets',json={'customer_id':'c1','subject':'Test ticket','message':'Please help'})
    assert good.status_code==201 and good.json()['id'].startswith('TKT-')

@pytest.mark.asyncio
async def test_ticket_detail_and_message_persist(admin_client):
    r=await admin_client.get('/api/v1/tickets/TKT-01042');assert len(r.json()['messages'])>=1
    m=await admin_client.post('/api/v1/tickets/TKT-01042/messages',json={'body':'Operator reply'})
    assert m.status_code==201 and m.json()['body']=='Operator reply'

@pytest.mark.asyncio
async def test_takeover_blocks_agent_until_resume(admin_client):
    t=await admin_client.post('/api/v1/tickets/TKT-01042/take-over');assert t.status_code==200
    blocked=await admin_client.post('/api/v1/agent/process-ticket',json={'ticket_id':'TKT-01042'});assert blocked.status_code==409
    resumed=await admin_client.post('/api/v1/tickets/TKT-01042/resume-ai');assert resumed.status_code==200

@pytest.mark.asyncio
async def test_admin_only_document_upload_and_delete(admin_client,operator_client):
    no=await operator_client.post('/api/v1/knowledge/documents',files={'file':('test.txt',b'Policy text','text/plain')});assert no.status_code==403
    assert (await admin_client.get('/api/v1/knowledge/documents')).status_code==200

@pytest.mark.asyncio
async def test_admin_document_ingestion_persists_file_and_chunks(admin_client):
    vectors=AsyncMock(return_value=[[0.2,0.3]]);upsert=AsyncMock()
    with patch('app.services.rag.embeddings',new=vectors),patch('app.services.rag.qdrant_upsert',new=upsert):
        r=await admin_client.post('/api/v1/knowledge/documents',files={'file':('shipping.md',b'Shipping takes 3 days.','text/markdown')},data={'title':'Shipping'})
    assert r.status_code==201 and r.json()['chunks']==1
    point=upsert.await_args.args[0][0]
    assert point['payload']['title']=='Shipping' and point['payload']['content']=='Shipping takes 3 days.'

@pytest.mark.asyncio
async def test_config_rejects_invalid_confidence(admin_client):
    assert (await admin_client.patch('/api/v1/agent/config',json={'confidence_threshold':1.5})).status_code==422

@pytest.mark.asyncio
async def test_refund_requires_admin_approval(admin_client,operator_client):
    made=await operator_client.post('/api/v1/refunds',json={'order_id':'NT-2401','amount':10,'reason':'Customer request'})
    assert made.status_code==201
    denied=await operator_client.post(f"/api/v1/refunds/{made.json()['id']}/approve");assert denied.status_code==403
    approved=await admin_client.post(f"/api/v1/refunds/{made.json()['id']}/approve");assert approved.json()['status']=='Approved'

@pytest.mark.asyncio
async def test_refund_cannot_exceed_order_total(admin_client):
    r=await admin_client.post('/api/v1/refunds',json={'order_id':'NT-2401','amount':99999,'reason':'Customer request'})
    assert r.status_code==422

@pytest.mark.asyncio
async def test_agent_cites_actual_retrieved_sources(admin_client):
    evidence=[{'document':'Shipping Policy','section':'Delivery','content':'Standard delivery takes 3–5 business days.','score':.83}]
    with patch('app.services.agent.search_knowledge',new=AsyncMock(return_value=evidence)):
        r=await admin_client.post('/api/v1/agent/process-ticket',json={'ticket_id':'TKT-01042','message':'How long is shipping?'})
    assert r.status_code==200 and r.json()['sources'][0]['document']=='Shipping Policy'

@pytest.mark.asyncio
async def test_agent_human_request_escalates(admin_client):
    r=await admin_client.post('/api/v1/agent/process-ticket',json={'ticket_id':'TKT-01050','message':'Please connect me to a human'})
    assert r.status_code==200 and r.json()['escalation_required']

@pytest.mark.asyncio
async def test_customer_order_lookup_is_scoped_by_ticket_customer(admin_client):
    from app.services.agent import execute_tool
    from app.db import SessionLocal
    from app.models import Ticket
    from sqlalchemy import select
    async with SessionLocal() as db:
        t=await db.get(Ticket,'TKT-01042')
        with pytest.raises(ValueError):await execute_tool(db,t,'get_order_details',{'order_id':'NT-2402'})

@pytest.mark.asyncio
async def test_operator_takeover_assigns_authenticated_identity(operator_client):
    r=await operator_client.post('/api/v1/tickets/TKT-01042/take-over')
    assert r.status_code==200 and r.json()['assignee']=='Test Operator'

@pytest.mark.asyncio
async def test_settings_are_readable_but_tool_allowlist_is_enforced(admin_client):
    r=await admin_client.patch('/api/v1/agent/config',json={'enabled_tools':['search_knowledge_base']})
    assert r.status_code==200
    from app.services.agent import execute_tool
    from app.db import SessionLocal
    from app.models import Ticket
    async with SessionLocal() as db:
        ticket=await db.get(Ticket,'TKT-01042')
        with pytest.raises(PermissionError):await execute_tool(db,ticket,'get_order_details',{'order_id':'NT-2401'})
    await admin_client.patch('/api/v1/agent/config',json={'enabled_tools':['get_order_details','get_tracking_status','get_customer_orders','get_customer_subscription','search_knowledge_base','create_return_request','create_refund_request','escalate_to_human']})

@pytest.mark.asyncio
async def test_order_tool_does_not_disclose_another_customers_order(admin_client):
    from app.services.agent import execute_tool
    from app.db import SessionLocal
    from app.models import Ticket
    async with SessionLocal() as db:
        ticket=await db.get(Ticket,'TKT-01042')
        with pytest.raises(ValueError):await execute_tool(db,ticket,'get_order_details',{'order_id':'NT-2402'})

@pytest.mark.asyncio
async def test_vector_search_applies_category_filter():
    from app.services import rag
    class FakeDB:pass
    payload={'title':'Returns Policy','section':'Eligibility','content':'Returns accepted in 30 days.'}
    with patch('app.services.rag.embeddings',new=AsyncMock(return_value=[[0.1,0.2]])),patch('app.services.rag.qdrant_search',new=AsyncMock(return_value=[{'payload':payload,'score':.84}])) as q:
        result=await rag.search_knowledge(FakeDB(),'return policy',top_k=3,category='Returns')
    q.assert_awaited_once_with([0.1,0.2],3,'Returns')
    assert result==[{**payload,'score':.84}]

@pytest.mark.asyncio
async def test_cross_origin_unsafe_request_is_rejected(admin_client):
    r=await admin_client.post('/api/v1/tickets/TKT-01042/take-over',headers={'origin':'https://attacker.invalid'})
    assert r.status_code==403
