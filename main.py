"""
FastAPI 应用主入口
水质监测与预警系统
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from app.routers import analysis_router, diagnosis_router, forecast_router, pages_router
from app.core.models_loader import get_model_loader

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时
    logger.info("=" * 50)
    logger.info("水质监测与预警系统启动中...")
    logger.info("=" * 50)
    
    # 预加载机器学习模型
    logger.info("正在加载机器学习模型...")
    model_loader = get_model_loader()
    
    if model_loader.classification_model:
        logger.info("✅ 分类模型加载成功")
    else:
        logger.warning("⚠️ 分类模型未加载")
    
    if model_loader.regression_model:
        logger.info("✅ 回归模型加载成功")
    else:
        logger.warning("⚠️ 回归模型未加载")
    
    logger.info("=" * 50)
    logger.info("系统启动完成！访问 http://localhost:8000")
    logger.info("=" * 50)
    
    yield
    
    # 关闭时
    logger.info("系统正在关闭...")


# 创建 FastAPI 应用
app = FastAPI(
    title="智慧水质监测与预警系统",
    description="基于机器学习的水质监测、诊断与预警平台",
    version="1.0.0",
    lifespan=lifespan
)

# CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 挂载静态文件
app.mount("/static", StaticFiles(directory="app/static"), name="static")

# 注册路由
app.include_router(pages_router)
app.include_router(analysis_router)
app.include_router(diagnosis_router)
app.include_router(forecast_router)


# 健康检查接口
@app.get("/health")
async def health_check():
    """健康检查"""
    return {
        "status": "healthy",
        "service": "water-quality-monitoring",
        "version": "1.0.0"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
