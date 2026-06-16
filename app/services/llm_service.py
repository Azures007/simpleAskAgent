# 导入类型提示
from typing import List, Optional, AsyncGenerator
# 导入 LangChain 的 OpenAI 对话模型封装
from langchain_openai import ChatOpenAI
# 导入消息类型：用户消息、AI消息、系统消息
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
# 导入配置和数据模型
from app.config import settings
from app.models.schemas import Message, MessageRole
import logging

# 日志记录器
logger = logging.getLogger(__name__)


# 定义 LLM 服务类，负责与 AI 大脑（如 GPT）进行最终的通信
class LLMService:
    def __init__(self):
        # 内部变量，用于缓存初始化后的模型实例
        self._llm = None
        self._streaming_llm = None

    # 属性方法：获取一个普通的对话模型实例
    @property
    def llm(self) -> ChatOpenAI:
        if self._llm is None:
            # 如果还没初始化，就根据配置创建一个新的模型实例
            self._llm = ChatOpenAI(
                model=settings.LLM_MODEL,  # 使用哪个模型（如 gpt-3.5-turbo）
                temperature=settings.LLM_TEMPERATURE,  # 生成结果的随机程度
                max_tokens=settings.LLM_MAX_TOKENS,  # 最大生成的 Token 数
                openai_api_key=settings.OPENAI_API_KEY,  # 你的 API 密钥
                openai_api_base=settings.OPENAI_BASE_URL,  # API 的地址
                streaming=False  # 设置为非流式（一次性返回结果）
            )
        return self._llm

    # 属性方法：获取一个支持流式输出的对话模型实例
    @property
    def streaming_llm(self) -> ChatOpenAI:
        if self._streaming_llm is None:
            # 同样根据配置创建，但开启流式输出模式
            self._streaming_llm = ChatOpenAI(
                model=settings.LLM_MODEL,
                temperature=settings.LLM_TEMPERATURE,
                max_tokens=settings.LLM_MAX_TOKENS,
                openai_api_key=settings.OPENAI_API_KEY,
                openai_api_base=settings.OPENAI_BASE_URL,
                streaming=True  # 开启流式（Token 一个个返回）
            )
        return self._streaming_llm

    # 内部方法：将我们自定义的消息格式转换成 LangChain 要求的格式
    def _convert_messages(self, messages: List[Message]) -> List:
        converted = []
        for msg in messages:
            if msg.role == MessageRole.USER:
                converted.append(HumanMessage(content=msg.content))
            elif msg.role == MessageRole.ASSISTANT:
                converted.append(AIMessage(content=msg.content))
            elif msg.role == MessageRole.SYSTEM:
                converted.append(SystemMessage(content=msg.content))
        return converted

    # 核心方法：发送消息并获取完整回复（一次性返回）
    async def chat(self, messages: List[Message], system_prompt: Optional[str] = None) -> str:
        try:
            converted_messages = []
            # 如果有系统提示词，先添加进去
            if system_prompt:
                converted_messages.append(SystemMessage(content=system_prompt))
            # 添加对话历史
            converted_messages.extend(self._convert_messages(messages))

            # 异步调用 AI 接口
            response = await self.llm.ainvoke(converted_messages)
            return response.content
        except Exception as e:
            logger.error(f"LLM 对话出错: {e}")
            raise

    # 核心方法：发送消息并获取流式回复（文字一个个蹦出来）
    async def chat_stream(
        self, messages: List[Message], system_prompt: Optional[str] = None
    ) -> AsyncGenerator[str, None]:
        try:
            converted_messages = []
            if system_prompt:
                converted_messages.append(SystemMessage(content=system_prompt))
            converted_messages.extend(self._convert_messages(messages))

            # 异步流式调用 AI 接口
            async for chunk in self.streaming_llm.astream(converted_messages):
                if chunk.content:
                    yield chunk.content  # 产生每一个小的 Token
        except Exception as e:
            logger.error(f"LLM 流式对话出错: {e}")
            raise

    # 辅助方法：简单地根据一个提示词生成内容
    async def generate(self, prompt: str) -> str:
        try:
            messages = [HumanMessage(content=prompt)]
            response = await self.llm.ainvoke(messages)
            return response.content
        except Exception as e:
            logger.error(f"LLM 生成出错: {e}")
            raise


# 创建单例对象，方便在其他地方调用
llm_service = LLMService()