from typing import List, Optional, Dict, Any
import os
import shutil
from datetime import datetime
# 导入 FAISS 向量数据库
from langchain_community.vectorstores import FAISS
# 导入文档对象模型
from langchain_core.documents import Document
# 导入配置
from app.config import settings
# 导入向量化服务
from app.services.embedding_service import embedding_service
import logging

# 日志记录器
logger = logging.getLogger(__name__)


class VectorStoreService:
    def __init__(self):
        self._store: Optional[FAISS] = None

    # 获取数据库文件路径（不含扩展名）
    def _get_store_path(self) -> str:
        return str(settings.get_vector_store_path() / "faiss_index")

    # 获取向量数据库实例
    @property
    def store(self) -> FAISS:
        if self._store is None:
            store_path = self._get_store_path()
            # 兼容两种格式：扁平文件 (faiss_index.faiss) 或目录格式 (faiss_index/index.faiss)
            flat_faiss = store_path + ".faiss"
            flat_pkl = store_path + ".pkl"
            dir_faiss = os.path.join(store_path, "index.faiss")
            dir_pkl = os.path.join(store_path, "index.pkl")
            # 如果已有持久化文件，就加载
            if (os.path.exists(flat_faiss) and os.path.exists(flat_pkl)) or \
               (os.path.exists(dir_faiss) and os.path.exists(dir_pkl)):
                try:
                    self._store = FAISS.load_local(
                        store_path,
                        embedding_service.embeddings,
                        allow_dangerous_deserialization=True
                    )
                    logger.info(f"已从磁盘加载 FAISS 索引，文档数: {self._store.index.ntotal}")
                except Exception as e:
                    logger.error(f"加载 FAISS 索引失败: {e}")
                    self._store = None
        return self._store

    # 持久化保存
    def _save(self):
        if self._store is not None:
            try:
                self._store.save_local(self._get_store_path())
            except Exception as e:
                logger.error(f"保存 FAISS 索引失败: {e}")
        else:
            # _store 为 None 表示所有文档已被删除，清理磁盘上的旧索引文件
            store_path = self._get_store_path()
            for suffix in (".faiss", ".pkl"):
                fpath = store_path + suffix
                if os.path.exists(fpath):
                    try:
                        os.remove(fpath)
                    except Exception as e:
                        logger.error(f"删除索引文件失败 {fpath}: {e}")
            # 同时清理目录格式
            if os.path.isdir(store_path):
                try:
                    shutil.rmtree(store_path)
                except Exception as e:
                    logger.error(f"删除索引目录失败 {store_path}: {e}")

    # 核心方法：将切分后的文档片段存入数据库
    async def add_documents(
        self,
        documents: List[Document],
        ids: Optional[List[str]] = None
    ) -> List[str]:
        try:
            # 通过 self.store 属性触发从磁盘加载已有索引
            if self.store is None:
                # 首次使用，从文档创建新索引
                self._store = FAISS.from_documents(documents, embedding_service.embeddings)
            else:
                # 追加到已有索引
                self._store.add_documents(documents)
            self._save()
            return ids or [str(i) for i in range(len(documents))]
        except Exception as e:
            logger.error(f"存入向量数据库出错: {e}")
            raise

    # 核心方法：相似度搜索（找出最像的片段）
    async def similarity_search(
        self,
        query: str,
        k: int = 5,
        filter: Optional[Dict[str, Any]] = None
    ) -> List[Document]:
        try:
            if self.store is None:
                return []
            results = self._store.similarity_search(query, k=k, filter=filter)
            return results
        except Exception as e:
            logger.error(f"向量搜索出错: {e}")
            raise

    # 核心方法：相似度搜索，并返回相似度分数
    # 注意：FAISS 返回的是 L2 距离（越小越相似），这里转换为相似度分数（越大越相似）
    async def similarity_search_with_score(
        self,
        query: str,
        k: int = 5,
        filter: Optional[Dict[str, Any]] = None
    ) -> List[tuple]:
        try:
            if self.store is None:
                return []
            results = self._store.similarity_search_with_score(query, k=k, filter=filter)
            return results
        except Exception as e:
            logger.error(f"带分数的向量搜索出错: {e}")
            raise

    # 删除指定的文档片段（FAISS 不支持按 ID 删除，需要重建索引）
    async def delete(self, ids: List[str]) -> None:
        try:
            if self.store is not None:
                self._store.delete(ids)
                self._save()
        except Exception as e:
            logger.error(f"删除向量记录出错: {e}")
            raise

    # 根据条件（如文件ID）批量删除记录
    async def delete_by_filter(self, filter: Dict[str, Any]) -> None:
        try:
            if self.store is None:
                return
            # FAISS 原生不支持按 metadata 过滤删除
            # 需要重建索引：保留不符合条件的文档
            docstore = self._store.docstore
            ids_to_keep = []
            ids_to_remove = []
            for doc_id, doc in docstore._dict.items():
                should_remove = False
                for key, value in filter.items():
                    if doc.metadata.get(key) == value:
                        should_remove = True
                        break
                if should_remove:
                    ids_to_remove.append(doc_id)
                else:
                    ids_to_keep.append(doc_id)

            if ids_to_remove:
                # 重建索引
                if ids_to_keep:
                    remaining_docs = [docstore._dict[i] for i in ids_to_keep]
                    self._store = FAISS.from_documents(remaining_docs, embedding_service.embeddings)
                else:
                    self._store = None
                self._save()
                logger.info(f"已删除 {len(ids_to_remove)} 条向量记录")
        except Exception as e:
            logger.error(f"根据条件删除向量出错: {e}")
            raise

    # 安全封装方法（保持与原接口兼容）
    async def safe_add_documents(
        self,
        documents: List[Document],
        ids: Optional[List[str]] = None,
        timeout_seconds: int = 120
    ) -> List[str]:
        return await self.add_documents(documents, ids)

    async def safe_delete_by_filter(self, filter: Dict[str, Any], timeout_seconds: int = 30) -> bool:
        try:
            await self.delete_by_filter(filter)
            return True
        except Exception:
            return False

    async def safe_similarity_search_with_score(
        self,
        query: str,
        k: int = 5,
        filter: Optional[Dict[str, Any]] = None,
        timeout_seconds: int = 60
    ) -> List[tuple]:
        return await self.similarity_search_with_score(query, k, filter)

    def _reset_persist_directory(self) -> None:
        persist_path = settings.get_vector_store_path()
        parent = persist_path.parent
        broken_path = parent / f"{persist_path.name}.broken.{datetime.now().strftime('%Y%m%d%H%M%S')}"
        if persist_path.exists():
            try:
                shutil.move(str(persist_path), str(broken_path))
            except Exception:
                try:
                    shutil.rmtree(persist_path, ignore_errors=True)
                except Exception:
                    pass
        persist_path.mkdir(parents=True, exist_ok=True)
        self._store = None

    async def ensure_healthy(self) -> bool:
        # FAISS 没有复杂的健康检查需求，只要路径存在即可
        try:
            persist_dir = settings.get_vector_store_path()
            if not persist_dir.exists():
                persist_dir.mkdir(parents=True, exist_ok=True)
            return True
        except Exception as e:
            logger.error(f"FAISS 健康检查失败: {e}")
            return False

    # 获取数据库中一共有多少个片段
    async def get_document_count(self) -> int:
        try:
            if self.store is None:
                return 0
            return self._store.index.ntotal
        except Exception as e:
            logger.error(f"获取文档总数出错: {e}")
            return 0


# 创建单例对象
vector_store_service = VectorStoreService()
