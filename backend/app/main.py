import logging
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI,Request
from fastapi.responses import JSONResponse,FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from .config import settings,ROOT
from .db import SessionLocal,engine
from .routers import auth,api
from .routers.auth import bootstrap_admin

logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(name)s %(message)s')
logger=logging.getLogger('supportai')

@asynccontextmanager
async def lifespan(app:FastAPI):
    if settings.admin_email or settings.admin_password:
        async with SessionLocal() as db:await bootstrap_admin(db,settings.admin_email,settings.admin_password)
    yield
    await engine.dispose()

app=FastAPI(title='SupportAI API',version='2.0.0',description='NovaTech Store support operations API',lifespan=lifespan)
app.include_router(auth.router);app.include_router(api.router)

@app.exception_handler(Exception)
async def unexpected_error(request:Request,exc:Exception):
    logger.exception('request_failed method=%s path=%s',request.method,request.url.path)
    return JSONResponse(status_code=500,content={'error':'Internal server error','message':'The request could not be completed.'})

frontend=ROOT/'frontend'
if frontend.exists():
    app.mount('/assets',StaticFiles(directory=frontend),name='assets')
    @app.get('/',include_in_schema=False)
    async def index():return FileResponse(frontend/'index.html')
    @app.get('/{path:path}',include_in_schema=False)
    async def spa(path:str):
        candidate=(frontend/path).resolve()
        if candidate.is_file() and frontend.resolve() in candidate.parents:return FileResponse(candidate)
        return FileResponse(frontend/'index.html')
