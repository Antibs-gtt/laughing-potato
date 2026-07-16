"""
SynthWise Backend 入口
FastAPI + uvicorn 启动
"""
import sys
import os
import logging

# 确保项目根目录在 Python 路径中
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.api.routes import router
from app.core.config import settings
from app.core.exceptions import (
    SynthWiseException,
    synthwise_exception_handler,
    validation_exception_handler,
    general_exception_handler,
)
from fastapi.exceptions import RequestValidationError

# ========== 日志配置 ==========
os.makedirs(settings.log_dir, exist_ok=True)
logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format='{"time": "%(asctime)s", "level": "%(levelname)s", "logger": "%(name)s", "message": "%(message)s"}',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(
            os.path.join(settings.log_dir, "synthwise.log"),
            encoding="utf-8",
        ),
    ],
)

logger = logging.getLogger(__name__)

# ========== FastAPI 应用 ==========
app = FastAPI(
    title="SynthWise",
    description="智能体驱动的电子乐器创成式设计助手",
    version="1.0.0",
    docs_url="/docs" if settings.debug else None,
    redoc_url=None,
)

# CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册全局异常处理器
app.add_exception_handler(SynthWiseException, synthwise_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, general_exception_handler)

# 注册路由
app.include_router(router)

# ========== 前端静态文件 ==========
frontend_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "frontend")
frontend_dir = os.path.abspath(frontend_dir)

if os.path.isdir(frontend_dir):
    # 挂载静态资源
    css_dir = os.path.join(frontend_dir, "css")
    js_dir = os.path.join(frontend_dir, "js")
    if os.path.isdir(css_dir):
        app.mount("/css", StaticFiles(directory=css_dir), name="css")
    if os.path.isdir(js_dir):
        app.mount("/js", StaticFiles(directory=js_dir), name="js")

    @app.get("/")
    async def serve_frontend():
        """提供前端页面"""
        index_path = os.path.join(frontend_dir, "index.html")
        if os.path.isfile(index_path):
            return FileResponse(index_path)
        return {"message": "SynthWise API is running. Frontend not found."}
else:
    @app.get("/")
    async def root():
        return {
            "message": "SynthWise API is running",
            "docs": "/docs",
            "version": "1.0.0",
        }


# ========== 启动 ==========
if __name__ == "__main__":
    logger.info(f"Starting SynthWise on {settings.host}:{settings.port}")
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        log_level=settings.log_level.lower(),
    )