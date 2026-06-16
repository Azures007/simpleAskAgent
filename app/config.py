# 导入操作系统相关的模块，用于处理环境变量
import os
# 导入路径处理模块，方便跨平台管理文件夹路径
from pathlib import Path
# 导入可选类型提示，用于标记某些配置可能为空
from typing import Optional
# 导入 Pydantic 的配置基类，它能自动从 .env 文件读取配置
from pydantic_settings import BaseSettings
# 导入缓存装饰器，确保配置只被读取一次，提高效率
from functools import lru_cache


# 定义项目的配置类，集中管理所有的开关和参数
class Settings(BaseSettings):
    # --- 基础应用信息 ---
    APP_NAME: str = "RAG Agent"  # 应用的名称
    APP_VERSION: str = "1.0.0"   # 应用的版本号
    DEBUG: bool = False          # 是否开启调试模式（开发时设为 True）

    # --- 网络连接配置 ---
    API_PREFIX: str = "/api"     # 所有接口的统一前缀
    HOST: str = "0.0.0.0"        # 监听的地址（0.0.0.0 表示允许所有外部访问）
    PORT: int = 8000             # 后端服务运行的端口号

    # --- AI 模型配置 (LLM) ---
    OPENAI_API_KEY: Optional[str] = None   # 访问 AI 大脑的密钥
    OPENAI_BASE_URL: Optional[str] = None  # AI 接口的代理地址
    LLM_MODEL: str = "gpt-3.5-turbo"       # 使用哪个对话模型
    LLM_TEMPERATURE: float = 0.7           # 回答的随机性（0最严谨，1最发散）
    LLM_MAX_TOKENS: int = 2000             # 单次回答的最大长度

    # --- 向量化模型配置 (Embedding) ---
    # 这里单独拆出一套向量化服务配置，便于“聊天模型”和“知识库向量模型”分开接不同厂商。
    # 如果 EMBEDDING_API_KEY / EMBEDDING_BASE_URL 没有填写，就自动回退到 OPENAI_* 配置。
    EMBEDDING_API_KEY: Optional[str] = None         # 向量模型专用密钥，可与聊天模型不同
    EMBEDDING_BASE_URL: Optional[str] = None        # 向量模型专用接口地址，可与聊天模型不同
    EMBEDDING_MODEL: str = "text-embedding-ada-002"  # 负责把文字转成数字指纹的模型
    EMBEDDING_DIMENSION: int = 1536                 # 数字指纹的长度（维度）

    # --- 向量数据库配置 ---
    VECTOR_STORE_TYPE: str = "faiss"                # 使用哪个数据库（默认 FAISS）
    FAISS_PERSIST_DIR: str = "./storage/vectors/faiss"  # FAISS 索引文件的存放位置
    VECTOR_DELETE_ENABLED: bool = True              # 是否在删除文档时同步删除向量

    # --- RAG 检索参数 ---
    CHUNK_SIZE: int = 500         # 每一块文档的大小（字数）
    CHUNK_OVERLAP: int = 50       # 块与块之间的重复字数（防止切断上下文）
    TOP_K_RESULTS: int = 5        # 每次回答问题参考几篇文档

    # --- 存储路径配置 ---
    DOCUMENT_STORAGE_PATH: str = "./storage/documents"  # 上传的原始文件存哪
    SESSION_STORAGE_PATH: str = "./storage/sessions"    # 聊天历史存哪

    # --- 其他设置 ---
    SESSION_TIMEOUT: int = 3600   # 会话超时时间（秒）
    CORS_ORIGINS: list = ["*"]    # 允许哪些网站跨域访问（* 表示全部）

    # 获取项目的根目录路径
    BASE_DIR: Path = Path(__file__).resolve().parent.parent

    # Pydantic 的内部配置类
    class Config:
        env_file = ".env"          # 指定从哪个文件加载环境变量
        env_file_encoding = "utf-8" # 文件编码

    # 辅助方法：获取文档存储的完整路径，并确保文件夹存在
    def get_document_path(self) -> Path:
        path = self.BASE_DIR / self.DOCUMENT_STORAGE_PATH.lstrip("./")
        path.mkdir(parents=True, exist_ok=True)
        return path

    # 辅助方法：获取向量数据库的完整路径，并确保文件夹存在
    def get_vector_store_path(self) -> Path:
        path = self.BASE_DIR / self.FAISS_PERSIST_DIR.lstrip("./")
        path.mkdir(parents=True, exist_ok=True)
        return path

    # 辅助方法：获取会话存储的完整路径，并确保文件夹存在
    def get_session_path(self) -> Path:
        path = self.BASE_DIR / self.SESSION_STORAGE_PATH.lstrip("./")
        path.mkdir(parents=True, exist_ok=True)
        return path

    # 获取向量化服务的 API Key。
    # 优先使用单独配置的 EMBEDDING_API_KEY；如果没填，则回退到聊天共用的 OPENAI_API_KEY。
    def get_embedding_api_key(self) -> Optional[str]:
        return self.EMBEDDING_API_KEY or self.OPENAI_API_KEY

    # 获取向量化服务的 Base URL。
    # 优先使用单独配置的 EMBEDDING_BASE_URL；如果没填，则回退到聊天共用的 OPENAI_BASE_URL。
    def get_embedding_base_url(self) -> Optional[str]:
        return self.EMBEDDING_BASE_URL or self.OPENAI_BASE_URL

    # 判断当前是否启用真正的远程向量嵌入服务。
    # 如果 .env 中把 EMBEDDING_MODEL 设成 disabled / local-keyword-fallback，
    # 就表示当前项目走本地关键词检索兜底，不再请求远程 /embeddings 接口。
    def embedding_enabled(self) -> bool:
        disabled_values = {"", "disabled", "local-keyword-fallback", "none", "false"}
        return (self.EMBEDDING_MODEL or "").strip().lower() not in disabled_values


# 使用缓存确保整个程序只运行一次 Settings 实例，节省资源
@lru_cache()
def get_settings() -> Settings:
    return Settings()


# 创建一个全局可用的配置对象
settings = get_settings()
