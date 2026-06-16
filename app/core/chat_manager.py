# 导入 uuid 用于生成唯一的会话 ID
import uuid
# 导入 json 用于处理会话的保存和加载
import json
# 导入类型提示
from typing import Dict, List, Optional
# 导入日期时间处理
from datetime import datetime, timedelta
# 导入路径处理
from pathlib import Path
# 导入配置和模型
from app.config import settings
from app.models.schemas import Message, MessageRole, SessionInfo
import logging

# 初始化日志记录器
logger = logging.getLogger(__name__)


# 定义会话管理器类，负责在内存和磁盘上管理聊天记录
class ChatManager:
    def __init__(self):
        # 内存缓存：存放每个会话的消息列表
        self.sessions: Dict[str, List[Message]] = {}
        # 内存缓存：存放每个会话的元数据（标题、时间等）
        self.session_info: Dict[str, SessionInfo] = {}
        # 获取会话文件的存储路径
        self.storage_path = settings.get_session_path()
        # 初始化时从磁盘加载已有的会话
        self._load_sessions()

    # 内部方法：从磁盘加载所有 JSON 格式的会话文件
    def _load_sessions(self):
        try:
            for session_file in self.storage_path.glob("*.json"):
                session_id = session_file.stem # 文件名（不带后缀）作为 ID
                with open(session_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    # 将 JSON 数据转换回 Message 对象列表
                    messages = [Message(**msg) for msg in data.get("messages", [])]
                    self.sessions[session_id] = messages
                    # 恢复会话信息
                    self.session_info[session_id] = SessionInfo(
                        session_id=session_id,
                        name=data.get("name", "新会话"),
                        created_at=datetime.fromisoformat(data.get("created_at", datetime.now().isoformat())),
                        last_active=datetime.fromisoformat(data.get("last_active", datetime.now().isoformat())),
                        message_count=len(messages)
                    )
        except Exception as e:
            logger.error(f"加载会话记录出错: {e}")

    # 内部方法：将单个会话保存到磁盘
    def _save_session(self, session_id: str):
        try:
            session_file = self.storage_path / f"{session_id}.json"
            info = self.session_info.get(session_id)
            # 准备要保存的 JSON 数据
            data = {
                "session_id": session_id,
                "name": info.name if info else "新会话",
                "created_at": info.created_at.isoformat() if info else datetime.now().isoformat(),
                "last_active": info.last_active.isoformat() if info else datetime.now().isoformat(),
                "messages": [msg.model_dump(mode="json") for msg in self.sessions.get(session_id, [])]
            }
            with open(session_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"保存会话记录出错: {e}")

    # 核心方法：创建一个全新的会话
    def create_session(self) -> SessionInfo:
        session_id = str(uuid.uuid4()) # 生成随机 ID
        self.sessions[session_id] = [] # 初始化消息列表
        # 创建会话元数据对象
        info = SessionInfo(
            session_id=session_id,
            name="新会话",
            created_at=datetime.now(),
            last_active=datetime.now(),
            message_count=0
        )
        self.session_info[session_id] = info
        # 立即保存到磁盘
        self._save_session(session_id)
        logger.info(f"会话已创建: {session_id}")
        return info # 返回完整的会话信息对象，而不是只返回 ID

    # 获取某个会话的所有消息
    def get_session(self, session_id: str) -> Optional[List[Message]]:
        return self.sessions.get(session_id)

    # 核心方法：向会话中添加一条新消息
    def add_message(self, session_id: str, message: Message):
        # 如果会话不存在，先创建一个（兜底逻辑）
        if session_id not in self.sessions:
            self.sessions[session_id] = []
            self.session_info[session_id] = SessionInfo(
                session_id=session_id,
                created_at=datetime.now(),
                last_active=datetime.now(),
                message_count=0
            )

        # 添加消息到列表
        self.sessions[session_id].append(message)
        # 更新最后活跃时间和消息总数
        self.session_info[session_id].last_active = datetime.now()
        self.session_info[session_id].message_count = len(self.sessions[session_id])
        # 保存到磁盘
        self._save_session(session_id)

    # 获取最近的历史消息（用于上下文对话）
    def get_history(self, session_id: str, limit: int = 10) -> List[Message]:
        messages = self.sessions.get(session_id, [])
        return messages[-limit:] if limit else messages

    # 核心方法：彻底删除一个会话
    def delete_session(self, session_id: str) -> bool:
        if session_id in self.sessions:
            # 1. 从内存移除消息
            del self.sessions[session_id]
            # 2. 从内存移除元数据
            if session_id in self.session_info:
                del self.session_info[session_id]
            # 3. 从磁盘删除 JSON 文件
            session_file = self.storage_path / f"{session_id}.json"
            if session_file.exists():
                session_file.unlink()
            logger.info(f"会话已删除: {session_id}")
            return True
        return False

    # 重命名会话（通常由 AI 自动重命名或用户手动修改）
    def rename_session(self, session_id: str, name: str) -> bool:
        if session_id in self.session_info:
            self.session_info[session_id].name = name
            self._save_session(session_id)
            return True
        return False

    # 获取所有会话的信息列表，并按时间排序
    def list_sessions(self) -> List[SessionInfo]:
        # 注意：这里不再自动调用 cleanup_empty_sessions，防止刚创建的会话被删掉
        # 尝试根据第一条消息自动给新会话取名
        self._auto_rename_sessions()
        sessions = list(self.session_info.values())
        # 按最后活跃时间倒序排列（最近的在前面）
        sessions.sort(key=lambda s: s.last_active, reverse=True)
        return sessions

    # 清理那些没有消息内容的会话（仅清理超过 5 分钟且为空的会话）
    def cleanup_empty_sessions(self):
        now = datetime.now()
        empty_ids = [
            sid for sid, msgs in self.sessions.items()
            if len(msgs) == 0 and (now - self.session_info[sid].created_at).total_seconds() > 300
        ]
        for sid in empty_ids:
            self.delete_session(sid)

    # 内部辅助：自动根据第一条用户消息的内容给会话起个名字
    def _auto_rename_sessions(self):
        for sid, info in self.session_info.items():
            if info.name == "新会话":
                messages = self.sessions.get(sid, [])
                user_msgs = [m for m in messages if m.role == MessageRole.USER]
                if user_msgs:
                    name = user_msgs[0].content[:30]
                    if len(user_msgs[0].content) > 30:
                        name += "..."
                    info.name = name
                    self._save_session(sid)

    # 定期清理长期不活跃的会话（根据配置的超时时间）
    def cleanup_expired_sessions(self):
        now = datetime.now()
        expired = []
        for session_id, info in self.session_info.items():
            if (now - info.last_active).total_seconds() > settings.SESSION_TIMEOUT:
                expired.append(session_id)
        for session_id in expired:
            self.delete_session(session_id)
        if expired:
            logger.info(f"清理了 {len(expired)} 个过期的会话")


# 创建单例对象，全局通用
chat_manager = ChatManager()