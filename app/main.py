# 导入时间模块，用于计算程序运行了多久
import time
# 导入日志模块，用于在控制台打印运行状态和错误信息
import logging
# 导入异步上下文管理器，用于管理程序的生命周期（启动和关闭时的操作）
from contextlib import asynccontextmanager
# 从 FastAPI 框架中导入 FastAPI 类，它是整个 Web 应用的核心
from fastapi import FastAPI
# 从 FastAPI 中导入跨域资源共享（CORS）中间件，允许前端网页访问后端接口
from fastapi.middleware.cors import CORSMiddleware
# 导入我们自定义的项目配置
from app.config import settings
# 导入各个功能模块的路由（接口定义）
from app.api import chat, knowledge, session
from app.services.vector_store import vector_store_service
# 导入健康检查的响应格式
from app.models.schemas import HealthResponse

# 配置日志打印的格式和级别（INFO级别表示打印普通运行信息）
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
# 创建一个日志记录器，方便在代码中打印信息
logger = logging.getLogger(__name__)

# 记录程序启动的初始时间
start_time = time.time()


# 定义应用的生命周期管理函数
@asynccontextmanager
async def lifespan(app: FastAPI):
    # 程序启动时执行的操作：打印启动日志
    logger.info(f"正在启动 {settings.APP_NAME} 版本 {settings.APP_VERSION}")
    try:
        ok = await vector_store_service.ensure_healthy()
        if not ok:
            logger.warning("向量库自检失败，已尝试自动重置")
    except Exception as e:
        logger.warning(f"向量库自检出错: {e}")
    yield  # 这里是应用运行的过程
    # 程序关闭时执行的操作：打印关闭日志
    logger.info("正在关闭应用...")


# 创建 FastAPI 应用实例，这是整个后端的“总入口”
app = FastAPI(
    title=settings.APP_NAME,  # 应用名称
    version=settings.APP_VERSION,  # 版本号
    lifespan=lifespan  # 绑定生命周期管理
)

# 给应用添加跨域中间件，这样前端网页（通常在不同端口）才能成功发请求过来
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,  # 允许哪些网站访问（这里配置为 * 表示所有）
    allow_credentials=True,  # 允许携带 Cookie
    allow_methods=["*"],  # 允许所有 HTTP 方法（GET, POST 等）
    allow_headers=["*"],  # 允许所有 HTTP 请求头
)

# 将各个功能模块的接口地址注册到总应用中
# 比如聊天接口就会变成 /api/chat，知识库接口变成 /api/knowledge
app.include_router(chat.router, prefix=settings.API_PREFIX)
app.include_router(knowledge.router, prefix=settings.API_PREFIX)
app.include_router(session.router, prefix=settings.API_PREFIX)


# 定义根路径的 GET 请求，当你访问 http://localhost:8000/ 时会看到这些
@app.get("/")
async def root():
    return {
        "message": f"欢迎使用 {settings.APP_NAME}",
        "version": settings.APP_VERSION,
        "docs": "/docs"  # 提示用户可以去 /docs 查看自动生成的 API 文档
    }


# 定义健康检查接口，用于确认系统是否还在正常工作
@app.get("/health", response_model=HealthResponse)
async def health():
    return HealthResponse(
        status="healthy",  # 状态：健康
        version=settings.APP_VERSION,  # 当前版本
        uptime=time.time() - start_time  # 已运行秒数
    )


# 如果这个文件被直接运行（而不是被其他文件导入）
if __name__ == "__main__":
    import uvicorn
    # 使用 uvicorn 服务器来运行我们的应用
    uvicorn.run(
        "app.main:app",  # 指向我们上面创建的 app 实例
        host=settings.HOST,  # 绑定的 IP 地址
        port=settings.PORT,  # 监听的端口号
        reload=settings.DEBUG  # 是否开启代码热重载（修改代码后自动重启）
    )
