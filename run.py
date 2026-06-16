# 导入系统模块
import sys
import os
# 导入参数解析模块，用于处理命令行输入的参数
import argparse
# 导入 uvicorn，用于运行 FastAPI 后端
import uvicorn
# 导入 subprocess，用于在 Python 中运行其他程序（比如启动 Streamlit）
import subprocess

# 将当前文件夹添加到 Python 的搜索路径中，确保能找到 app 文件夹
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


# 定义启动 API 后端的函数
def run_api(host="0.0.0.0", port=8000, reload=True):
    print(f"启动 API 服务: http://{host}:{port}")
    print(f"API 文档地址: http://localhost:{port}/docs")
    # 启动 uvicorn 服务器
    uvicorn.run(
        "app.main:app",  # 指向 app/main.py 里的 app 实例
        host=host,
        port=port,
        reload=reload  # 如果为 True，修改代码后服务器会自动重启
    )


# 定义启动前端界面的函数
def run_frontend(port=8501):
    print(f"启动前端界面: http://localhost:{port}")
    # 使用 subprocess 运行 streamlit 命令
    # 相当于在命令行执行: python -m streamlit run frontend/app.py --server.port 8501
    subprocess.run([
        sys.executable, "-m", "streamlit", "run",
        "frontend/app.py",
        "--server.port", str(port)
    ])


# 定义同时启动后端和前端的函数
def run_all():
    import threading
    # 创建一个后台线程来运行 API 后端
    # 注意：在多线程模式下，uvicorn 的 reload 必须设为 False，否则会报错
    api_thread = threading.Thread(target=run_api, kwargs={"port": 8000, "reload": False})
    # 设置为守护线程，这样主程序关闭时，这个线程也会自动关闭
    api_thread.daemon = True
    api_thread.start()
    
    # 在主线程中运行前端界面（因为 Streamlit 会阻塞程序）
    run_frontend(port=8501)


# 程序入口
if __name__ == "__main__":
    # 创建命令行参数解析器
    parser = argparse.ArgumentParser(description="RAG Agent 启动脚本")
    
    # 添加“启动模式”参数
    parser.add_argument(
        "mode",
        choices=["api", "frontend", "all"],
        help="启动模式: api(仅API), frontend(仅前端), all(全部)"
    )
    
    # 添加可选的端口和主机参数
    parser.add_argument("--api-port", type=int, default=8000, help="API端口")
    parser.add_argument("--frontend-port", type=int, default=8501, help="前端端口")
    parser.add_argument("--host", default="0.0.0.0", help="API主机地址")
    parser.add_argument("--no-reload", action="store_true", help="禁用热重载")

    # 解析命令行输入的参数
    args = parser.parse_args()

    # 根据选择的模式执行对应的启动函数
    if args.mode == "api":
        run_api(host=args.host, port=args.api_port, reload=not args.no_reload)
    elif args.mode == "frontend":
        run_frontend(port=args.frontend_port)
    elif args.mode == "all":
        run_all()
