import asyncio
from sqlalchemy import select
from .db import SessionLocal
from .models import KnowledgeDocument,KnowledgeChunk
from .services.rag import embeddings,qdrant_upsert

async def main():
    async with SessionLocal() as db:
        docs=(await db.scalars(select(KnowledgeDocument).order_by(KnowledgeDocument.created_at))).all()
        total=0
        for doc in docs:
            chunks=(await db.scalars(select(KnowledgeChunk).where(KnowledgeChunk.document_id==doc.id).order_by(KnowledgeChunk.chunk_index))).all()
            if not chunks:continue
            try:
                vectors=await embeddings([c.content for c in chunks])
                await qdrant_upsert([{'id':c.qdrant_point_id,'vector':v,'payload':{'document_id':doc.id,'chunk_id':c.id,'title':doc.title,'section':c.section,'content':c.content,'filename':doc.filename,'category':doc.category}} for c,v in zip(chunks,vectors)])
                doc.status='Ready';doc.error=None;total+=len(chunks)
            except Exception as exc:doc.status='Failed';doc.error=type(exc).__name__;print(f'Index failed for {doc.filename}: {type(exc).__name__}')
        await db.commit();print(f'Indexed {total} knowledge chunks across {len(docs)} documents.')
if __name__=='__main__':asyncio.run(main())
