"""Copy the original Node/SQLite demo data into the configured PostgreSQL database."""
import argparse,json,sqlite3,uuid
from datetime import datetime
from pathlib import Path
from sqlalchemy import create_engine,select
from sqlalchemy.orm import Session
from app.config import settings
from app.models import Base,Customer,Order,Subscription,Ticket,Message,Escalation,KnowledgeDocument,KnowledgeChunk,ToolExecution,InternalNote,ReturnRequest,RefundRequest,AgentSetting

NAMESPACE=uuid.UUID('74d3a1ad-9b39-4f63-a807-ec65110dc902')
def stable(value):return str(uuid.uuid5(NAMESPACE,str(value)))
def dateval(v):
    if not v:return datetime.utcnow()
    try:
        result=datetime.fromisoformat(v.replace('Z','+00:00'))
        return result if result.tzinfo else result.replace(tzinfo=__import__('datetime').timezone.utc)
    except ValueError:return datetime.utcnow()

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--source',default=str(Path(__file__).resolve().parent/'data'/'supportai.db'));parser.add_argument('--dry-run',action='store_true');args=parser.parse_args()
    src=Path(args.source)
    if not src.exists():raise SystemExit(f'Legacy SQLite file not found: {src}')
    uri=settings.database_url
    if uri.startswith('postgresql://'):uri=uri.replace('postgresql://','postgresql+psycopg://',1)
    if uri.startswith('sqlite+aiosqlite://'):uri=uri.replace('sqlite+aiosqlite://','sqlite://',1)
    engine=create_engine(uri,pool_pre_ping=True)
    with sqlite3.connect(src) as old,Session(engine) as db:
        old.row_factory=sqlite3.Row
        if not old.execute("select name from sqlite_master where type='table' and name='customers'").fetchone():raise SystemExit('SQLite source schema not recognized')
        counts={name:old.execute(f'SELECT COUNT(*) FROM {name}').fetchone()[0] for name in ('customers','tickets','messages','orders','subscriptions','documents','chunks','tool_executions','escalations','notes','returns','refunds')}
        print('Source records:',json.dumps(counts))
        if args.dry_run: return
        Base.metadata.create_all(engine)
        if db.scalar(select(Customer.id).limit(1)):raise SystemExit('Target database already contains customer data; refusing duplicate migration')
        rows=lambda table:old.execute(f'SELECT * FROM {table}').fetchall()
        db.add_all(Customer(id=r['id'],name=r['name'],email=r['email'],company=r['company'],created_at=dateval(r['created_at'])) for r in rows('customers'));db.flush()
        for r in rows('orders'):
            db.add(Order(id=r['id'],customer_id=r['customer_id'],order_date=r['order_date'],status=r['status'],total=r['total'],payment_status=r['payment_status'],provider=r['provider'],tracking=r['tracking'],eta=r['eta'],items=json.loads(r['items'] or '[]')))
        db.add_all(Subscription(**dict(r)) for r in rows('subscriptions'))
        for r in rows('tickets'):
            db.add(Ticket(id=r['id'],customer_id=r['customer_id'],subject=r['subject'],category=r['category'],priority=r['priority'],status=r['status'],assignee=r['assignee'],handling=r['handling'],summary=r['summary'],escalation_reason=r['escalation_reason'],created_at=dateval(r['created_at']),updated_at=dateval(r['updated_at'])))
        db.flush()
        db.add_all(Message(id=r['id'],ticket_id=r['ticket_id'],sender=r['sender'],body=r['body'],created_at=dateval(r['created_at'])) for r in rows('messages'))
        docids={r['id']:stable('doc:'+str(r['id'])) for r in rows('documents')}
        for r in rows('documents'):
            db.add(KnowledgeDocument(id=docids[r['id']],title=r['title'],filename=r['filename'],category=r['category'] or 'Uploaded',status='Pending indexing',created_at=dateval(r['created_at'])))
        for r in rows('chunks'):
            db.add(KnowledgeChunk(id=stable('chunk:'+str(r['id'])),document_id=docids[r['document_id']],section=r['section'],content=r['content'],qdrant_point_id=stable('point:'+str(r['id'])),chunk_index=r['id']))
        db.add_all(ToolExecution(id=r['id'],ticket_id=r['ticket_id'],tool=r['tool'],status=r['status'],result=json.loads(r['result'] or '{}'),created_at=dateval(r['created_at'])) for r in rows('tool_executions'))
        db.add_all(Escalation(id=r['id'],ticket_id=r['ticket_id'],reason=r['reason'],summary=r['summary'],created_at=dateval(r['created_at'])) for r in rows('escalations'))
        db.add_all(InternalNote(id=r['id'],ticket_id=r['ticket_id'],body=r['body'],author=r['author'],created_at=dateval(r['created_at'])) for r in rows('notes'))
        db.add_all(ReturnRequest(id=r['id'],order_id=r['order_id'],reason=r['reason'],status=r['status'],created_at=dateval(r['created_at'])) for r in rows('returns'))
        db.add_all(RefundRequest(id=r['id'],order_id=r['order_id'],amount=r['amount'],reason=r['reason'],status=r['status'],approved_by=r['approved_by'],created_at=dateval(r['created_at'])) for r in rows('refunds'))
        legacy_settings=rows('settings')
        for r in legacy_settings:
            value=r['value']
            if r['key']=='enabled_tools':
                try:
                    enabled=set(json.loads(value or '[]'))
                    enabled.update({'get_customer_orders','get_customer_subscription','create_refund_request'})
                    value=json.dumps(sorted(enabled))
                except (TypeError,ValueError):pass
            db.add(AgentSetting(key=r['key'],value=value))
        db.commit()
        if engine.dialect.name=='postgresql':
            from sqlalchemy import text
            for table in ('messages','tool_executions','escalations','internal_notes','return_requests','refund_requests'):
                db.execute(text(f"SELECT setval(pg_get_serial_sequence('{table}','id'), COALESCE((SELECT MAX(id) FROM {table}),1), (SELECT MAX(id) IS NOT NULL FROM {table}))"))
            db.commit()
        print('Migration completed; documents require vector indexing.')
    engine.dispose()

if __name__=='__main__':main()
