# 导入 FastAPI 核心组件
from fastapi import APIRouter, HTTPException
# 导入 Pydantic 用于定义简单的请求模型
from pydantic import BaseModel
# 导入数据模型：会话信息、会话历史
from app.models.schemas import SessionInfo, SessionHistory
# 导入会话管理器，负责具体的会话增删改查
from app.core.chat_manager import chat_manager
# 导入日志记录
import logging

# 初始化日志记录器
logger = logging.getLogger(__name__)
# 创建一个名为 /sessions 的路由组
router = APIRouter(prefix="/sessions", tags=["sessions"])


# 定义创建新会话接口
@router.post("", response_model=SessionInfo)
async def create_session():
    try:
        # 1. 直接调用管理器创建会话并返回完整的对象
        # 这样可以避免后续再通过 list_sessions 查找，效率更高且更稳定
        session = chat_manager.create_session()
        return session
    except Exception as e:
        logger.error(f"创建会话出错: {e}")
        raise HTTPException(status_code=500, detail=f"无法创建会话: {str(e)}")


# 定义获取所有会话列表接口
@router.get("", response_model=list[SessionInfo])
async def list_sessions():
    try:
        # 直接返回管理器中的所有会话信息
        return chat_manager.list_sessions()
    except Exception as e:
        logger.error(f"获取会话列表出错: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# 定义获取单个会话的详细历史记录接口
@router.get("/{session_id}", response_model=SessionHistory)
async def get_session(session_id: str):
    try:
        # 从管理器中读取该会话的所有消息
        messages = chat_manager.get_session(session_id)
        if messages is None:
            raise HTTPException(status_code=404, detail="会话不存在")
        return SessionHistory(
            session_id=session_id,
            messages=messages
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取会话详情出错: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# 定义删除会话接口
@router.delete("/{session_id}")
async def delete_session(session_id: str):
    try:
        # 调用管理器删除该会话的数据文件和内存记录
        success = chat_manager.delete_session(session_id)
        if success:
            return {"message": "会话删除成功"}
        raise HTTPException(status_code=404, detail="会话不存在")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"删除会话出错: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# 定义重命名请求的格式
class RenameRequest(BaseModel):
    name: str # 新的会话标题


# 定义重命名会话接口
@router.put("/{session_id}/rename")
async def rename_session(session_id: str, request: RenameRequest):
    try:
        # 调用管理器更新会话标题
        success = chat_manager.rename_session(session_id, request.name)
        if success:
            return {"message": "重命名成功"}
        raise HTTPException(status_code=404, detail="会话不存在")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"重命名会话出错: {e}")
        raise HTTPException(status_code=500, detail=str(e))