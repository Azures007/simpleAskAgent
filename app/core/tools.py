# 导入类型提示，用于标记回调函数、任意类型、字典等
from typing import List, Optional, Dict, Any, Callable
# 导入抽象基类模块，用于定义工具的标准模板
from abc import ABC, abstractmethod
# 导入日期时间模块
from datetime import datetime
# 导入日志记录
import logging
# 导入数学库，用于计算器工具
import math

# 初始化日志记录器
logger = logging.getLogger(__name__)


# 定义工具基类，所有具体的工具（如计算器）都要继承这个类
class BaseTool(ABC):
    name: str        # 工具的唯一名称
    description: str # 工具的功能描述，AI 靠这个来决定什么时候用它

    # 抽象方法：每个工具必须实现自己的 run 方法，定义具体的执行逻辑
    @abstractmethod
    def run(self, **kwargs) -> str:
        pass

    # 将自定义工具转换为 LangChain 标准格式，方便 AI 调用
    def to_langchain_tool(self):
        from langchain_core.tools import Tool
        return Tool(
            name=self.name,
            description=self.description,
            func=self.run
        )


# 具体工具 1：计算器工具
class CalculatorTool(BaseTool):
    name = "calculator"
    description = "用于数学计算。输入应该是一个数学表达式，例如 '2 + 2' 或 'sqrt(16)'"

    # 执行计算逻辑
    def run(self, expression: str = "", **kwargs) -> str:
        try:
            # 兼容多种输入参数名
            expression = expression or kwargs.get("input", "")
            # 定义允许在计算中使用的安全数学函数
            allowed_names = {
                k: v for k, v in math.__dict__.items()
                if not k.startswith("__")
            }
            allowed_names.update({"abs": abs, "round": round})
            # 使用 eval 安全地计算表达式（禁用了内置危险函数）
            result = eval(expression, {"__builtins__": {}}, allowed_names)
            return f"计算结果: {expression} = {result}"
        except Exception as e:
            return f"计算错误: {str(e)}"


# 具体工具 2：日期时间工具
class DateTimeTool(BaseTool):
    name = "datetime"
    description = "获取当前日期和时间信息"

    # 返回当前的实时时间
    def run(self, query: str = "", **kwargs) -> str:
        now = datetime.now()
        # 格式化时间并加上星期信息
        return f"当前日期时间: {now.strftime('%Y-%m-%d %H:%M:%S')}\n星期: {['一', '二', '三', '四', '五', '六', '日'][now.weekday()]}"


# 具体工具 3：知识库搜索工具（给 AI 内部调用的快捷搜索）
class KnowledgeSearchTool(BaseTool):
    name = "knowledge_search"
    description = "在知识库中搜索相关信息。输入应该是搜索查询"

    def __init__(self, search_func):
        # 绑定实际的搜索函数
        self.search_func = search_func

    # 执行搜索逻辑
    def run(self, query: str = "", **kwargs) -> str:
        try:
            import asyncio
            query = query or kwargs.get("input", "")
            # 在同步环境中运行异步搜索函数
            results = asyncio.get_event_loop().run_until_complete(
                self.search_func(query)
            )
            if not results:
                return "未找到相关知识库内容"
            
            # 格式化搜索结果并返回前 3 条
            formatted = []
            for i, r in enumerate(results[:3], 1):
                formatted.append(f"{i}. [{r.get('document', '未知')}] {r.get('content', '')[:200]}")
            return "知识库搜索结果:\n" + "\n".join(formatted)
        except Exception as e:
            return f"知识库搜索错误: {str(e)}"


# 工具管理器类：统一管理、注册和调用所有工具
class ToolManager:
    def __init__(self):
        # 存放所有已注册工具的字典
        self.tools: Dict[str, BaseTool] = {}
        # 初始化时注册默认工具
        self._register_default_tools()

    # 注册默认自带的工具
    def _register_default_tools(self):
        self.register_tool(CalculatorTool())
        self.register_tool(DateTimeTool())

    # 动态注册一个新工具
    def register_tool(self, tool: BaseTool):
        self.tools[tool.name] = tool
        logger.info(f"工具已注册: {tool.name}")

    # 根据名称获取某个工具
    def get_tool(self, name: str) -> Optional[BaseTool]:
        return self.tools.get(name)

    # 获取所有已注册的工具
    def get_all_tools(self) -> Dict[str, BaseTool]:
        return self.tools

    # 获取所有工具的 LangChain 版本（供 Agent 使用）
    def get_langchain_tools(self):
        lc_tools = []
        for tool in self.tools.values():
            lc_tools.append(tool.to_langchain_tool())
        return lc_tools

    # 核心方法：根据名称运行指定的工具
    def run_tool(self, name: str, **kwargs) -> str:
        tool = self.get_tool(name)
        if tool:
            return tool.run(**kwargs)
        return f"工具 {name} 不存在"


# 创建单例对象，全局通用
tool_manager = ToolManager()