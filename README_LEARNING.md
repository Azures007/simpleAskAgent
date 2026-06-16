# RAG 智能对话助手 - 项目学习指南

欢迎来到这个 RAG（检索增强生成）项目的学习之旅！即使你没有编程经验，通过这份指南，你也能理解这个项目是如何工作的。

---

## 1. 什么是 RAG？
想象一下你请了一个超级博学的助理（大语言模型，如 GPT）。虽然他读过很多书，但他不知道你私人电脑里的文件内容。
**RAG (Retrieval-Augmented Generation)** 就是给这个助理配一个**图书管理员**：
1. **检索 (Retrieval)**：当你问问题时，图书管理员先去你的文件夹里翻找相关的资料。
2. **增强 (Augmented)**：把找到的资料整理好，贴在问题旁边。
3. **生成 (Generation)**：把问题和资料一起交给助理，助理就能根据你提供的资料给出准确的回答了。

---

## 2. 项目文件结构及作用

整个项目像一个小型公司，分成了不同的部门：

### 📁 根目录 (公司的门面)
*   **[run.py](file:///d:/AgentL/rag_demo/run.py)**: **启动开关**。负责把后勤部（API）和前台（Frontend）一起跑起来。
*   **[.env](file:///d:/AgentL/rag_demo/.env)**: **秘密记事本**。存放着访问 AI 大脑的密钥（API Key）和各种配置信息。
*   **[requirements.txt](file:///d:/AgentL/rag_demo/requirements.txt)**: **物料清单**。列出了运行这个项目需要安装的所有 Python 工具包。

### 📁 app/ (后勤部 - 核心逻辑)
这是最聪明的地方，负责处理数据和对接 AI。
*   **[main.py](file:///d:/AgentL/rag_demo/app/main.py)**: **总调度台**。所有的网络请求首先来到这里。
*   **📁 api/**: **接待处**。定义了不同的“窗口”（接口），比如聊天窗口、文档上传窗口。
    *   `chat.py`: 处理聊天请求。
    *   `knowledge.py`: 处理知识库（上传、搜索、删除文档）。
    *   `session.py`: 管理对话历史。
*   **📁 core/**: **核心大脑**。
    *   `agent.py`: 智能决策。决定是直接回答还是去查资料。
    *   `rag.py`: 具体的 RAG 逻辑（翻书、整理资料）。
    *   `chat_manager.py`: 记忆管理。记住你之前说过什么。
*   **📁 services/**: **专业工具人**。
    *   `llm_service.py`: 专门负责给 AI 发消息。
    *   `embedding_service.py`: 负责把文字转化成 AI 能听懂的“数字指纹”（向量）。
    *   `vector_store.py`: 专门存放和查找这些“数字指纹”的数据库。
    *   `document_service.py`: 负责读取各种格式的文件（PDF, Word等）。
*   **📁 models/**: **表格模板**。定义了数据交换时统一的格式。

### 📁 frontend/ (前台 - 用户界面)
*   **[app.py](file:///d:/AgentL/rag_demo/frontend/app.py)**: **用户看到的网页**。你在这里打字、上传文件，它负责把你的指令传给后勤部。

### 📁 storage/ (仓库 - 存放数据)
*   `documents/`: 存放你上传的原始文件。
*   `vectors/`: 存放文件转化后的“数字指纹”。
*   `sessions/`: 存放你的聊天历史。

---

## 3. 整个项目运行的逻辑 (数据流向)

当你输入“这个项目怎么启动？”并按下回车时，发生了以下故事：

1.  **前端 (frontend/app.py)** 捕捉到你的文字，通过网络发给 **API (app/api/chat.py)**。
2.  **API** 找到 **Agent (app/core/agent.py)**，说：“有人问了个问题，帮我处理下”。
3.  **Agent** 发现需要查资料，于是找 **RAG 引擎 (app/core/rag.py)**。
4.  **RAG 引擎** 先把你的问题发给 **向量服务 (app/services/embedding_service.py)**，把问题也变成“数字指纹”。
5.  然后去 **向量数据库 (app/services/vector_store.py)** 里比对，找出最相似的几个文件片段。
6.  **RAG 引擎** 把找出来的片段和你的问题拼在一起，变成一个更长的指令。
7.  **LLM 服务 (app/services/llm_service.py)** 把这个指令发给真正的 **AI 大脑**。
8.  **AI 大脑** 吐出一个个字（流式输出），**API** 实时传回给 **前端**，你就在屏幕上看到字一个一个蹦出来了。

---

## 4. 关键技术点
*   **FastAPI**: 像一个高速公路收费站，让数据传输变得飞快且规范。
*   **Streamlit**: 像积木一样快速搭建出漂亮的网页。
*   **LangChain**: 像胶水一样，把 AI 模型、数据库、文件读取器粘合在一起。
*   **ChromaDB**: 专门存放向量数据的“超级保险柜”。

希望这份指南能帮你快速上手这个项目！接下来，我会为每一行代码都加上保姆级的注释。
