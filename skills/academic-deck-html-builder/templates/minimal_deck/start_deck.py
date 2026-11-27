#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
start_deck.py
=============
学术汇报离线 HTML 演示系统轻量启动器 (零外部依赖)
使用 Python 标准库 http.server 启动本地端口，防止 CORS 阻断并自动调用系统默认浏览器。
"""

import sys
import threading
import webbrowser
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

def main():
    root_dir = Path(__file__).resolve().parent
    index_file = root_dir / "index.html"

    if not index_file.exists():
        print(f"[ERROR] 未找到入口文件: {index_file}")
        print("请检查打包产物是否生成了 index.html 入口。")
        sys.exit(1)

    # 动态绑定可用端口 (0 表示系统随机分配未占用端口)
    handler = partial(SimpleHTTPRequestHandler, directory=str(root_dir))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_port
    url = f"http://127.0.0.1:{port}/"

    print("=" * 60)
    print(" 学术汇报离线交互演示系统已启动 (Academic Deck)")
    print("=" * 60)
    print(f" 本地运行根目录 : {root_dir}")
    print(f" 浏览器访问地址 : {url}")
    print(" 快捷按键说明   : 左右方向键翻页 | F 全屏 | R 演讲备忘 | G 参考线")
    print(" 退出演示服务   : 请在终端按下 Ctrl + C")
    print("=" * 60)

    # 延迟 0.5s 打开浏览器
    threading.Timer(0.5, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[INFO] 正在关闭本地演示服务器...")
        server.server_close()
        print("[INFO] 本地演示服务已退出。")

if __name__ == "__main__":
    main()
