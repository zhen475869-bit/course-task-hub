#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Codex 实时进度面板 · 一键启动器。

双击桌面的「Codex 进度面板」即可，它替你做完下面四件事：

1. 探测 8769 端口上是否已有面板在跑；
2. 没有就用 pythonw 在后台拉起 codex_live.py（无黑框、不阻塞、脱离本进程独立存活）；
3. 轮询等待服务就绪（最多约 15 秒）；
4. 调系统默认浏览器打开面板。

服务若被系统或杀软回收，再双击一次就会自动复活，不用手动敲任何命令。
默认日志自动选 codex_round*.log / codex_run.log 里修改时间最新的那个，
以后 Codex 再跑新的一轮，这个入口会自己跟过去，不需要改脚本。

零第三方依赖，只用标准库。
"""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PORT = 8769
URL = f"http://127.0.0.1:{PORT}/"

# 用同目录的 pythonw.exe 起服务，窗口不闪、控制台不驻留
PYW = Path(sys.executable).with_name("pythonw.exe")
if not PYW.exists():
    PYW = Path(sys.executable)

READY_TIMEOUT = 15.0
POLL_INTERVAL = 0.3


def pick_latest_log() -> str:
    """挑修改时间最新的轮次日志做默认视图（面板内仍可手动切换 1~5 轮）。"""
    cands = [p for p in ROOT.glob("codex_round*.log") if p.is_file()]
    cands += [p for p in ROOT.glob("codex_run.log") if p.is_file()]
    if not cands:
        return "codex_round5.log"
    return max(cands, key=lambda p: p.stat().st_mtime).name


def port_alive(host: str = "127.0.0.1", port: int = PORT, timeout: float = 0.4) -> bool:
    """只走 socket，不经过 HTTP 代理，避免本机流量被代理劫持造成误判。"""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def start_server() -> None:
    log = pick_latest_log()
    cmd = [str(PYW), str(ROOT / "codex_live.py"), "--port", str(PORT), "--log", log]
    creationflags = 0
    if os.name == "nt":
        # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP：服务脱离启动器独立存活
        creationflags = 0x00000008 | 0x00000200
    subprocess.Popen(
        cmd,
        cwd=str(ROOT),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=creationflags,
        close_fds=True,
    )


def open_browser(url: str) -> None:
    # Windows 上 os.startfile 走 ShellExecute，和双击链接完全一致，最可靠
    if os.name == "nt":
        try:
            os.startfile(url)  # type: ignore[attr-defined]
            return
        except OSError:
            pass
    webbrowser.open(url)


def main() -> int:
    if not port_alive():
        start_server()
        deadline = time.time() + READY_TIMEOUT
        while time.time() < deadline:
            if port_alive():
                break
            time.sleep(POLL_INTERVAL)
    open_browser(URL)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
