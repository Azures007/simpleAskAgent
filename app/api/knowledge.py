# 导入 FastAPI 核心组件：路由、上传文件处理、异常处理
from fastapi import APIRouter, UploadFile, File, HTTPException
# 导入数据模型：上传响应、列表响应、搜索请求、搜索响应、文档状态
from app.models.schemas import (
    DocumentUploadResponse,
    DocumentListResponse,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
    DocumentStatus
)
# 导入文档服务，负责实际的文件处理和搜索逻辑
from app.services.document_service import document_service
# 导入日志记录
import logging

# 初始化日志记录器
logger = logging.getLogger(__name__)
# 创建一个名为 /knowledge 的路由组
router = APIRouter(prefix="/knowledge", tags=["knowledge"])


# 定义文档上传接口
@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_document(file: UploadFile = File(...)):
    try:
        # 1. 检查文件类型是否支持
        supported_types = [".pdf", ".docx", ".txt", ".csv", ".md"]
        file_ext = "." + file.filename.split(".")[-1].lower()
        if file_ext not in supported_types:
            raise HTTPException(
                status_code=400,
                detail=f"不支持的文件类型: {file_ext}，支持的类型: {supported_types}"
            )

        # 2. 读取文件二进制内容
        content = await file.read()
        # 3. 调用文档服务进行保存、解析和向量化处理
        metadata = await document_service.upload_document(content, file.filename)

        # 返回上传成功的响应
        return DocumentUploadResponse(
            document_id=metadata.document_id or "",
            filename=metadata.filename,
            status=metadata.status,
            message="文档上传成功，正在处理中"
        )
    except HTTPException:
        # 如果是已知的 HTTP 异常，直接抛出
        raise
    except Exception as e:
        # 如果是其他未知错误，记录日志并抛出 500
        logger.error(f"上传文档出错: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# 定义获取文档列表接口
@router.get("/documents", response_model=DocumentListResponse)
async def list_documents():
    try:
        # 调用文档服务获取所有文档的元数据
        documents = await document_service.list_documents()
        return DocumentListResponse(
            documents=documents,
            total=len(documents)
        )
    except Exception as e:
        logger.error(f"获取文档列表出错: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# 定义删除文档接口
@router.delete("/documents/{doc_id}")
async def delete_document(doc_id: str):
    try:
        # 调用文档服务删除指定的文档（包括向量数据库中的记录和磁盘上的文件）
        success = await document_service.delete_document(doc_id)
        if success:
            return {"message": "文档删除成功"}
        raise HTTPException(status_code=404, detail="文档不存在")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"删除文档出错: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# 定义知识库搜索接口（仅搜索，不生成回答）
@router.post("/search", response_model=KnowledgeSearchResponse)
async def search_knowledge(request: KnowledgeSearchRequest):
    try:
        # 调用文档服务在知识库中进行相似度搜索
        results = await document_service.search_documents(
            request.query,
            top_k=request.top_k
        )
        return KnowledgeSearchResponse(
            results=results,
            query=request.query
        )
    except Exception as e:
        logger.error(f"搜索知识库出错: {e}")
        raise HTTPException(status_code=500, detail=str(e))
