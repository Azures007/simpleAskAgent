# 导入类型提示，用于标记列表、可选值、字典等
from typing import List, Optional, Dict, Any
# 导入日期时间模块，用于记录上传和消息时间
from datetime import datetime
# 导入 Pydantic 的基础模型和字段定义，用于数据校验和格式化
from pydantic import BaseModel, Field
# 导入枚举类，用于定义固定的选项值
from enum import Enum


# 定义对话角色枚举
class MessageRole(str, Enum):
    USER = "user"           # 用户
    ASSISTANT = "assistant" # AI 助手
    SYSTEM = "system"       # 系统指令


# 定义文档处理状态枚举
class DocumentStatus(str, Enum):
    PENDING = "pending"       # 等待中
    PROCESSING = "processing" # 正在处理
    COMPLETED = "completed"   # 处理完成
    FAILED = "failed"         # 处理失败


# 定义文档的详细信息模型（元数据）
class DocumentMetadata(BaseModel):
    document_id: Optional[str] = None                   # 文档唯一 ID，前端删除/定位文档时要用
    filename: str                                     # 文件名
    file_type: str                                    # 文件后缀名
    file_size: int                                    # 文件大小（字节）
    upload_time: datetime = Field(default_factory=datetime.now) # 上传时间，默认当前时间
    page_count: Optional[int] = None                  # 总页数（可选）
    chunk_count: Optional[int] = None                 # 切分后的片段数（可选）
    status: DocumentStatus = DocumentStatus.PENDING    # 当前状态，默认等待中
    error_message: Optional[str] = None               # 出错时的错误信息


# 定义文档片段模型
class DocumentChunk(BaseModel):
    chunk_id: str                   # 片段的唯一 ID
    document_id: str                # 所属文件的 ID
    content: str                    # 片段的具体文字内容
    metadata: Dict[str, Any] = {}   # 其他附加信息（如页码）
    embedding: Optional[List[float]] = None # 该片段对应的数字指纹（向量）


# 定义聊天消息模型
class Message(BaseModel):
    role: MessageRole               # 发言人角色
    content: str                    # 消息内容
    timestamp: datetime = Field(default_factory=datetime.now) # 发言时间
    metadata: Dict[str, Any] = {}   # 附加信息


# 定义对话请求模型（前端发给后端）
class ChatRequest(BaseModel):
    session_id: str                 # 当前会话的 ID
    message: str                    # 用户输入的问题
    stream: bool = False            # 是否需要流式输出（一个字一个字蹦）


# 定义来源文档模型（展示 AI 回答的依据）
class SourceDocument(BaseModel):
    document: str                   # 文件名
    page: Optional[int] = None      # 所在页码
    score: float                    # 匹配程度（分数）
    content: str                    # 引用的具体内容


# 定义对话响应模型（后端给前端的完整回答）
class ChatResponse(BaseModel):
    response: str                   # AI 的回答全文
    sources: List[SourceDocument] = [] # 参考的来源列表
    session_id: str                 # 会话 ID


# 定义流式对话响应模型（后端给前端的事件流片段）
class StreamChatResponse(BaseModel):
    type: str = "token"             # 事件类型：thinking / token / done / error
    token: str = ""                 # 当 type=token 时，这里存放本次产生的字或词
    message: str = ""               # 当 type=thinking 或 error 时，这里存放说明文字
    session_id: str                 # 会话 ID
    done: bool = False              # 是否回答结束
    sources: List[SourceDocument] = [] # 回答结束或检索阶段附带的来源列表


# 定义文档上传响应模型
class DocumentUploadResponse(BaseModel):
    document_id: str                # 生成的文件 ID
    filename: str                   # 文件名
    status: DocumentStatus          # 处理状态
    message: str                    # 提示信息


# 定义文档列表响应模型
class DocumentListResponse(BaseModel):
    documents: List[DocumentMetadata] # 文件列表
    total: int                        # 文件总数


# 定义会话信息模型
class SessionInfo(BaseModel):
    session_id: str                 # 会话 ID (唯一标识符)
    name: str = "新会话"             # 会话标题 (AI会自动根据第一句话重命名)
    created_at: datetime            # 创建时间 (什么时候开始的对话)
    last_active: datetime           # 最后活跃时间 (最后一次发消息的时间)
    message_count: int              # 消息条数 (当前会话一共说了多少句话)


# 定义会话历史记录模型
class SessionHistory(BaseModel):
    session_id: str                 # 会话 ID
    messages: List[Message]         # 历史消息列表


# 定义知识库搜索请求模型
class KnowledgeSearchRequest(BaseModel):
    query: str                      # 搜索关键词
    top_k: int = 5                  # 返回最相关的几个结果


# 定义知识库搜索响应模型
class KnowledgeSearchResponse(BaseModel):
    results: List[SourceDocument]   # 搜索到的片段列表
    query: str                      # 原始搜索词


# 定义健康检查响应模型
class HealthResponse(BaseModel):
    status: str                     # 状态 (正常为 "healthy")
    version: str                    # 系统版本 (当前代码的版本)
    uptime: float                   # 已运行时间 (从启动到现在过了多少秒)
