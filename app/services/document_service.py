# 导入系统模块
import os
import uuid
from typing import List, Optional, Dict, Any
from pathlib import Path
from datetime import datetime
# 导入文本分块器，负责把长文章切成小片段
from langchain_text_splitters import RecursiveCharacterTextSplitter
# 导入 LangChain 的文档对象
from langchain_core.documents import Document
# 导入各种格式文件的读取器（PDF, Word, TXT, CSV）
from langchain_community.document_loaders import (
    PyPDFLoader,
    Docx2txtLoader,
    TextLoader,
    CSVLoader
)
# 导入配置、模型和向量存储服务
from app.config import settings
from app.models.schemas import DocumentMetadata, DocumentStatus, DocumentChunk
from app.services.vector_store import vector_store_service
import logging
import json

# 日志记录器
logger = logging.getLogger(__name__)


# 定义文档服务类，负责处理文件的上传、解析、切分和搜索
class DocumentService:
    def __init__(self):
        # 设置文件存放的文件夹路径
        self.storage_path = settings.get_document_path()
        # 元数据文件（metadata.json）的路径，记录了哪些文件被上传了
        self.metadata_file = self.storage_path / "metadata.json"
        # 切块缓存文件：即使向量接口暂时不可用，也能用本地关键词检索兜底。
        self.chunks_file = self.storage_path / "chunks.json"
        # 内存中的元数据缓存
        self._metadata_cache: Dict[str, DocumentMetadata] = {}
        # 内存中的文档切块缓存，供本地兜底检索使用
        self._chunk_cache: Dict[str, List[Dict[str, Any]]] = {}
        # 初始化时加载已有的元数据
        self._load_metadata()
        self._load_chunks()

    # 内部方法：从硬盘加载已上传文件的信息
    def _load_metadata(self):
        if self.metadata_file.exists():
            try:
                with open(self.metadata_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    for doc_id, meta in data.items():
                        self._metadata_cache[doc_id] = DocumentMetadata(**meta)
            except Exception as e:
                logger.error(f"加载元数据出错: {e}")

    # 内部方法：将当前所有文件的信息保存到硬盘
    def _save_metadata(self):
        try:
            data = {}
            for doc_id, meta in self._metadata_cache.items():
                data[doc_id] = meta.model_dump(mode="json")
            with open(self.metadata_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"保存元数据出错: {e}")

    # 内部方法：加载本地切块缓存
    def _load_chunks(self):
        if self.chunks_file.exists():
            try:
                with open(self.chunks_file, "r", encoding="utf-8") as f:
                    self._chunk_cache = json.load(f)
            except Exception as e:
                logger.error(f"加载切块缓存出错: {e}")
                self._chunk_cache = {}

    # 内部方法：保存本地切块缓存
    def _save_chunks(self):
        try:
            with open(self.chunks_file, "w", encoding="utf-8") as f:
                json.dump(self._chunk_cache, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"保存切块缓存出错: {e}")

    # 内部方法：根据文件后缀名，选择对应的读取器
    def _get_loader(self, file_path: str, file_type: str):
        # Markdown 文件本质上就是纯文本。
        # 这里直接按 UTF-8 文本读取，避免依赖额外的 markdown / unstructured 解析模块，
        # 这样上传 .md 文档时更稳定，也足够满足知识库检索场景。
        loaders = {
            ".pdf": lambda p: PyPDFLoader(p),
            ".docx": lambda p: Docx2txtLoader(p),
            ".txt": lambda p: TextLoader(p, encoding="utf-8"),
            ".csv": lambda p: CSVLoader(p, encoding="utf-8"),
            ".md": lambda p: TextLoader(p, encoding="utf-8")
        }
        loader_func = loaders.get(file_type)
        if loader_func:
            return loader_func(file_path)
        raise ValueError(f"不支持的文件类型: {file_type}")

    # 内部方法：把读取到的长文档切成一个个小片段（Chunk）
    def _split_documents(self, documents: List[Document], doc_id: str) -> List[Document]:
        # 创建分块器：设置每个块的大小和重叠度（为了保持上下文连贯）
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP,
            length_function=len,
            # 优先在段落、句子或标点处切分，避免切断单词
            separators=["\n\n", "\n", "。", "！", "？", ".", "!", "?", " ", ""]
        )
        chunks = text_splitter.split_documents(documents)
        # 为每个小片段添加元数据（属于哪个文件、第几个片段等）
        for i, chunk in enumerate(chunks):
            chunk.metadata.update({
                "document_id": doc_id,
                "chunk_index": i,
                "source": chunk.metadata.get("source", ""),
                "page": chunk.metadata.get("page", 0)
            })
        return chunks

    # 把切块结果落到本地缓存里，供后续关键词兜底检索使用。
    def _cache_chunks(self, doc_id: str, chunks: List[Document]):
        self._chunk_cache[doc_id] = [
            {
                "content": chunk.page_content,
                "page": chunk.metadata.get("page", 0),
                "chunk_index": chunk.metadata.get("chunk_index", 0),
                "source": chunk.metadata.get("source", "")
            }
            for chunk in chunks
        ]
        self._save_chunks()

    # 判断当前是否启用了远程向量嵌入。
    def _embedding_enabled(self) -> bool:
        return settings.embedding_enabled()

    # 当向量检索不可用时，退化为本地关键词检索，至少保证知识库可以工作。
    def _fallback_search_documents(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        normalized_query = "".join(ch for ch in query.lower() if ch.isalnum() or "\u4e00" <= ch <= "\u9fff")
        if not normalized_query:
            return []

        # 通过 2~3 字的中文/文本片段重叠，粗略衡量问题和文档切块的相关性。
        query_terms = {normalized_query}
        for n in (2, 3):
            for i in range(len(normalized_query) - n + 1):
                query_terms.add(normalized_query[i:i + n])

        scored_results = []
        for doc_id, chunks in self._chunk_cache.items():
            metadata = self._metadata_cache.get(doc_id)
            for chunk in chunks:
                content = chunk.get("content", "")
                normalized_content = "".join(
                    ch for ch in content.lower() if ch.isalnum() or "\u4e00" <= ch <= "\u9fff"
                )
                if not normalized_content:
                    continue

                matched_terms = [term for term in query_terms if term and term in normalized_content]
                if not matched_terms:
                    continue

                # 命中的不同关键词越多，得分越高；分数压到 0~1 之间，便于前端直接展示。
                score = min(0.99, len(set(matched_terms)) / max(len(query_terms), 1) * 3)
                scored_results.append({
                    "document": metadata.filename if metadata else "未知文档",
                    "document_id": doc_id,
                    "page": chunk.get("page", 0),
                    "score": float(score),
                    "content": content
                })

        scored_results.sort(key=lambda item: item["score"], reverse=True)
        return scored_results[:top_k]

    # 核心方法：上传并处理文档
    async def upload_document(self, file_content: bytes, filename: str) -> DocumentMetadata:
        # 生成一个唯一的 ID 标识这个文件
        doc_id = str(uuid.uuid4())
        file_ext = Path(filename).suffix.lower()
        file_path = self.storage_path / f"{doc_id}{file_ext}"

        try:
            # 1. 把文件保存到硬盘
            with open(file_path, "wb") as f:
                f.write(file_content)

            # 2. 创建并记录文件的基本信息（状态设为“处理中”）
            metadata = DocumentMetadata(
                filename=filename,
                file_type=file_ext,
                file_size=len(file_content),
                upload_time=datetime.now(),
                status=DocumentStatus.PROCESSING
            )
            self._metadata_cache[doc_id] = metadata
            self._save_metadata()

            # 3. 解析文件内容
            loader = self._get_loader(str(file_path), file_ext)
            documents = loader.load()
            metadata.page_count = len(documents)

            # 4. 把长文档切成小片段
            chunks = self._split_documents(documents, doc_id)
            metadata.chunk_count = len(chunks)
            # 先把切块缓存到本地；即使后面的向量服务暂时不可用，也还能退化成关键词检索。
            self._cache_chunks(doc_id, chunks)

            # 5. 把这些小片段存入向量数据库，方便以后检索
            if self._embedding_enabled():
                try:
                    await vector_store_service.safe_add_documents(chunks)
                    metadata.error_message = None
                except Exception as vector_error:
                    logger.warning(f"向量入库失败，将使用本地关键词检索兜底: {vector_error}")
                    metadata.error_message = f"向量入库失败，已自动切换为本地关键词检索: {vector_error}"
            else:
                metadata.error_message = "当前已关闭远程向量嵌入，使用本地关键词检索模式。"

            # 6. 更新状态为“完成”
            metadata.status = DocumentStatus.COMPLETED
            self._metadata_cache[doc_id] = metadata
            self._save_metadata()

            logger.info(f"文档 {filename} 处理成功")
            return metadata.model_copy(update={"document_id": doc_id})

        except Exception as e:
            logger.error(f"处理文档出错: {e}")
            # 如果失败了，更新状态为“失败”并记录错误原因
            if doc_id in self._metadata_cache:
                self._metadata_cache[doc_id].status = DocumentStatus.FAILED
                self._metadata_cache[doc_id].error_message = str(e)
                self._save_metadata()
            raise

    # 核心方法：删除文档
    async def delete_document(self, doc_id: str) -> bool:
        try:
            if doc_id not in self._metadata_cache:
                return False

            # 1. 从向量数据库中删除相关记录
            if self._embedding_enabled() and settings.VECTOR_DELETE_ENABLED:
                deleted = await vector_store_service.safe_delete_by_filter({"document_id": doc_id})
                if not deleted:
                    raise RuntimeError("同步删除向量失败")

            # 2. 从硬盘上删除原始文件
            for file in self.storage_path.glob(f"{doc_id}.*"):
                file.unlink()

            # 3. 从本地切块缓存中移除
            self._chunk_cache.pop(doc_id, None)
            self._save_chunks()

            # 4. 从元数据列表中移除
            del self._metadata_cache[doc_id]
            self._save_metadata()

            logger.info(f"文档 {doc_id} 删除成功")
            return True

        except Exception as e:
            logger.error(f"删除文档出错: {e}")
            raise

    # 获取所有已上传文档的列表
    async def list_documents(self) -> List[DocumentMetadata]:
        documents = []
        for doc_id, metadata in self._metadata_cache.items():
            # 返回列表时把 document_id 一并带上，方便前端进行删除等精确操作。
            documents.append(
                metadata.model_copy(update={"document_id": doc_id})
            )
        return documents

    # 获取单个文档的详细信息
    async def get_document(self, doc_id: str) -> Optional[DocumentMetadata]:
        return self._metadata_cache.get(doc_id)

    # 核心方法：在所有文档中搜索与问题相关的内容
    async def search_documents(
        self,
        query: str,
        top_k: int = 5
    ) -> List[Dict[str, Any]]:
        if not self._embedding_enabled():
            return self._fallback_search_documents(query, top_k)

        try:
            # 调用向量存储服务进行相似度搜索
            results = await vector_store_service.safe_similarity_search_with_score(
                query,
                k=top_k
            )
            search_results = []
            # 整理搜索结果，使其更易读
            for doc, score in results:
                doc_id = doc.metadata.get("document_id", "")
                metadata = self._metadata_cache.get(doc_id)
                search_results.append({
                    "document": metadata.filename if metadata else "未知文档",
                    "document_id": doc_id,
                    "page": doc.metadata.get("page", 0),
                    # FAISS 返回 L2 距离（越小越相似），转换为 0~1 的相似度分数
                    "score": float(1.0 / (1.0 + score)),
                    "content": doc.page_content
                })
            # 如果向量检索没有拿到结果，也尝试走一次本地兜底检索。
            if not search_results:
                return self._fallback_search_documents(query, top_k)
            return search_results

        except Exception as e:
            logger.warning(f"向量搜索失败，改用本地关键词检索: {e}")
            return self._fallback_search_documents(query, top_k)


# 创建单例对象
document_service = DocumentService()
