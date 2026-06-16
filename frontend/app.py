# 导入 Streamlit，用于构建网页界面
import streamlit as st
# 导入 requests，用于发送普通的同步网络请求
import requests
# 导入 json，用于处理数据格式
import json
import html
# 导入 httpx，用于发送异步网络请求（提速的关键）
import httpx
# 导入 asyncio，用于管理异步任务
import asyncio
# 导入时间模块
import time

# 定义后端 API 的基础地址
API_BASE_URL = "http://127.0.0.1:8000/api"

# 网页的基础配置（标题、图标、布局等）
st.set_page_config(
    page_title="RAG 智能助手",
    page_icon="🍉",
    layout="wide",  # 宽屏模式
    initial_sidebar_state="expanded"  # 默认展开侧边栏
)

#🧠

# 使用 Markdown 和 HTML 注入自定义 CSS 样式，模仿 Gemini 极简风格
st.markdown("""
<style>
    /* 1. 全局样式：Gemini 纯净浅色风格 */
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap');
    
    .stApp {
        background-color: #ffffff !important;
        color: #1f1f1f !important;
        font-family: 'Inter', sans-serif;
    }

    /* 2. 隐藏默认装饰 */
    div[data-testid="stDecoration"], footer {visibility: hidden;}
    header[data-testid="stHeader"] {
        background-color: rgba(255, 255, 255, 0.8) !important;
        backdrop-filter: blur(10px);
    }
    
    /* 3. 侧边栏样式：Gemini 导航栏风格 */
    section[data-testid="stSidebar"] {
        background-color: #f8fafd !important; /* Gemini 侧边栏浅蓝色调 */
        border-right: none !important;
        width: 300px !important;
    }
    /* 把侧边栏内容整体上提，尽量贴近顶部 */
    section[data-testid="stSidebar"] div[data-testid="stSidebarContent"] {
        padding-top: 0 !important;
    }
    section[data-testid="stSidebar"] .block-container {
        padding-top: 0 !important;
    }
    /* 让顶部标题行贴近顶部，但给真实折叠按钮预留空间，避免和右上角按钮重叠 */
    .sidebar-topbar {
        display: flex;
        align-items: center;
        position: relative;
        top: -70px;
        width: calc(100% - 46px); /* 右侧预留给真实折叠按钮 */
        margin-bottom: -46px; /* 回收上移产生的空白 */
        padding: 0 0 0 2px;
    }
    .sidebar-topbar-title {
        font-size: 20px;
        font-weight: 500;
        color: #1f1f1f;
    }
    .sidebar-topbar-menu {
        margin-left: auto;
        cursor: pointer;
        color: #444746;
    }
    /* 知识库管理：做成更完整的卡片式上传区域 */
    div[data-testid="stSidebar"] [data-testid="stExpander"] {
        border: 1px solid #d8dee8 !important;
        border-radius: 16px !important;
        background: #fbfcfe !important;
        overflow: hidden !important;
    }
    div[data-testid="stSidebar"] [data-testid="stExpander"] details summary {
        padding: 10px 14px !important;
        background: #f7f9fc !important;
    }
    div[data-testid="stSidebar"] [data-testid="stExpanderDetails"] {
        padding: 14px !important;
        background: #ffffff !important;
    }
    div[data-testid="stSidebar"] [data-testid="stFileUploader"] {
        border: 1px dashed #cfd8e6 !important;
        border-radius: 18px !important;
        background: linear-gradient(180deg, #fbfdff 0%, #f6f9fd 100%) !important;
        padding: 14px !important;
    }
    div[data-testid="stSidebar"] [data-testid="stFileUploader"] section {
        border: none !important;
        background: transparent !important;
    }
    div[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] {
        border: none !important;
        background: transparent !important;
        padding: 0 !important;
    }
    div[data-testid="stSidebar"] [data-testid="stFileUploaderDropzoneInstructions"] div {
        color: #6b7280 !important;
        font-size: 12px !important;
    }
    div[data-testid="stSidebar"] [data-testid="stFileUploader"] button {
        background: #eef3fd !important;
        color: #284b8f !important;
        border: 1px solid #dbe6fb !important;
        border-radius: 14px !important;
        font-weight: 500 !important;
        padding: 8px 14px !important;
    }
    .kb-upload-hint {
        margin: 0 0 12px 0;
        font-size: 12px;
        line-height: 1.5;
        color: #6b7280;
    }
    .kb-doc-list {
        margin-top: 12px;
        padding-top: 10px;
        border-top: 1px solid #eef2f7;
    }
    .kb-doc-item {
        padding: 6px 10px;
        margin-bottom: 6px;
        border-radius: 12px;
        background: #f8fafc;
        font-size: 12px;
        color: #445066;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }
    .kb-doc-caption {
        font-size: 11px;
        color: #6b7280;
        margin-top: 2px;
    }
    
    /* 侧边栏按钮基础样式 */
    .stButton button {
        background-color: transparent !important;
        color: #444746 !important;
        border: none !important;
        border-radius: 20px !important; /* 胶囊形状 */
        padding: 8px 16px !important;
        text-align: left !important;
        font-size: 14px !important;
        transition: background-color 0.2s;
    }
    .stButton button:hover {
        background-color: #e1e3e1 !important;
    }
    
    /* 新建对话按钮突出显示 */
    div[data-testid="stSidebar"] .stButton:nth-of-type(1) button {
        background-color: #f0f4f9 !important;
        color: #041e49 !important;
        font-weight: 500 !important;
        margin-bottom: 20px !important;
    }

    /* 历史会话列表：胶囊高亮 */
    .active-session button {
        background-color: #d3e3fd !important; /* 激活态浅蓝色 */
        color: #041e49 !important;
        font-weight: 500 !important;
    }

    /* 4. 聊天消息：用户右侧气泡，助手左侧回答 */
    div[data-testid="stChatMessage"] {
        background-color: transparent !important;
        padding: 0.75rem 0 !important;
        margin-bottom: 0.35rem !important;
    }
    div[data-testid="stChatMessageContent"] {
        max-width: 100% !important;
    }
    /* 用户消息整行靠右，并显示浅蓝色气泡 */
    div[data-testid="stChatMessageUser"] {
        flex-direction: row-reverse !important;
    }
    div[data-testid="stChatMessageUser"] [data-testid="stChatMessageContent"] {
        margin-left: auto !important;
        max-width: min(78%, 760px) !important;
        background-color: #eef3fd !important;
        color: #1f1f1f !important;
        border-radius: 18px !important;
        padding: 0.85rem 1rem !important;
        border: 1px solid #e1e9f7 !important;
    }
    /* 助手消息保持左侧普通回答风格 */
    div[data-testid="stChatMessageAssistant"] [data-testid="stChatMessageContent"] {
        margin-right: auto !important;
        max-width: min(86%, 860px) !important;
        background-color: transparent !important;
        color: #1f1f1f !important;
        padding: 0.2rem 0.35rem !important;
    }
    /* 统一头像尺寸与观感 */
    div[data-testid="stChatMessageAvatar"] {
        width: 34px !important;
        height: 34px !important;
        min-width: 34px !important;
        min-height: 34px !important;
        border-radius: 999px !important;
        overflow: hidden !important;
    }
    div[data-testid="stChatMessageAvatar"] img {
        width: 100% !important;
        height: 100% !important;
        object-fit: cover !important;
    }

    /* 5. 输入框：单层药丸样式，避免出现双层边框/双层容器 */
    div[data-testid="stChatInput"] {
        position: static !important;
        width: min(800px, 70vw) !important;
        margin: 24px auto 20px auto !important;
        transform: none !important;
        left: auto !important;
        bottom: auto !important;
        background-color: transparent !important;
        z-index: auto !important;
    }
    div[data-testid="stChatInput"] > div {
        max-width: 100% !important;
        background: transparent !important;
        border: none !important;
        box-shadow: none !important;
    }
    div[data-testid="stChatInput"] > div > div {
        background: #f0f4f9 !important;
        border: 1px solid #e5e7eb !important;
        border-radius: 28px !important;
        box-shadow: 0 2px 8px rgba(0,0,0,0.05) !important;
    }
    div[data-testid="stChatInput"] textarea {
        background-color: #f0f4f9 !important;
        border: none !important;
        border-radius: 28px !important;
        padding: 14px 18px !important;
        box-shadow: none !important;
        color: #1f1f1f !important;
    }
    div[data-testid="stChatInput"] button {
        background: transparent !important;
        border: none !important;
        box-shadow: none !important;
    }
    /* 隐藏输入框多余装饰 */
    div[data-testid="stChatInput"] [data-testid="stChatInputInstructions"] {
        display: none !important;
    }

    /* 6. 参考来源卡片 */
    .source-card {
        background-color: #f8fafd;
        border-radius: 12px;
        padding: 12px;
        margin-top: 8px;
        font-size: 13px;
        color: #444746;
        border: 1px solid #eef2f6;
    }
    /* 思考面板：在机器人正式回答前，先把阶段性处理过程流式展示出来。 */
    .thinking-panel {
        margin: 6px 0 12px 0;
        border: 1px solid #e8edf5;
        border-radius: 14px;
        background: linear-gradient(180deg, #fafcff 0%, #f6f9fd 100%);
        overflow: hidden;
    }
    .thinking-panel summary {
        list-style: none;
        cursor: pointer;
        padding: 10px 14px;
        font-size: 13px;
        font-weight: 600;
        color: #445066;
    }
    .thinking-panel summary::-webkit-details-marker {
        display: none;
    }
    .thinking-panel-body {
        padding: 0 14px 12px 14px;
        font-size: 13px;
        color: #5a6475;
        line-height: 1.7;
    }
    .thinking-live-dot {
        display: inline-block;
        width: 8px;
        height: 8px;
        border-radius: 999px;
        background: #5b8def;
        margin-right: 8px;
        animation: pulse-dot 1.2s ease-in-out infinite;
    }
    @keyframes pulse-dot {
        0%, 100% { opacity: 0.35; transform: scale(0.9); }
        50% { opacity: 1; transform: scale(1); }
    }

    /* 7. 历史会话行：改回 Streamlit 原生按钮事件，避免链接跳转造成白屏 */
    div[class*="st-key-history_row_"] [data-testid="stHorizontalBlock"] {
        align-items: center !important;
        gap: 0.15rem !important;
        margin-bottom: 0 !important;
        flex-wrap: nowrap !important; /* 强制同一行显示，避免删除按钮被挤到下一行 */
    }
    /* 压缩不同历史对话条目之间的垂直间隔，让列表更紧凑 */
    div[class*="st-key-history_row_"] {
        margin: -6px 0 !important;
        padding: 0 !important;
    }
    div[class*="st-key-history_row_"] .stButton,
    div[class*="st-key-history_row_"] [data-testid="stButton"] {
        margin: 0 !important;
        padding: 0 !important;
    }
    div[class*="st-key-history_row_"] [data-testid="stHorizontalBlock"] > div:nth-of-type(1) {
        flex: 1 1 auto !important;
        min-width: 0 !important;
    }
    div[class*="st-key-history_row_"] [data-testid="stHorizontalBlock"] > div:nth-of-type(1) .stButton button {
        width: 100% !important;
        white-space: nowrap !important;
        overflow: hidden !important;
        text-overflow: ellipsis !important;
        padding: 3px 10px !important;
        border-radius: 18px !important;
        background-color: transparent !important;
        color: #444746 !important;
    }
    div[class*="st-key-history_row_"] [data-testid="stHorizontalBlock"] > div:nth-of-type(1) .stButton button:hover {
        background-color: #eef2f6 !important;
        color: #1f1f1f !important;
    }
    div[class*="st-key-history_row_"][data-active="true"] [data-testid="stHorizontalBlock"] > div:nth-of-type(1) .stButton button {
        background-color: #d3e3fd !important;
        color: #041e49 !important;
        font-weight: 500 !important;
    }
    /* 右侧两个操作列始终保留固定宽度，避免 hover 后把布局挤换行。
       默认只隐藏按钮本身，不再把整列宽度压缩成 0。 */
    div[class*="st-key-history_row_"] [data-testid="stHorizontalBlock"] > div:nth-of-type(2),
    div[class*="st-key-history_row_"] [data-testid="stHorizontalBlock"] > div:nth-of-type(3) {
        flex: 0 0 32px !important;
        width: 32px !important;
        min-width: 32px !important;
        max-width: 32px !important;
        opacity: 0 !important;
        visibility: hidden !important;
        pointer-events: none !important;
        overflow: hidden !important;
        transition: opacity 0.12s ease-in-out !important;
    }
    /* 鼠标悬浮到当前历史对话这一整行时，再显示操作按钮 */
    div[class*="st-key-history_row_"] [data-testid="stHorizontalBlock"]:hover > div:nth-of-type(2),
    div[class*="st-key-history_row_"] [data-testid="stHorizontalBlock"]:hover > div:nth-of-type(3) {
        opacity: 1 !important;
        visibility: visible !important;
        pointer-events: auto !important;
    }
    div[class*="st-key-history_row_"] [data-testid="stHorizontalBlock"] > div:nth-of-type(2) .stButton button,
    div[class*="st-key-history_row_"] [data-testid="stHorizontalBlock"] > div:nth-of-type(3) .stButton button {
        width: 28px !important;
        min-width: 28px !important;
        height: 28px !important;
        min-height: 28px !important;
        padding: 0 !important;
        border-radius: 999px !important;
        justify-content: center !important;
        background-color: transparent !important;
    }
    div[class*="st-key-history_row_"] [data-testid="stHorizontalBlock"] > div:nth-of-type(2) .stButton button:hover,
    div[class*="st-key-history_row_"] [data-testid="stHorizontalBlock"] > div:nth-of-type(3) .stButton button:hover {
        background-color: #e1e3e1 !important;
    }

    /* 8. 重命名确认区域：跑道型按钮横向铺满 */
    .rename-action-row [data-testid="stHorizontalBlock"] {
        gap: 8px;
    }
    .rename-action-row [data-testid="stButton"] button {
        border-radius: 50px !important; /* 跑道型（完全圆角） */
        width: 100% !important; /* 横向铺满 */
        text-align: center !important;
        justify-content: center !important;
        padding: 6px 0 !important;
        background-color: #f0f4f9 !important;
        border: 1px solid #e1e3e1 !important;
        font-weight: 500 !important;
        color: #444746 !important;
    }
    .rename-action-row [data-testid="stButton"] button:hover {
        background-color: #e1e3e1 !important;
    }
</style>
""", unsafe_allow_html=True)

# 全局加载遮罩：在切换会话、重命名、删除时先显示等待动画，减少“白屏一下”的割裂感
st.markdown("""
<div id="app-loading-overlay" style="
    position: fixed;
    inset: 0;
    background: rgba(255,255,255,0.72);
    backdrop-filter: blur(2px);
    display: none;
    align-items: center;
    justify-content: center;
    z-index: 9999;
">
    <div style="display:flex; flex-direction:column; align-items:center; gap:12px;">
        <div style="
            width: 30px;
            height: 30px;
            border: 3px solid #dbe4f3;
            border-top-color: #5b8def;
            border-radius: 999px;
            animation: spin 0.8s linear infinite;
        "></div>
        <div id="app-loading-text" style="font: 500 14px Inter, sans-serif; color:#445066;">正在处理中...</div>
    </div>
</div>
<style>
@keyframes spin {
    from { transform: rotate(0deg); }
    to { transform: rotate(360deg); }
}
</style>
<script>
window.showAppLoading = function(message) {
    const overlay = document.getElementById('app-loading-overlay');
    const text = document.getElementById('app-loading-text');
    if (text && message) text.innerText = message;
    if (overlay) overlay.style.display = 'flex';
};
window.hideAppLoading = function() {
    const overlay = document.getElementById('app-loading-overlay');
    if (overlay) overlay.style.display = 'none';
};
window.addEventListener('load', function() {
    setTimeout(function() {
        window.hideAppLoading();
    }, 120);
});
</script>
""", unsafe_allow_html=True)

# 顶层全局占位：专门承载整页等待遮罩，避免把等待动画渲染到侧边栏局部区域。
global_loading_placeholder = st.empty()


# 异步方法：向后端请求流式聊天数据
async def send_message_stream_async(message: str):
    try:
        # 使用 httpx 的异步客户端
        async with httpx.AsyncClient(timeout=60.0) as client:
            # 开启流式 POST 请求
            async with client.stream(
                "POST",
                f"{API_BASE_URL}/chat",
                json={
                    "session_id": st.session_state.session_id,
                    "message": message,
                    "stream": True
                }
            ) as response:
                if response.status_code != 200:
                    st.error(f"请求失败: {response.status_code}")
                    return

                # 逐行读取服务器发回的数据
                async for line in response.aiter_lines():
                    if not line or not line.startswith("data: "):
                        continue
                    
                    try:
                        # 解析每一行 JSON 数据
                        data = json.loads(line[6:])
                        # 不再只处理 token，而是把后端发来的事件原样交给上层 UI 分流。
                        yield data
                        if data.get("done") or data.get("type") == "done":
                            break
                    except json.JSONDecodeError:
                        continue
    except Exception as e:
        st.error(f"流式请求失败: {e}")
        yield {"type": "error", "message": str(e), "sources": [], "done": True}


# 辅助方法：发送普通的 API 请求（如创建会话、上传文件）
def api_request(method, path, **kwargs):
    try:
        resp = requests.request(method, f"{API_BASE_URL}{path}", **kwargs)
        if resp.status_code == 200:
            return resp.json()
    except Exception as e:
        st.error(f"请求失败: {e}")
    return None


# 功能：创建一个新的聊天会话
def create_session():
    # 清除旧的错误提示
    st.empty()
    # 向后端发送请求，创建一个新会话
    data = api_request("POST", "/sessions")
    if data and "session_id" in data:
        # 1. 核心更新：切换到新会话 ID
        st.session_state.session_id = data["session_id"]
        # 2. 核心更新：立即彻底清空当前页面的消息列表
        st.session_state.messages = []
        # 3. 新会话先放入本地缓存，后续切换时可以直接读取
        st.session_state.session_history_cache[data["session_id"]] = []
        # 3. 刷新侧边栏列表
        load_sessions()
        # 4. 成功反馈
        st.toast("✅ 已进入新会话", icon="🚀")
        return True
    else:
        st.error("❌ 创建会话失败，请检查后端服务是否正常运行")
        return False


# 功能：从服务器获取所有的历史会话列表
def load_sessions():
    data = api_request("GET", "/sessions")
    if data:
        st.session_state.session_list = data
    else:
        st.session_state.session_list = []


# 功能：加载某个特定会话的所有聊天历史
def load_session_history(session_id):
    # 优先读取本地缓存，减少频繁切换会话时的接口等待
    if session_id in st.session_state.session_history_cache:
        st.session_state.session_id = session_id
        st.session_state.messages = st.session_state.session_history_cache[session_id]
        return True

    data = api_request("GET", f"/sessions/{session_id}")
    if data:
        st.session_state.session_id = session_id
        messages = []
        for msg in data.get("messages", []):
            metadata = msg.get("metadata", {})
            messages.append({
                "role": msg["role"],
                "content": msg["content"],
                # 旧数据可能把来源直接放在消息里；新数据优先从 metadata 里读取。
                "sources": metadata.get("sources", msg.get("sources", [])),
                "thinking_steps": metadata.get("thinking_steps", []),
            })
        st.session_state.messages = messages
        st.session_state.session_history_cache[session_id] = messages
        return True
    return False


# 功能：删除指定的会话
def delete_session(session_id):
    # 调用后端删除接口
    resp = api_request("DELETE", f"/sessions/{session_id}")
    if resp:
        # 如果删除的是当前正在看的会话，就重置状态
        if st.session_state.session_id == session_id:
            st.session_state.session_id = None
            st.session_state.messages = []
        # 同步清理本地缓存，避免删除后还能读到旧内容
        st.session_state.session_history_cache.pop(session_id, None)
        # 刷新列表
        load_sessions()
        st.toast("🗑️ 会话已删除")
        return True
    return False


# 功能：重命名指定的会话
def rename_session(session_id, new_name):
    # 调用后端重命名接口
    resp = api_request("PUT", f"/sessions/{session_id}/rename", json={"name": new_name})
    if resp:
        # 刷新列表
        load_sessions()
        st.toast("✏️ 重命名成功")
        return True
    return False


# 桥接方法：在 Streamlit 环境中运行异步的流式请求
def send_message_stream(message: str):
    # 创建一个新的事件循环，因为 Streamlit 是多线程运行的
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    gen = send_message_stream_async(message)
    try:
        while True:
            try:
                # 逐个获取异步产生的值
                item = loop.run_until_complete(gen.__anext__())
                yield item
            except StopAsyncIteration:
                break
    finally:
        loop.close()


# 功能：上传文件到知识库
def upload_document(file):
    files = {"file": (file.name, file, file.type)}
    return api_request("POST", "/knowledge/upload", files=files)


# 功能：清空知识库文档列表缓存，保证上传/删除后能立刻看到最新结果
def invalidate_documents_cache():
    st.session_state.documents_cache = None
    st.session_state.documents_cache_time = 0.0


# 功能：列出知识库中已有的所有文档
def list_documents():
    # 对文档列表做短时缓存，避免每次 rerun 都重新请求
    cache_expired = time.time() - st.session_state.documents_cache_time > 5
    if st.session_state.documents_cache is not None and not cache_expired:
        return st.session_state.documents_cache
    data = api_request("GET", "/knowledge/documents")
    documents = data.get("documents", []) if data else []
    st.session_state.documents_cache = documents
    st.session_state.documents_cache_time = time.time()
    return documents


# 功能：删除指定知识库文档
def delete_document(doc_id, filename=""):
    resp = api_request("DELETE", f"/knowledge/documents/{doc_id}")
    if resp:
        invalidate_documents_cache()
        st.toast(f"🗑️ 已删除文档：{filename or '知识库文档'}")
        return True
    return False


# 功能：在知识库中进行纯检索（不生成回答）
def search_knowledge(query, top_k=5):
    data = api_request("POST", "/knowledge/search", json={"query": query, "top_k": top_k})
    return data.get("results", []) if data else []


def render_thinking_panel(thinking_steps, expanded=True):
    """把思考过程渲染成可折叠面板。
    在回答生成前保持展开，开始回答后自动折叠，但内容仍然保留可查看。"""
    if not thinking_steps:
        return

    safe_lines = []
    for step in thinking_steps:
        safe_lines.append(f"• {html.escape(step)}")
    body = "<br>".join(safe_lines)
    details_attr = "open" if expanded else ""
    title = "正在思考中..." if expanded else "已完成思考，点击查看"

    st.markdown(
        f"""
        <details class="thinking-panel" {details_attr}>
            <summary><span class="thinking-live-dot"></span>{title}</summary>
            <div class="thinking-panel-body">{body}</div>
        </details>
        """,
        unsafe_allow_html=True,
    )


def render_source_cards(sources):
    """统一渲染参考来源卡片，避免同一段 UI 代码重复出现。"""
    if not sources:
        return

    # 检索结果里可能包含同一文档的多个片段。
    # 这里按文档名去重，并保留最高置信度与命中片段数，避免出现 3 张同名卡片。
    unique_sources = {}
    for source in sources:
        document_name = source.get("document", "参考文档")
        score = source.get("score", 0)
        if document_name not in unique_sources:
            unique_sources[document_name] = {
                "document": document_name,
                "score": score,
                "match_count": 1,
            }
        else:
            unique_sources[document_name]["score"] = max(unique_sources[document_name]["score"], score)
            unique_sources[document_name]["match_count"] += 1

    display_sources = list(unique_sources.values())[:3]
    cols = st.columns(len(display_sources) if len(display_sources) < 3 else 3)
    for i, source in enumerate(display_sources):
        with cols[i]:
            st.markdown(
                f"""
                <div class="source-card">
                    <div style="font-weight: 500; margin-bottom: 4px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">{source.get('document', '参考文档')}</div>
                    <div style="font-size: 11px; color: #444746;">置信度: {source.get('score', 0):.1%}</div>
                    <div style="font-size: 11px; color: #6b7280; margin-top: 2px;">命中片段: {source.get('match_count', 1)}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_user_bubble(content: str):
    """把用户消息渲染成右侧气泡，避免依赖 Streamlit 默认 DOM。"""
    safe_content = html.escape(content).replace("\n", "<br>")
    st.markdown(
        f"""
        <div style="display:flex; justify-content:flex-end; margin: 10px 0;">
            <div style="
                max-width:min(76%, 720px);
                background:#eef3fd;
                color:#1f1f1f;
                border:1px solid #dfe7f5;
                border-radius:18px;
                padding:12px 16px;
                line-height:1.6;
                box-shadow:0 1px 4px rgba(0,0,0,0.04);
                word-break:break-word;
            ">{safe_content}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_assistant_block(content: str, sources=None):
    """把助手消息渲染成左侧回答块，并附带参考来源。"""
    avatar_col, content_col = st.columns([0.06, 0.94])
    with avatar_col:
        st.markdown(
            """
            <div style="
                width:34px;height:34px;border-radius:999px;
                background:#f3f4f6;display:flex;align-items:center;justify-content:center;
                font-size:18px;margin-top:2px;
            ">🤖</div>
            """,
            unsafe_allow_html=True,
        )
    with content_col:
        st.markdown(content)
        render_source_cards(sources)


def render_assistant_message(content: str, sources=None, thinking_steps=None):
    """渲染完整的助手消息：先显示折叠后的思考摘要，再显示正式回答。"""
    avatar_col, content_col = st.columns([0.06, 0.94])
    with avatar_col:
        st.markdown(
            """
            <div style="
                width:34px;height:34px;border-radius:999px;
                background:#f3f4f6;display:flex;align-items:center;justify-content:center;
                font-size:18px;margin-top:2px;
            ">🤖</div>
            """,
            unsafe_allow_html=True,
        )
    with content_col:
        if thinking_steps:
            render_thinking_panel(thinking_steps, expanded=False)
        st.markdown(content)
        render_source_cards(sources)


def show_loading_placeholder(message: str):
    """在页面顶部显示一个固定的全局等待遮罩，减少操作时的白屏感。"""
    global_loading_placeholder.markdown(
        f"""
        <div style="
            position: fixed;
            inset: 0;
            background: rgba(255,255,255,0.72);
            backdrop-filter: blur(2px);
            z-index: 9998;
            display: flex;
            align-items: center;
            justify-content: center;
        ">
            <div style="display:flex; flex-direction:column; align-items:center; gap:12px;">
                <div style="
                    width: 30px;
                    height: 30px;
                    border: 3px solid #dbe4f3;
                    border-top-color: #5b8def;
                    border-radius: 999px;
                    animation: spin 0.8s linear infinite;
                "></div>
                <div style="font: 500 14px Inter, sans-serif; color:#445066;">{message}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    return global_loading_placeholder


# --- 初始化全局状态 (Session State) ---
# st.session_state 是 Streamlit 用来在页面刷新时保持数据的“笔记本”
if "session_id" not in st.session_state:
    # 存储当前正在进行的会话 ID
    st.session_state.session_id = None
if "messages" not in st.session_state:
    # 存储当前会话的所有聊天消息列表
    st.session_state.messages = []
if "session_list" not in st.session_state:
    # 存储左侧侧边栏显示的会话历史列表
    load_sessions()
if "session_history_cache" not in st.session_state:
    # 缓存已加载过的会话内容，减少切换会话时的等待
    st.session_state.session_history_cache = {}
if "documents_cache" not in st.session_state:
    # 缓存知识库文档列表
    st.session_state.documents_cache = None
if "documents_cache_time" not in st.session_state:
    # 记录文档列表缓存时间
    st.session_state.documents_cache_time = 0.0
if "pending_delete_session_id" not in st.session_state:
    # 存储准备删除、但还未确认的会话 ID
    st.session_state.pending_delete_session_id = None
if "pending_delete_session_name" not in st.session_state:
    # 存储待删除会话的标题，方便在弹窗中提示用户
    st.session_state.pending_delete_session_name = ""
if "pending_prompt" not in st.session_state:
    # 首页首次提问时，先把问题暂存下来，等会话创建完成后立即进入真正的流式回答流程。
    st.session_state.pending_prompt = None
if "pending_delete_document_id" not in st.session_state:
    # 存储准备删除、但还未确认的知识库文档 ID
    st.session_state.pending_delete_document_id = None
if "pending_delete_document_name" not in st.session_state:
    # 存储待删除文档名称，弹窗里做提示
    st.session_state.pending_delete_document_name = ""


@st.dialog("确认删除历史对话")
def confirm_delete_dialog():
    """删除前弹窗确认，避免用户误删历史对话。"""
    session_id = st.session_state.pending_delete_session_id
    session_name = st.session_state.pending_delete_session_name or "该对话"

    st.markdown(
        f"确定要删除“{session_name}”吗？删除后将无法恢复。",
    )
    st.caption("建议确认该历史对话不再需要后再删除。")

    cancel_col, delete_col = st.columns(2)
    with cancel_col:
        if st.button("取消", use_container_width=True, key="cancel_delete_dialog"):
            st.session_state.pending_delete_session_id = None
            st.session_state.pending_delete_session_name = ""
            st.rerun()
    with delete_col:
        if st.button("确认删除", use_container_width=True, key="confirm_delete_dialog"):
            loading_overlay = show_loading_placeholder("正在删除对话...")
            with st.spinner("正在删除对话..."):
                delete_session(session_id)
            loading_overlay.empty()
            st.session_state.pending_delete_session_id = None
            st.session_state.pending_delete_session_name = ""
            st.rerun()


@st.dialog("确认删除知识库文档")
def confirm_delete_document_dialog():
    """删除前弹窗确认，避免误删知识库文档。"""
    document_id = st.session_state.pending_delete_document_id
    document_name = st.session_state.pending_delete_document_name or "该文档"

    st.markdown(f"确定要删除知识库文档“{document_name}”吗？")
    st.caption("删除后会同时清理原始文件、缓存切块和向量库中的对应记录。")

    cancel_col, delete_col = st.columns(2)
    with cancel_col:
        if st.button("取消", use_container_width=True, key="cancel_delete_document_dialog"):
            st.session_state.pending_delete_document_id = None
            st.session_state.pending_delete_document_name = ""
            st.rerun()
    with delete_col:
        if st.button("确认删除", use_container_width=True, key="confirm_delete_document_dialog"):
            loading_overlay = show_loading_placeholder("正在删除知识库文档...")
            with st.spinner("正在删除知识库文档..."):
                delete_document(document_id, document_name)
            loading_overlay.empty()
            st.session_state.pending_delete_document_id = None
            st.session_state.pending_delete_document_name = ""
            st.rerun()

# --- 侧边栏布局 (Sidebar) ---
with st.sidebar:
    # 侧边栏标题：仿 Gemini 风格，包含发起新对话按钮
    st.markdown("""
        <div class="sidebar-topbar">
            <span class="sidebar-topbar-title">Gemini</span>
            <span class="sidebar-topbar-menu">☰</span>
        </div>
    """, unsafe_allow_html=True)

    # 1. 发起新对话按钮（移到顶部框区域内视觉上，这里代码保持在标题下）
    if st.button("✨ 发起新对话", use_container_width=True):
        loading_overlay = show_loading_placeholder("正在创建新对话...")
        with st.spinner("正在创建新对话..."):
            create_session()
        loading_overlay.empty()

    # 2. 导航菜单
    st.markdown("""
        <div style="margin-top: 15px;">
            <div style="padding: 8px 12px; color: #444746; display: flex; align-items: center; cursor: pointer; border-radius: 20px;">
                <span style="margin-right: 12px;">🔍</span> 搜索对话内容
            </div>
        </div>
    """, unsafe_allow_html=True)
    
    # 将知识库管理整合进“库”
    with st.expander("📚 知识库管理", expanded=False):
        # 用简短提示把上传支持的格式和用途说明清楚，避免只看到一个默认上传控件。
        st.markdown(
            """
            <p class="kb-upload-hint">
                上传 PDF、DOCX、TXT、CSV 或 Markdown 文档，系统会自动解析内容并加入知识库。
            </p>
            """,
            unsafe_allow_html=True,
        )
        uploaded_file = st.file_uploader(
            "上传文档",
            type=["pdf", "docx", "txt", "csv", "md"],
            label_visibility="collapsed"
        )
        if uploaded_file:
            if st.button("🚀 开始处理", use_container_width=True):
                with st.spinner("处理中..."):
                    result = upload_document(uploaded_file)
                    if result:
                        invalidate_documents_cache()
                        st.success("上传成功")
                        st.rerun()

        # 已存文档改成卡片化的小条目，阅读上比纯文本项目符号更整洁。
        st.markdown('<div class="kb-doc-list"><p style="font-size: 12px; color: #666; margin: 0 0 8px 0;">已存文档</p>', unsafe_allow_html=True)
        docs = list_documents()
        if docs:
            for doc in docs[:8]:
                document_id = doc.get("document_id")
                filename = doc.get("filename", "未命名文档")
                status = doc.get("status", "")
                title_col, delete_col = st.columns([10, 1])
                with title_col:
                    st.markdown(
                        f"""
                        <div class="kb-doc-item">
                            <div>• {filename}</div>
                            <div class="kb-doc-caption">状态：{status}</div>
                        </div>
                        """,
                        unsafe_allow_html=True
                    )
                with delete_col:
                    if st.button("🗑️", key=f"delete_doc_{document_id}", help=f"删除 {filename}"):
                        st.session_state.pending_delete_document_id = document_id
                        st.session_state.pending_delete_document_name = filename
        else:
            st.markdown('<div class="kb-doc-item">暂无已上传文档</div>', unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)
    
    st.divider()

    # 3. 历史会话列表（最近）
    if st.session_state.get("session_list"):
        st.markdown('<p style="font-size: 13px; font-weight: 500; color: #444746; padding: 0 12px; margin-bottom: 5px;">最近</p>', unsafe_allow_html=True)
        for session in st.session_state.session_list:
            sid = session["session_id"]
            name = session.get("name", "新会话")
            is_active = sid == st.session_state.session_id

            # 历史会话改成原生按钮事件流，避免 HTML 链接跳转导致整页白屏。
            row_wrapper = st.container(key=f"history_row_{sid}")
            row_wrapper.markdown(
                f'<div style="display:none;" data-active="{"true" if is_active else "false"}"></div>',
                unsafe_allow_html=True,
            )
            with row_wrapper:
                title_col, rename_col, delete_col = st.columns([12, 1, 1])
                with title_col:
                    if st.button(
                        f"💬 {name}",
                        key=f"open_session_{sid}",
                        use_container_width=True,
                        help=name,
                    ):
                        if sid != st.session_state.session_id:
                            loading_overlay = show_loading_placeholder("正在切换对话...")
                            with st.spinner("正在切换对话..."):
                                load_session_history(sid)
                            loading_overlay.empty()
                with rename_col:
                    if st.button("✏️", key=f"rename_session_{sid}", help="重命名"):
                        st.session_state[f"renaming_{sid}"] = True
                with delete_col:
                    if st.button("🗑️", key=f"delete_session_{sid}", help="删除"):
                        st.session_state.pending_delete_session_id = sid
                        st.session_state.pending_delete_session_name = name

            # 处理重命名输入框
            if st.session_state.get(f"renaming_{sid}"):
                with st.container():
                    new_name = st.text_input("新名称", value=name, key=f"in_{sid}", label_visibility="collapsed")
                    st.markdown('<div class="rename-action-row">', unsafe_allow_html=True)
                    c1, c2 = st.columns(2)
                    with c1:
                        if st.button("✅ 确认", key=f"ok_{sid}", use_container_width=True):
                            loading_overlay = show_loading_placeholder("正在重命名...")
                            with st.spinner("正在重命名..."):
                                rename_session(sid, new_name)
                            loading_overlay.empty()
                            del st.session_state[f"renaming_{sid}"]
                    with c2:
                        if st.button("❌ 取消", key=f"can_{sid}", use_container_width=True):
                            del st.session_state[f"renaming_{sid}"]
                    st.markdown('</div>', unsafe_allow_html=True)

# 删除确认弹窗放在侧边栏交互之后触发。
# 这样点击删除按钮的同一轮渲染里就能直接弹窗，不会先等一次额外刷新。
if st.session_state.pending_delete_session_id:
    confirm_delete_dialog()
if st.session_state.pending_delete_document_id:
    confirm_delete_document_dialog()

# --- 主页面布局 ---
if not st.session_state.session_id:
    # 仿 Gemini 空白页：展示欢迎语和建议
    st.markdown("""
        <div style="display: flex; flex-direction: column; align-items: center; justify-content: center; height: 60vh; text-align: center;">
            <h1 style="font-size: 50px; font-weight: 500; color: #1f1f1f; margin-bottom: 20px; background: linear-gradient(to right, #4285f4, #9b72cb, #d96570); -webkit-background-clip: text; -webkit-text-fill-color: transparent;">您好</h1>
            <p style="font-size: 22px; color: #444746;">今天我能帮您做些什么？</p>
        </div>
    """, unsafe_allow_html=True)
    
    # 首页输入框：输入问题后自动创建会话
    if prompt := st.chat_input("问问 AI"):
        loading_overlay = show_loading_placeholder("正在创建新对话...")
        with st.spinner("正在创建新对话..."):
            created = create_session()
        loading_overlay.empty()
        if created:
            # 不在这里直接只显示用户消息，而是把问题挂起；
            # 下一轮渲染进入正式聊天页后，会立刻触发完整的“思考中 -> 回答流”链路。
            st.session_state.pending_prompt = prompt
            st.rerun()
else:
    # 1. 聊天记录容器
    chat_container = st.container()
    
    with chat_container:
        for message in st.session_state.messages:
            role = message["role"]
            content = message["content"]
            sources = message.get("sources", [])
            thinking_steps = message.get("thinking_steps", [])
            if role == "user":
                render_user_bubble(content)
            else:
                render_assistant_message(content, sources, thinking_steps)

    # 2. 底部输入区（CSS 已将其固定并美化）
    # 优先消费首页创建新会话时挂起的问题，这样第一次提问也能马上进入流式回答。
    prompt = st.chat_input("问问 AI") or st.session_state.pending_prompt
    if prompt:
        # 挂起问题只应消费一次，避免 rerun 后重复发送。
        st.session_state.pending_prompt = None
        st.session_state.messages.append({"role": "user", "content": prompt})
        # 把用户刚发出的内容同步写入缓存，减少切换回来时再次拉取等待。
        if st.session_state.session_id:
            cached_messages = st.session_state.session_history_cache.get(st.session_state.session_id, []).copy()
            cached_messages.append({"role": "user", "content": prompt})
            st.session_state.session_history_cache[st.session_state.session_id] = cached_messages
        with chat_container:
            render_user_bubble(prompt)

            assistant_outer = st.container()
            with assistant_outer:
                avatar_col, content_col = st.columns([0.06, 0.94])
                with avatar_col:
                    st.markdown(
                        """
                        <div style="
                            width:34px;height:34px;border-radius:999px;
                            background:#f3f4f6;display:flex;align-items:center;justify-content:center;
                            font-size:18px;margin-top:2px;
                        ">🤖</div>
                        """,
                        unsafe_allow_html=True,
                    )
                with content_col:
                    # 思考过程和最终回答分别使用独立占位符，方便在回答开始后折叠思考区。
                    thinking_placeholder = st.empty()
                    answer_placeholder = st.empty()
                    sources_placeholder = st.empty()

                full_response = ""
                final_sources = []
                thinking_steps = []
                answer_started = False
                
                # 事件流分三类：thinking（思考说明）、token（正式回答）、done（结束）。
                for event in send_message_stream(prompt):
                    event_type = event.get("type", "token")

                    if event_type == "start":
                        # start 事件由后端第一时间发出，用来立刻打破“界面静止”的感觉。
                        start_message = event.get("message", "").strip() or "正在开始处理你的问题..."
                        if not thinking_steps:
                            thinking_steps.append(start_message)
                        with thinking_placeholder.container():
                            render_thinking_panel(thinking_steps, expanded=True)

                    elif event_type == "thinking":
                        thinking_message = event.get("message", "").strip()
                        if thinking_message:
                            thinking_steps.append(thinking_message)
                            with thinking_placeholder.container():
                                render_thinking_panel(thinking_steps, expanded=not answer_started)

                        event_sources = event.get("sources", [])
                        if event_sources:
                            final_sources = event_sources

                    elif event_type == "token":
                        token = event.get("token", "")
                        if token:
                            full_response += token
                            if not answer_started:
                                answer_started = True
                                with thinking_placeholder.container():
                                    render_thinking_panel(thinking_steps, expanded=False)
                            answer_placeholder.markdown(full_response)
                        event_sources = event.get("sources", [])
                        if event_sources:
                            final_sources = event_sources

                    elif event_type == "done":
                        final_sources = event.get("sources", final_sources)
                        if final_sources:
                            with sources_placeholder.container():
                                render_source_cards(final_sources)

                    elif event_type == "error":
                        answer_placeholder.error(event.get("message", "流式回答失败"))
                
                # 完成后刷新并保存
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": full_response,
                    "sources": final_sources,
                    "thinking_steps": thinking_steps
                })
                if st.session_state.session_id:
                    cached_messages = st.session_state.session_history_cache.get(st.session_state.session_id, []).copy()
                    cached_messages.append({
                        "role": "assistant",
                        "content": full_response,
                        "sources": final_sources,
                        "thinking_steps": thinking_steps
                    })
                    st.session_state.session_history_cache[st.session_state.session_id] = cached_messages
                st.rerun()
