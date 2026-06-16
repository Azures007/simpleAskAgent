from typing import List, Optional
# 导入 LangChain 的 Embeddings 基类，便于自定义一个兼容更多服务商的向量客户端
from langchain_core.embeddings import Embeddings
# 导入配置
from app.config import settings
import logging
import requests
import httpx

# 日志记录器
logger = logging.getLogger(__name__)


# 自定义一个“OpenAI 兼容 embeddings 客户端”。
# 这样可以直接用最基础的 /embeddings 请求格式，兼容 DashScope 等部分
# 与 OpenAI SDK 存在细微差异的服务商。
class CompatibleEmbeddings(Embeddings):
    def __init__(self, model: str, api_key: Optional[str], base_url: Optional[str]):
        self.model = model
        self.api_key = api_key
        self.base_url = (base_url or "").rstrip("/")

    # 统一构造请求头
    def _headers(self) -> dict:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    # 统一解析 embedding 响应
    def _parse_embeddings(self, data: dict) -> List[List[float]]:
        items = data.get("data", [])
        embeddings = [item.get("embedding", []) for item in items]
        if not embeddings:
            raise ValueError(f"向量接口未返回 embedding 数据: {data}")
        return embeddings

    # 同步：批量向量化文档
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        response = requests.post(
            f"{self.base_url}/embeddings",
            headers=self._headers(),
            json={"model": self.model, "input": texts},
            timeout=120,
        )
        response.raise_for_status()
        return self._parse_embeddings(response.json())

    # 同步：向量化单条查询
    def embed_query(self, text: str) -> List[float]:
        return self.embed_documents([text])[0]

    # 异步：批量向量化文档
    async def aembed_documents(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{self.base_url}/embeddings",
                headers=self._headers(),
                json={"model": self.model, "input": texts},
            )
            response.raise_for_status()
            return self._parse_embeddings(response.json())

    # 异步：向量化单条查询
    async def aembed_query(self, text: str) -> List[float]:
        embeddings = await self.aembed_documents([text])
        return embeddings[0]


# 定义向量化服务类，负责把文字变成 AI 能理解的一串数字（向量）
class EmbeddingService:
    def __init__(self):
        # 缓存模型实例
        self._embeddings = None
        # 缓存搜索词的向量，避免重复请求 AI 接口
        self._query_cache = {}

    # 获取向量化模型实例
    @property
    def embeddings(self) -> Embeddings:
        if self._embeddings is None:
            # 这里单独读取向量化服务配置。
            # 这样可以让聊天继续走 MiMo，而知识库向量化走另一个支持 /embeddings 的服务。
            self._embeddings = CompatibleEmbeddings(
                model=settings.EMBEDDING_MODEL,
                api_key=settings.get_embedding_api_key(),
                base_url=settings.get_embedding_base_url()
            )
        return self._embeddings

    # 核心方法：把一大段文字（文档）切片后，批量转成向量
    async def embed_documents(self, texts: List[str]) -> List[List[float]]:
        try:
            return await self.embeddings.aembed_documents(texts)
        except Exception as e:
            logger.error(f"批量向量化文档出错: {e}")
            raise

    # 核心方法：把用户的问题转成向量
    async def embed_query(self, text: str) -> List[float]:
        # 1. 先检查缓存里有没有，如果有就直接拿出来用（提速！）
        if text in self._query_cache:
            return self._query_cache[text]
            
        try:
            # 2. 如果缓存没有，就调用 AI 接口计算向量
            embedding = await self.embeddings.aembed_query(text)
            # 3. 把结果存入缓存
            self._query_cache[text] = embedding
            # 4. 限制缓存大小，防止内存占用过多（超过1000个就删掉最旧的一个）
            if len(self._query_cache) > 1000:
                self._query_cache.pop(next(iter(self._query_cache)))
            return embedding
        except Exception as e:
            logger.error(f"向量化查询词出错: {e}")
            raise


# 创建单例对象
embedding_service = EmbeddingService()
