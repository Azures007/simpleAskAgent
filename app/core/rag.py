# 导入类型提示，用于异步生成器和列表
from typing import List, Optional, AsyncGenerator
# 导入数据模型：消息、角色、来源文档
from app.models.schemas import Message, MessageRole, SourceDocument
# 导入文档服务，负责实际的搜索操作
from app.services.document_service import document_service
# 导入 LLM 服务，负责与 AI 沟通
from app.services.llm_service import llm_service
# 导入项目配置
from app.config import settings
import logging

# 创建日志记录器
logger = logging.getLogger(__name__)

# RAG 专用的系统提示词模板，告诉 AI 如何利用找出来的资料
RAG_SYSTEM_PROMPT = """你是一个专业的AI助手。请基于提供的上下文回答。
规则：
1. 仅使用上下文，不编造。
2. 无相关信息则如实告知。
3. 简洁专业，标注来源。

上下文：
{context}
"""

# 如果没找到任何资料，使用的默认提示词
NO_CONTEXT_PROMPT = """你是一个友好的AI助手。请直接回答用户。"""


# 定义 RAG 引擎类，它是“图书管理员”，负责查书并把重点划给 AI
class RAGEngine:
    def __init__(self):
        # 设置默认每次找多少个相关的片段
        self.top_k = settings.TOP_K_RESULTS

    # 检索方法：根据问题去知识库里找相关的文档片段
    async def retrieve(self, query: str, top_k: Optional[int] = None) -> List[SourceDocument]:
        try:
            # 确定要找几个片段
            k = top_k or self.top_k
            # 调用文档服务进行相似度搜索
            results = await document_service.search_documents(query, top_k=k)
            sources = []
            # 将搜索结果转化成统一的 SourceDocument 格式
            for r in results:
                sources.append(SourceDocument(
                    document=r.get("document", "Unknown"),
                    page=r.get("page"),
                    score=r.get("score", 0.0),
                    content=r.get("content", "")
                ))
            return sources
        except Exception as e:
            logger.error(f"RAG 检索过程出错: {e}")
            return []

    # 辅助方法：把找出来的多个片段拼接成一段文字，方便喂给 AI
    def build_context(self, sources: List[SourceDocument]) -> str:
        if not sources:
            return ""
        context_parts = []
        for i, source in enumerate(sources, 1):
            context_parts.append(
                f"[来源{i}: {source.document}" +
                (f", 第{source.page}页" if source.page else "") +
                f"]\n{source.content}"
            )
        return "\n\n".join(context_parts)

    # 把检索结果整理成一段可公开展示的“思考摘要”。
    # 这里展示的是系统的阶段性处理说明，不是模型内部的隐私推理链。
    def build_retrieval_summary(self, sources: List[SourceDocument]) -> str:
        if not sources:
            return "暂未检索到高相关资料，正在结合通用知识整理回答。"
        # 检索结果本质上是“文档片段”，同一文档可能命中多个片段。
        # 这里做一次文档名去重，避免展示成“找到 5 份资料”，但其实都是同一份文档的不同片段。
        unique_docs = []
        for source in sources:
            if source.document not in unique_docs:
                unique_docs.append(source.document)
        doc_text = "、".join(unique_docs[:3])
        return (
            f"已找到 {len(sources)} 个相关片段，来自 {len(unique_docs)} 份文档，"
            f"优先参考：{doc_text}。正在提炼关键信息。"
        )

    # 核心问答方法：先查资料，再问 AI
    async def query(
        self,
        question: str,
        chat_history: List[Message] = None,
        top_k: Optional[int] = None
    ) -> tuple[str, List[SourceDocument]]:
        try:
            # 1. 第一步：检索。去知识库里找相关的“书”
            sources = await self.retrieve(question, top_k)

            # 2. 第二步：构建 Prompt。如果找到了书，就把内容塞进模板；没找到就用普通模式
            if sources:
                context = self.build_context(sources)
                system_prompt = RAG_SYSTEM_PROMPT.format(context=context)
            else:
                system_prompt = NO_CONTEXT_PROMPT

            # 3. 准备消息列表，包含历史记录和当前问题
            messages = chat_history or []
            messages.append(Message(role=MessageRole.USER, content=question))

            # 4. 第三步：生成。把问题和资料一起发给 AI 大脑
            response = await llm_service.chat(messages, system_prompt=system_prompt)

            return response, sources
        except Exception as e:
            logger.error(f"RAG 查询出错: {e}")
            raise

    # 流式问答方法：和上面一样，但回答是流式吐出的
    async def query_stream(
        self,
        question: str,
        chat_history: List[Message] = None,
        top_k: Optional[int] = None
    ) -> AsyncGenerator[tuple[str, List[SourceDocument]], None]:
        try:
            # 1. 同样先去检索资料
            sources = await self.retrieve(question, top_k)

            # 2. 构建 Prompt
            if sources:
                context = self.build_context(sources)
                system_prompt = RAG_SYSTEM_PROMPT.format(context=context)
            else:
                system_prompt = NO_CONTEXT_PROMPT

            messages = chat_history or []
            messages.append(Message(role=MessageRole.USER, content=question))

            # 3. 调用流式接口，逐个 Token 返回给上层
            async for token in llm_service.chat_stream(messages, system_prompt=system_prompt):
                yield token, sources
        except Exception as e:
            logger.error(f"RAG 流式查询出错: {e}")
            raise

    # 事件流版本：除了正文 token，还会发出“思考中”的阶段事件。
    async def query_stream_events(
        self,
        question: str,
        chat_history: List[Message] = None,
        top_k: Optional[int] = None
    ) -> AsyncGenerator[dict, None]:
        try:
            # 第一阶段：开始检索前，先向前端说明当前在做什么。
            yield {
                "type": "thinking",
                "message": "正在检索知识库中的相关内容..."
            }

            # 第二阶段：执行检索，并立即把检索结果摘要回传给前端。
            sources = await self.retrieve(question, top_k)
            yield {
                "type": "thinking",
                "message": self.build_retrieval_summary(sources),
                "sources": sources
            }

            # 第三阶段：构建 Prompt，准备真正进入回答生成。
            if sources:
                context = self.build_context(sources)
                system_prompt = RAG_SYSTEM_PROMPT.format(context=context)
            else:
                system_prompt = NO_CONTEXT_PROMPT

            messages = chat_history or []
            messages.append(Message(role=MessageRole.USER, content=question))

            yield {
                "type": "thinking",
                "message": "正在组织回答结构，并准备开始输出最终答案..."
            }

            # 第四阶段：开始真正的正文流式输出。
            async for token in llm_service.chat_stream(messages, system_prompt=system_prompt):
                yield {
                    "type": "token",
                    "token": token,
                    "sources": sources
                }
        except Exception as e:
            logger.error(f"RAG 事件流查询出错: {e}")
            raise


# 创建 RAG 引擎单例
rag_engine = RAGEngine()
