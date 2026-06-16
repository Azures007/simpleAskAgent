# 导入 FastAPI 核心组件：路由和异常处理
from fastapi import APIRouter, HTTPException
# 导入流式响应，用于实现打字机效果
from fastapi.responses import StreamingResponse
# 导入数据模型：请求格式、响应格式、流式响应格式
from app.models.schemas import ChatRequest, ChatResponse, StreamChatResponse
# 导入 Agent 引擎，它是对话逻辑的核心
from app.core.agent import agent_engine
# 导入会话管理器，负责管理用户的聊天记录
from app.core.chat_manager import chat_manager
# 导入 JSON 处理和日志记录
import json
import logging

# 初始化日志记录器
logger = logging.getLogger(__name__)
# 创建一个名为 /chat 的路由组
router = APIRouter(prefix="/chat", tags=["chat"])


# 定义对话接口：接收用户的提问并返回回答
@router.post("", response_model=ChatResponse)
async def chat(request: ChatRequest):
    try:
        # 1. 如果没有会话 ID，就自动创建一个新会话
        if not request.session_id:
            # create_session 现在返回完整的 SessionInfo 对象，
            # 这里需要取出其中的 session_id，后续接口流程才能继续按字符串 ID 工作。
            new_session = chat_manager.create_session()
            request.session_id = new_session.session_id

        # 2. 如果是新会话（标题还是“新会话”），就根据第一句话自动重命名会话
        session_info = chat_manager.session_info.get(request.session_id)
        if session_info and session_info.name == "新会话":
            # 取前 30 个字作为标题
            name = request.message[:30] + ("..." if len(request.message) > 30 else "")
            chat_manager.rename_session(request.session_id, name)

        # 3. 如果请求开启了流式输出（stream=True）
        if request.stream:
            # 定义一个内部生成器函数，用于不断产生数据片段
            async def generate():
                collected_sources = []
                # 先发送 start 事件，让前端立刻进入“机器人正在思考”状态。
                start_data = StreamChatResponse(
                    type="start",
                    token="",
                    message="开始处理你的问题",
                    session_id=request.session_id,
                    done=False,
                    sources=[]
                )
                yield f"data: {start_data.model_dump_json()}\n\n"

                # 调用 Agent 引擎的事件流方法，逐步发送思考说明和正文 token。
                async for event in agent_engine.chat_stream_events(
                    request.session_id,
                    request.message
                ):
                    event_type = event.get("type", "token")
                    event_sources = event.get("sources", [])
                    if event_sources:
                        collected_sources = event_sources

                    data = StreamChatResponse(
                        type=event_type,
                        token=event.get("token", ""),
                        message=event.get("message", ""),
                        session_id=request.session_id,
                        done=False,
                        sources=[s.model_dump() if hasattr(s, "model_dump") else s for s in event_sources]
                    )
                    yield f"data: {data.model_dump_json()}\n\n"
                
                # 最后发送一个 done 事件，附带最终来源列表。
                done_data = StreamChatResponse(
                    type="done",
                    token="",
                    message="回答完成",
                    session_id=request.session_id,
                    done=True,
                    sources=[s.model_dump() for s in collected_sources]
                )
                yield f"data: {done_data.model_dump_json()}\n\n"

            # 返回流式响应
            return StreamingResponse(
                generate(),
                media_type="text/event-stream"
            )

        # 4. 如果是非流式请求，直接等待 Agent 给出完整回答
        response, sources = await agent_engine.chat(
            request.session_id,
            request.message
        )

        # 返回完整响应结果
        return ChatResponse(
            response=response,
            sources=sources,
            session_id=request.session_id
        )
    except Exception as e:
        # 如果出错，记录日志并抛出 500 服务器错误
        logger.error(f"对话接口出错: {e}")
        raise HTTPException(status_code=500, detail=str(e))
