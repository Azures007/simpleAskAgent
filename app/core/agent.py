# 导入 Python 的类型提示工具，帮助开发者理解函数输入输出的数据类型
from typing import List, Optional, AsyncGenerator, Dict, Any
# 导入我们自定义的数据模型：消息、角色定义、来源文档
from app.models.schemas import Message, MessageRole, SourceDocument
# 导入 RAG 引擎，负责去知识库里找资料
from app.core.rag import rag_engine
# 导入对话管理器，负责记录和读取聊天历史
from app.core.chat_manager import chat_manager
# 导入工具管理器，负责管理和运行外部工具（如计算器）
from app.core.tools import tool_manager
# 导入 LLM 服务，负责把最终指令发给 AI 大脑
from app.services.llm_service import llm_service
import logging
import json

# 创建日志记录器，记录程序运行中的关键信息
logger = logging.getLogger(__name__)

# 定义 Agent 的系统提示词（给 AI 的“身份设定”和“行为准则”）
AGENT_SYSTEM_PROMPT = """你是一个智能AI助手，具备以下能力：
1. 使用知识库检索来回答专业问题
2. 使用工具来完成特定任务
3. 进行自然流畅的对话

可用工具：
{tools}

请根据用户的问题，决定是否需要使用工具。如果需要使用工具，请以JSON格式输出：
{{"tool": "工具名称", "input": "工具输入"}}

如果不需要使用工具，直接回答用户问题即可。
"""


# 定义智能代理引擎类，它是整个对话过程的“指挥官”
class AgentEngine:
    def __init__(self):
        # 绑定对话管理和 RAG 引擎
        self.chat_manager = chat_manager
        self.rag_engine = rag_engine

    # 内部方法：构建可用工具的文字描述，告诉 AI 它有哪些“外挂”可以用
    def _build_tool_description(self) -> str:
        tools = tool_manager.get_all_tools()
        if not tools:
            return "暂无可用工具"
        descriptions = []
        for name, tool in tools.items():
            descriptions.append(f"- {name}: {tool.description}")
        return "\n".join(descriptions)

    # 内部方法：尝试从 AI 的回答中解析出 JSON 格式的工具调用指令
    def _parse_tool_call(self, response: str) -> Optional[Dict[str, Any]]:
        try:
            # 在回答中寻找花括号 {} 包裹的内容
            start = response.find("{")
            end = response.rfind("}") + 1
            if start != -1 and end > start:
                json_str = response[start:end]
                data = json.loads(json_str)
                if "tool" in data:
                    return data
        except json.JSONDecodeError:
            pass
        return None

    # 内部方法：真正去执行工具代码并返回结果
    async def _execute_tool(self, tool_call: Dict[str, Any]) -> str:
        tool_name = tool_call.get("tool")
        tool_input = tool_call.get("input", "")
        # 调用工具管理器运行对应的工具
        return tool_manager.run_tool(tool_name, query=tool_input, expression=tool_input, input=tool_input)

    # 核心方法：普通的非流式对话
    async def chat(
        self,
        session_id: str,
        message: str,
        use_rag: bool = True  # 是否使用 RAG 检索
    ) -> tuple[str, List[SourceDocument]]:
        try:
            # 1. 获取该用户的历史聊天记录
            chat_history = self.chat_manager.get_history(session_id)
            # 2. 将用户刚说的话存入历史
            self.chat_manager.add_message(
                session_id,
                Message(role=MessageRole.USER, content=message)
            )

            # 3. 根据是否启用 RAG 决定处理逻辑
            if use_rag:
                # 使用 RAG 引擎去查资料并获取 AI 回答
                response, sources = await self.rag_engine.query(message, chat_history)
            else:
                # 不查资料，直接让 AI 根据自身知识库回答，同时告诉它有哪些工具可用
                system_prompt = AGENT_SYSTEM_PROMPT.format(
                    tools=self._build_tool_description()
                )
                response = await llm_service.chat(chat_history, system_prompt=system_prompt)
                sources = []

            # 4. 检查 AI 是否发出了“调用工具”的指令
            tool_call = self._parse_tool_call(response)
            if tool_call:
                # 如果要用工具，先执行工具
                tool_result = await self._execute_tool(tool_call)
                # 把工具结果告诉 AI，让它再次生成最终答案
                follow_up = f"工具执行结果：{tool_result}\n\n请基于这个结果回答用户的问题。"
                chat_history.append(Message(role=MessageRole.ASSISTANT, content=response))
                chat_history.append(Message(role=MessageRole.USER, content=follow_up))
                if use_rag:
                    response, sources = await self.rag_engine.query(follow_up, chat_history)
                else:
                    response = await llm_service.chat(chat_history, system_prompt=system_prompt)

            # 5. 将 AI 的最终回答存入历史
            self.chat_manager.add_message(
                session_id,
                Message(role=MessageRole.ASSISTANT, content=response)
            )

            return response, sources
        except Exception as e:
            logger.error(f"Agent 对话出错: {e}")
            raise

    # 核心方法：支持流式输出的对话（文字一个一个蹦出来）
    async def chat_stream(
        self,
        session_id: str,
        message: str,
        use_rag: bool = True
    ) -> AsyncGenerator[tuple[str, List[SourceDocument]], None]:
        try:
            # 1. 获取并保存用户消息
            chat_history = self.chat_manager.get_history(session_id)
            self.chat_manager.add_message(
                session_id,
                Message(role=MessageRole.USER, content=message)
            )

            full_response = ""
            sources = []

            # 2. 调用流式接口
            if use_rag:
                # 通过 RAG 引擎获取流式 Token
                async for token, src in self.rag_engine.query_stream(message, chat_history):
                    full_response += token
                    sources = src
                    yield token, sources
            else:
                # 直接通过 LLM 服务获取流式 Token
                system_prompt = AGENT_SYSTEM_PROMPT.format(
                    tools=self._build_tool_description()
                )
                async for token in llm_service.chat_stream(chat_history, system_prompt=system_prompt):
                    full_response += token
                    yield token, sources

            # 3. 结束后保存完整的 AI 回答
            self.chat_manager.add_message(
                session_id,
                Message(role=MessageRole.ASSISTANT, content=full_response)
            )
        except Exception as e:
            logger.error(f"Agent 流式对话出错: {e}")
            raise

    # 事件流版本：不仅输出正文 token，还输出可公开展示的阶段性思考说明。
    async def chat_stream_events(
        self,
        session_id: str,
        message: str,
        use_rag: bool = True
    ) -> AsyncGenerator[dict, None]:
        try:
            # 1. 获取并保存用户消息
            chat_history = self.chat_manager.get_history(session_id)
            self.chat_manager.add_message(
                session_id,
                Message(role=MessageRole.USER, content=message)
            )

            full_response = ""
            sources = []
            thinking_steps = []

            # 第一个思考事件：告诉前端系统已经开始理解用户问题。
            intro_step = "正在理解你的问题，并结合当前会话上下文判断回答策略..."
            thinking_steps.append(intro_step)
            yield {
                "type": "thinking",
                "message": intro_step
            }

            if use_rag:
                # 通过 RAG 事件流获取检索阶段和正文阶段的所有事件。
                async for event in self.rag_engine.query_stream_events(message, chat_history):
                    if event.get("type") == "thinking":
                        thinking_steps.append(event.get("message", ""))
                    if event.get("type") == "token":
                        full_response += event.get("token", "")
                        sources = event.get("sources", sources)
                    yield event
            else:
                # 非 RAG 模式下也提供基础的思考说明，避免前端等待时完全静止。
                thinking_step = "正在直接生成回答内容..."
                thinking_steps.append(thinking_step)
                yield {
                    "type": "thinking",
                    "message": thinking_step
                }
                system_prompt = AGENT_SYSTEM_PROMPT.format(
                    tools=self._build_tool_description()
                )
                async for token in llm_service.chat_stream(chat_history, system_prompt=system_prompt):
                    full_response += token
                    yield {
                        "type": "token",
                        "token": token,
                        "sources": sources
                    }

            # 3. 保存完整回答，同时把思考摘要写入 metadata，方便后续重新打开会话时折叠展示。
            self.chat_manager.add_message(
                session_id,
                Message(
                    role=MessageRole.ASSISTANT,
                    content=full_response,
                    metadata={
                        "thinking_steps": thinking_steps,
                        "sources": [source.model_dump() for source in sources]
                    }
                )
            )
        except Exception as e:
            logger.error(f"Agent 事件流对话出错: {e}")
            raise


# 创建单例对象，供其他模块直接调用
agent_engine = AgentEngine()
