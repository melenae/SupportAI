import json,uuid,re
import logging
from datetime import datetime,timezone
from pathlib import Path
from fastapi import APIRouter,Depends,HTTPException,UploadFile,File,Form,Request
from sqlalchemy import select,func,case
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from ..db import get_db
from ..models import *
from ..schemas import *
from ..security import current_session,require_role,hash_password
from ..config import settings
from ..services.rag import extract_text,ingest_document,search_knowledge,qdrant_delete
from ..services.agent import process

router=APIRouter(prefix='/api/v1')
logger=logging.getLogger('supportai.knowledge')
operator=Depends(require_role('admin','operator'));admin=Depends(require_role('admin'))

def iso(d):return d.isoformat() if d else None
async def ticket_json(db,t):
    customer=await db.get(Customer,t.customer_id)
    messages=(await db.scalars(select(Message).where(Message.ticket_id==t.id).order_by(Message.id))).all()
    last=messages[-1] if messages else None
    return {'id':t.id,'customer_id':t.customer_id,'customer':{'id':customer.id,'name':customer.name,'email':customer.email} if customer else None,'subject':t.subject,'category':t.category,'priority':t.priority,'status':t.status,'assignee':t.assignee,'handling':t.handling,'summary':t.summary,'escalation_reason':t.escalation_reason,'created_at':iso(t.created_at),'updated_at':iso(t.updated_at),'message_count':len(messages),'last_message':{'body':last.body,'created_at':iso(last.created_at)} if last else None}

@router.get('/health')
async def health(db:AsyncSession=Depends(get_db)):
    try:await db.execute(select(1));db_status='ok'
    except Exception:db_status='unavailable'
    return {'status':'ok' if db_status=='ok' else 'degraded','database':db_status,'ai_provider':settings.ai_provider,'openai_configured':bool(settings.openai_api_key)}

@router.get('/dashboard')
async def dashboard(_=operator,db:AsyncSession=Depends(get_db)):
    statuses=(await db.execute(select(Ticket.status,func.count()).group_by(Ticket.status))).all()
    categories=(await db.execute(select(Ticket.category,func.count()).group_by(Ticket.category).order_by(func.count().desc()))).all()
    total=await db.scalar(select(func.count()).select_from(Ticket)) or 0
    resolved=await db.scalar(select(func.count()).select_from(Ticket).where(Ticket.status.in_(['Resolved','Closed']))) or 0
    ai=await db.scalar(select(func.count()).select_from(Ticket).where(Ticket.status.in_(['Resolved','Closed']),Ticket.handling=='ai')) or 0
    open_count=await db.scalar(select(func.count()).select_from(Ticket).where(Ticket.status.not_in(['Resolved','Closed']))) or 0
    escalated=await db.scalar(select(func.count()).select_from(Ticket).where(Ticket.status=='Escalated')) or 0
    recent=(await db.scalars(select(Ticket).order_by(Ticket.updated_at.desc()).limit(6))).all()
    return {'total':total,'open':open_count,'ai_resolved':ai,'escalated':escalated,'resolution_rate':round(resolved/total*100) if total else 0,'ai_resolution_rate':round(ai/resolved*100) if resolved else 0,'status':[{'status':x,'count':n} for x,n in statuses],'categories':[{'category':x,'count':n} for x,n in categories],'recent':[await ticket_json(db,t) for t in recent]}

@router.get('/tickets')
async def list_tickets(status:str|None=None,category:str|None=None,priority:str|None=None,handling:str|None=None,assignee:str|None=None,limit:int=100,offset:int=0,_=operator,db:AsyncSession=Depends(get_db)):
    q=select(Ticket)
    for col,val in ((Ticket.status,status),(Ticket.category,category),(Ticket.priority,priority),(Ticket.handling,handling),(Ticket.assignee,assignee)):
        if val:q=q.where(col==val)
    total=await db.scalar(select(func.count()).select_from(q.subquery())) or 0
    items=(await db.scalars(q.order_by(Ticket.updated_at.desc()).offset(max(0,offset)).limit(min(max(limit,1),200)))).all()
    return {'items':[await ticket_json(db,t) for t in items],'total':total,'limit':min(max(limit,1),200),'offset':max(0,offset)}

@router.post('/tickets',status_code=201)
async def create_ticket(data:TicketCreate,_=operator,db:AsyncSession=Depends(get_db)):
    if not await db.get(Customer,data.customer_id):raise HTTPException(404,'Customer not found')
    t=Ticket(id='TKT-'+uuid.uuid4().hex[:8].upper(),customer_id=data.customer_id,subject=data.subject,category='Other',priority='P3',status='Open')
    db.add(t);await db.flush();db.add(Message(ticket_id=t.id,sender='customer',body=data.message));await db.commit();await db.refresh(t);return await ticket_json(db,t)

@router.get('/tickets/{ticket_id}')
async def get_ticket(ticket_id:str,_=operator,db:AsyncSession=Depends(get_db)):
    t=await db.get(Ticket,ticket_id)
    if not t:raise HTTPException(404,'Ticket not found')
    out=await ticket_json(db,t)
    msgs=(await db.scalars(select(Message).where(Message.ticket_id==ticket_id).order_by(Message.id))).all()
    notes=(await db.scalars(select(InternalNote).where(InternalNote.ticket_id==ticket_id).order_by(InternalNote.id))).all()
    tools=(await db.scalars(select(ToolExecution).where(ToolExecution.ticket_id==ticket_id).order_by(ToolExecution.id.desc()))).all()
    try:sources=await search_knowledge(db,t.subject,5)
    except Exception:sources=[]
    out.update({'messages':[{'id':m.id,'ticket_id':m.ticket_id,'sender':m.sender,'body':m.body,'created_at':iso(m.created_at)} for m in msgs], 'notes':[{'id':n.id,'body':n.body,'author':n.author,'created_at':iso(n.created_at)} for n in notes], 'tools':[{'id':x.id,'tool':x.tool,'status':x.status,'result':x.result,'created_at':iso(x.created_at)} for x in tools], 'sources':[{'title':s.get('document'),'section':s.get('section'),'content':s.get('content'),'score':s.get('score')} for s in sources]})
    return out

@router.patch('/tickets/{ticket_id}')
async def patch_ticket(ticket_id:str,data:TicketPatch,_=operator,db:AsyncSession=Depends(get_db)):
    t=await db.get(Ticket,ticket_id)
    if not t:raise HTTPException(404,'Ticket not found')
    for key,value in data.model_dump(exclude_none=True).items():setattr(t,key,value)
    t.updated_at=now();await db.commit();return await ticket_json(db,t)

@router.get('/tickets/{ticket_id}/messages')
async def ticket_messages(ticket_id:str,_=operator,db:AsyncSession=Depends(get_db)):
    if not await db.get(Ticket,ticket_id):raise HTTPException(404,'Ticket not found')
    ms=(await db.scalars(select(Message).where(Message.ticket_id==ticket_id).order_by(Message.id))).all()
    return [{'id':m.id,'ticket_id':m.ticket_id,'sender':m.sender,'body':m.body,'created_at':iso(m.created_at)} for m in ms]

@router.post('/tickets/{ticket_id}/messages',status_code=201)
async def add_message(ticket_id:str,data:MessageIn,user:User=operator,db:AsyncSession=Depends(get_db)):
    t=await db.get(Ticket,ticket_id)
    if not t:raise HTTPException(404,'Ticket not found')
    if data.sender=='operator':t.handling='human';t.assignee=user.name
    m=Message(ticket_id=ticket_id,sender=data.sender,body=data.body);t.updated_at=now();db.add(m);await db.commit();await db.refresh(m)
    return {'id':m.id,'ticket_id':m.ticket_id,'sender':m.sender,'body':m.body,'created_at':iso(m.created_at)}

@router.post('/tickets/{ticket_id}/notes',status_code=201)
async def add_note(ticket_id:str,data:NoteIn,user:User=operator,db:AsyncSession=Depends(get_db)):
    if not await db.get(Ticket,ticket_id):raise HTTPException(404,'Ticket not found')
    db.add(InternalNote(ticket_id=ticket_id,body=data.body,author=user.name));await db.commit();return {'ok':True}

@router.post('/tickets/{ticket_id}/take-over')
async def takeover(ticket_id:str,user:User=operator,db:AsyncSession=Depends(get_db)):
    t=await db.get(Ticket,ticket_id)
    if not t:raise HTTPException(404,'Ticket not found')
    t.handling='human';t.assignee=user.name;t.status='In Progress';t.updated_at=now();await db.commit();return await ticket_json(db,t)

@router.post('/tickets/{ticket_id}/resume-ai')
async def resume(ticket_id:str,_=operator,db:AsyncSession=Depends(get_db)):
    t=await db.get(Ticket,ticket_id)
    if not t:raise HTTPException(404,'Ticket not found')
    if t.status=='Escalated':raise HTTPException(409,'Resolve the escalation before resuming AI')
    t.handling='ai';t.assignee='AI Agent';t.status='Open';t.updated_at=now();await db.commit();return await ticket_json(db,t)

@router.post('/tickets/{ticket_id}/escalate')
async def escalate(ticket_id:str,request:Request,_=operator,db:AsyncSession=Depends(get_db)):
    b=await request.json();t=await db.get(Ticket,ticket_id)
    if not t:raise HTTPException(404,'Ticket not found')
    reason=str(b.get('reason','Operator requested handoff'));summary=str(b.get('summary',t.summary or 'Review conversation'))
    t.status='Escalated';t.handling='human';t.assignee='Unassigned';t.escalation_reason=reason;t.summary=summary
    db.add(Escalation(ticket_id=ticket_id,reason=reason,summary=summary));await db.commit();return await ticket_json(db,t)

@router.post('/agent/process-ticket')
@router.post('/agent/chat')
async def process_ticket(data:AgentIn,_=operator,db:AsyncSession=Depends(get_db)):
    t=await db.get(Ticket,data.ticket_id)
    if not t:raise HTTPException(404,'Ticket not found')
    if t.handling=='human':raise HTTPException(409,'A human operator owns this conversation. Resume AI handling first.')
    message=data.message
    if not message:
        last=await db.scalar(select(Message).where(Message.ticket_id==t.id).order_by(Message.id.desc()).limit(1))
        message=last.body if last else ''
    if not message:raise HTTPException(422,'No customer message to process')
    result=await process(db,t,message);await db.commit();return result

@router.get('/customers')
async def customers(_=operator,db:AsyncSession=Depends(get_db)):
    people=(await db.scalars(select(Customer).order_by(Customer.name))).all();out=[]
    for c in people:
        count=await db.scalar(select(func.count()).select_from(Ticket).where(Ticket.customer_id==c.id)) or 0
        orders=(await db.scalars(select(Order).where(Order.customer_id==c.id).order_by(Order.order_date.desc()).limit(2))).all()
        out.append({'id':c.id,'name':c.name,'email':c.email,'company':c.company,'ticket_count':count,'orders':[{'id':o.id,'status':o.status,'total':o.total,'order_date':o.order_date} for o in orders]})
    return out

@router.get('/customers/{customer_id}')
async def customer(customer_id:str,_=operator,db:AsyncSession=Depends(get_db)):
    c=await db.get(Customer,customer_id)
    if not c:raise HTTPException(404,'Customer not found')
    orders=(await db.scalars(select(Order).where(Order.customer_id==c.id).order_by(Order.order_date.desc()))).all();sub=await db.scalar(select(Subscription).where(Subscription.customer_id==c.id))
    return {'id':c.id,'name':c.name,'email':c.email,'company':c.company,'orders':[{'id':o.id,'status':o.status,'total':o.total,'order_date':o.order_date} for o in orders],'subscription':{'plan':sub.plan,'status':sub.status,'renewal_date':sub.renewal_date,'payment_status':sub.payment_status} if sub else None}

@router.get('/customers/{customer_id}/orders')
async def customer_orders(customer_id:str,_=operator,db:AsyncSession=Depends(get_db)):
    if not await db.get(Customer,customer_id):raise HTTPException(404,'Customer not found')
    orders=(await db.scalars(select(Order).where(Order.customer_id==customer_id).order_by(Order.order_date.desc()))).all()
    return [{'id':o.id,'customer_id':o.customer_id,'order_date':o.order_date,'status':o.status,'total':o.total,'payment_status':o.payment_status,'provider':o.provider,'tracking':o.tracking,'eta':o.eta,'items':o.items} for o in orders]

@router.get('/orders/{order_id}')
async def get_order(order_id:str,_=operator,db:AsyncSession=Depends(get_db)):
    o=await db.get(Order,order_id)
    if not o:raise HTTPException(404,'Order not found')
    return {'id':o.id,'customer_id':o.customer_id,'order_date':o.order_date,'status':o.status,'total':o.total,'payment_status':o.payment_status,'provider':o.provider,'tracking':o.tracking,'eta':o.eta,'items':o.items}

@router.get('/knowledge/documents')
async def list_documents(_=operator,db:AsyncSession=Depends(get_db)):
    docs=(await db.scalars(select(KnowledgeDocument).options(selectinload(KnowledgeDocument.chunks)).order_by(KnowledgeDocument.created_at.desc()))).all()
    return [{'id':d.id,'title':d.title,'filename':d.filename,'category':d.category,'status':d.status,'error':d.error,'chunks':len(d.chunks),'created_at':iso(d.created_at)} for d in docs]

@router.post('/knowledge/documents',status_code=201)
async def upload_document(file:UploadFile=File(...),title:str|None=Form(None),category:str=Form('Uploaded'),user:User=admin,db:AsyncSession=Depends(get_db)):
    name=Path(file.filename or '').name
    if Path(name).suffix.lower() not in {'.pdf','.docx','.txt','.md','.markdown'}:raise HTTPException(415,'Supported files are PDF, DOCX, TXT, and Markdown')
    data=await file.read(settings.max_upload_bytes+1)
    if len(data)>settings.max_upload_bytes:raise HTTPException(413,'Document exceeds upload limit')
    try:text=extract_text(name,data)
    except Exception as exc:raise HTTPException(422,str(exc))
    doc=KnowledgeDocument(id=str(uuid.uuid4()),title=(title or Path(name).stem)[:240],filename=name,category=category,status='Processing')
    db.add(doc);await db.flush()
    try:await ingest_document(db,doc,text);await db.commit()
    except Exception as exc:
        logger.exception('knowledge_ingestion_failed document_id=%s failure_type=%s',doc.id,type(exc).__name__)
        await db.rollback();doc=KnowledgeDocument(id=doc.id,title=(title or Path(name).stem)[:240],filename=name,category=category,status='Failed',error=type(exc).__name__);db.add(doc);await db.commit()
        raise HTTPException(503,'Document saved with failed ingestion status. Check OpenAI and Qdrant configuration.')
    chunk_count=await db.scalar(select(func.count()).select_from(KnowledgeChunk).where(KnowledgeChunk.document_id==doc.id)) or 0
    return {'id':doc.id,'title':doc.title,'filename':doc.filename,'category':doc.category,'status':doc.status,'chunks':chunk_count}

@router.get('/knowledge/documents/{document_id}')
async def get_document(document_id:str,_=operator,db:AsyncSession=Depends(get_db)):
    d=await db.scalar(select(KnowledgeDocument).options(selectinload(KnowledgeDocument.chunks)).where(KnowledgeDocument.id==document_id))
    if not d:raise HTTPException(404,'Document not found')
    return {'id':d.id,'title':d.title,'filename':d.filename,'category':d.category,'status':d.status,'error':d.error,'chunks':[{'id':c.id,'section':c.section,'content':c.content,'chunk_index':c.chunk_index} for c in d.chunks]}

@router.delete('/knowledge/documents/{document_id}')
async def delete_document(document_id:str,_=admin,db:AsyncSession=Depends(get_db)):
    d=await db.scalar(select(KnowledgeDocument).options(selectinload(KnowledgeDocument.chunks)).where(KnowledgeDocument.id==document_id))
    if not d:raise HTTPException(404,'Document not found')
    ids=[c.qdrant_point_id for c in d.chunks]
    try:await qdrant_delete(ids)
    except Exception as exc:raise HTTPException(503,'Could not remove document vectors from Qdrant; metadata retained')
    await db.delete(d);await db.commit();return {'ok':True}

@router.post('/knowledge/search')
async def knowledge_search(data:SearchIn,_=operator,db:AsyncSession=Depends(get_db)):
    try:return {'results':await search_knowledge(db,data.query,data.top_k,data.category)}
    except Exception as exc:raise HTTPException(503,'Knowledge search unavailable; check OpenAI and Qdrant')

@router.get('/agent/config')
async def agent_config(_=operator,db:AsyncSession=Depends(get_db)):
    rows=(await db.scalars(select(AgentSetting))).all();values={x.key:x.value for x in rows}
    return {'provider':settings.ai_provider,'model':values.get('model',settings.openai_model),'temperature':float(values.get('temperature','0.2')),'confidence_threshold':float(values.get('confidence_threshold',settings.confidence_threshold)),'top_k':int(values.get('top_k',settings.default_top_k)),'auto_response':values.get('auto_response','true')=='true','enabled_tools':json.loads(values.get('enabled_tools','["get_order_details","get_tracking_status","search_knowledge_base","create_return_request","escalate_to_human"]'))}

@router.patch('/agent/config')
async def patch_agent_config(data:ConfigPatch,_=admin,db:AsyncSession=Depends(get_db)):
    values=data.model_dump(exclude_none=True)
    for k,v in values.items():
        row=await db.get(AgentSetting,k);encoded=json.dumps(v) if isinstance(v,(bool,list)) else str(v)
        if row:row.value=encoded
        else:db.add(AgentSetting(key=k,value=encoded))
    await db.commit();return await agent_config(_=None,db=db)

@router.post('/refunds',status_code=201)
async def create_refund(data:RefundIn,_=operator,db:AsyncSession=Depends(get_db)):
    o=await db.get(Order,data.order_id)
    if not o:raise HTTPException(404,'Order not found')
    if data.amount>o.total:raise HTTPException(422,'Refund cannot exceed order total')
    r=RefundRequest(order_id=o.id,amount=data.amount,reason=data.reason);db.add(r);await db.commit();await db.refresh(r)
    return {'id':r.id,'order_id':r.order_id,'amount':r.amount,'status':r.status,'demo_only':True}

@router.post('/refunds/{refund_id}/approve')
async def approve_refund(refund_id:int,user:User=admin,db:AsyncSession=Depends(get_db)):
    r=await db.get(RefundRequest,refund_id)
    if not r:raise HTTPException(404,'Refund request not found')
    if r.status!='Pending approval':raise HTTPException(409,'Refund request already decided')
    r.status='Approved';r.approved_by=user.email;await db.commit();return {'id':r.id,'order_id':r.order_id,'amount':r.amount,'status':r.status,'approved_by':r.approved_by,'demo_only':True}

@router.post('/refunds/{refund_id}/reject')
async def reject_refund(refund_id:int,user:User=admin,db:AsyncSession=Depends(get_db)):
    r=await db.get(RefundRequest,refund_id)
    if not r:raise HTTPException(404,'Refund request not found')
    if r.status!='Pending approval':raise HTTPException(409,'Refund request already decided')
    r.status='Rejected';r.approved_by=user.email;await db.commit();return {'id':r.id,'status':r.status,'approved_by':r.approved_by,'demo_only':True}

@router.get('/analytics/overview')
@router.get('/analytics/tickets')
@router.get('/analytics/ai-performance')
@router.get('/analytics/tool-usage')
async def analytics(_=operator,db:AsyncSession=Depends(get_db)):
    total=await db.scalar(select(func.count()).select_from(Ticket)) or 0
    resolved=(await db.scalars(select(Ticket).where(Ticket.status.in_(['Resolved','Closed'])))).all()
    durations=[(t.updated_at-t.created_at).total_seconds()/3600 for t in resolved if t.updated_at and t.created_at]
    avg=sum(durations)/len(durations) if durations else None
    cats=(await db.execute(select(Ticket.category,func.count()).group_by(Ticket.category))).all()
    uses=(await db.execute(select(ToolExecution.tool,func.count(),func.sum(case((ToolExecution.status=='failed',1),else_=0))).group_by(ToolExecution.tool))).all()
    resolutions=(await db.execute(select(Ticket.handling,func.count()).where(Ticket.status.in_(['Resolved','Closed'])).group_by(Ticket.handling))).all()
    escalations=await db.scalar(select(func.count()).select_from(Escalation)) or 0
    return {'overview':{'total':total,'avg_resolution_hours':avg},'categories':[{'category':a,'count':b} for a,b in cats],'tool_usage':[{'tool':a,'total':b,'failed':c or 0} for a,b,c in uses],'resolution':[{'handling':a,'total':b} for a,b in resolutions],'escalations':{'total':escalations}}

@router.get('/users')
async def list_users(_=admin,db:AsyncSession=Depends(get_db)):
    users=(await db.scalars(select(User).order_by(User.email))).all();return [UserOut.model_validate(u) for u in users]

@router.post('/users',status_code=201)
async def create_user(data:dict,user:User=admin,db:AsyncSession=Depends(get_db)):
    email=str(data.get('email','')).lower();password=str(data.get('password',''));name=str(data.get('name','')).strip();role=data.get('role','operator')
    if '@' not in email or len(password)<14 or not name or role not in {'admin','operator'}:raise HTTPException(422,'Provide valid email/name, a 14+ character password, and admin/operator role')
    if await db.scalar(select(User).where(User.email==email)):raise HTTPException(409,'Email already registered')
    u=User(id=str(uuid.uuid4()),email=email,name=name,password_hash=hash_password(password),role=role,is_active=True);db.add(u);await db.commit();await db.refresh(u);return UserOut.model_validate(u)

@router.patch('/users/{user_id}')
async def patch_user(user_id:str,data:UserPatch,actor:User=admin,db:AsyncSession=Depends(get_db)):
    target=await db.get(User,user_id)
    if not target:raise HTTPException(404,'User not found')
    patch=data.model_dump(exclude_none=True)
    if target.id==actor.id and patch.get('is_active') is False:raise HTTPException(409,'You cannot deactivate your own account')
    password=patch.pop('password',None)
    for key,value in patch.items():setattr(target,key,value)
    if password:target.password_hash=hash_password(password)
    await db.commit();await db.refresh(target);return UserOut.model_validate(target)
