import io,uuid
from typing import Iterable
import httpx
from openai import AsyncOpenAI
from pypdf import PdfReader
from docx import Document as DocxDocument
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from ..config import settings
from ..models import KnowledgeDocument,KnowledgeChunk

def extract_text(filename:str,data:bytes)->str:
    ext=filename.rsplit('.',1)[-1].lower()
    if ext in {'txt','md','markdown'}:
        for encoding in ('utf-8-sig','utf-8','cp1252'):
            try:return data.decode(encoding)
            except UnicodeDecodeError:continue
        raise ValueError('Could not decode text document')
    if ext=='pdf':
        reader=PdfReader(io.BytesIO(data))
        return '\n\n'.join((p.extract_text() or '') for p in reader.pages)
    if ext=='docx':
        doc=DocxDocument(io.BytesIO(data))
        return '\n\n'.join(p.text for p in doc.paragraphs if p.text.strip())
    raise ValueError('Supported file types are PDF, DOCX, TXT, and Markdown')

def chunk_text(text:str,target:int=900,overlap:int=150)->list[tuple[str,str]]:
    paragraphs=[p.strip() for p in text.replace('\r','').split('\n\n') if p.strip()]
    out=[];current='';section='Overview'
    for paragraph in paragraphs:
        if len(paragraph)>target:
            if current:out.append((section,current));current=''
            start=0
            while start<len(paragraph):
                end=min(start+target,len(paragraph));out.append((f'Section {len(out)+1}',paragraph[start:end]))
                if end==len(paragraph):break
                start=max(end-overlap,start+1)
            continue
        if current and len(current)+2+len(paragraph)>target:
            out.append((section,current));section=f'Section {len(out)+1}';current=current[-overlap:]+'\n'+paragraph
        else:current=(current+'\n\n'+paragraph).strip()
    if current:out.append((section,current))
    return out

async def embeddings(texts:list[str])->list[list[float]]:
    if not settings.openai_api_key: raise RuntimeError('OPENAI_API_KEY is required for vector ingestion and search')
    client=AsyncOpenAI(api_key=settings.openai_api_key,timeout=30,max_retries=2)
    vectors=[]
    for start in range(0,len(texts),128):
        result=await client.embeddings.create(model=settings.embedding_model,input=texts[start:start+128])
        vectors.extend(x.embedding for x in sorted(result.data,key=lambda item:item.index))
    return vectors

def qheaders():return {"api-key":settings.qdrant_api_key} if settings.qdrant_api_key else {}

async def ensure_collection(vector_size:int=1536):
    async with httpx.AsyncClient(timeout=10) as client:
        r=await client.get(f'{settings.qdrant_url}/collections/{settings.qdrant_collection}',headers=qheaders())
        if r.status_code==200:return
        if r.status_code!=404:r.raise_for_status()
        r=await client.put(f'{settings.qdrant_url}/collections/{settings.qdrant_collection}',headers=qheaders(),json={"vectors":{"size":vector_size,"distance":"Cosine"}})
        if r.status_code not in (200,201):r.raise_for_status()

async def qdrant_upsert(points:list[dict]):
    if not points:return
    await ensure_collection(len(points[0]['vector']))
    async with httpx.AsyncClient(timeout=25) as client:
        for start in range(0,len(points),128):
            r=await client.put(f'{settings.qdrant_url}/collections/{settings.qdrant_collection}/points?wait=true',headers=qheaders(),json={"points":points[start:start+128]});r.raise_for_status()

async def qdrant_delete(point_ids:list[str]):
    if not point_ids:return
    async with httpx.AsyncClient(timeout=15) as client:
        r=await client.post(f'{settings.qdrant_url}/collections/{settings.qdrant_collection}/points/delete?wait=true',headers=qheaders(),json={"points":point_ids})
        if r.status_code not in (200,404):r.raise_for_status()

async def qdrant_search(vector:list[float],top_k:int,category:str|None=None):
    payload={"query":vector,"limit":top_k,"with_payload":True,"score_threshold":0.18}
    if category:payload['filter']={"must":[{"key":"category","match":{"value":category}}]}
    async with httpx.AsyncClient(timeout=20) as client:
        r=await client.post(f'{settings.qdrant_url}/collections/{settings.qdrant_collection}/points/query',headers=qheaders(),json=payload)
        if r.status_code==404:return []
        r.raise_for_status();data=r.json().get('result',{})
        return data.get('points',data.get('recommendations',[]))

async def ingest_document(db:AsyncSession,doc:KnowledgeDocument,content:str):
    from ..models import now
    doc.status='Processing';doc.error=None;await db.flush()
    parts=chunk_text(content)
    if not parts:raise ValueError('The document contains no extractable text')
    vectors=await embeddings([x[1] for x in parts])
    chunks=[];points=[]
    for i,((section,text),vector) in enumerate(zip(parts,vectors)):
        cid=str(uuid.uuid4());point_id=str(uuid.uuid4())
        chunks.append(KnowledgeChunk(id=cid,document_id=doc.id,section=section,content=text,qdrant_point_id=point_id,chunk_index=i))
        points.append({"id":point_id,"vector":vector,"payload":{"document_id":doc.id,"chunk_id":cid,"title":doc.title,"section":section,"content":text,"filename":doc.filename,"category":doc.category}})
    await qdrant_upsert(points)
    db.add_all(chunks);doc.status='Ready';doc.error=None
    await db.flush()

async def search_knowledge(db:AsyncSession,query:str,top_k:int|None=None,category:str|None=None):
    vector=(await embeddings([query]))[0]
    points=await qdrant_search(vector,top_k or settings.default_top_k,category)
    return [{**p.get('payload',{}),'score':p.get('score',0)} for p in points if p.get('payload')]
