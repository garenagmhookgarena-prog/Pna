# -*- coding: utf-8 -*-
"""
MaePla V3 Trading Cockpit — Main Desktop Entrypoint (Edge App Window + Self-Healing Watchdog)
=============================================================================================
- บังคับ sys.dont_write_bytecode = True (ไร้ __pycache__)
- เปิด FastAPI/uvicorn บน 127.0.0.1:8765 ใน background thread พร้อม Self-Healing Auto-Restart
- เปิดหน้าต่างแอปเนทีฟด้วย Microsoft Edge App Mode (--app=http://...) หรือ PyWebView/เบราว์เซอร์อัตโนมัติ
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

sys.dont_write_bytecode = True

COCKPIT_ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
if str(COCKPIT_ROOT) not in sys.path:
    sys.path.insert(0, str(COCKPIT_ROOT))


def _check_health(url: str, timeout: float = 1.2) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return resp.status == 200
    except Exception:
        return False


def _wait_server_ready(url: str, timeout_sec: float = 35.0) -> bool:
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        if _check_health(url, timeout=1.5):
            return True
        time.sleep(0.25)
    return False


def _open_native_app_window(url: str) -> None:
    """เปิดหน้าต่างแอปเนทีฟไร้แถบ URL ด้วย Edge/Chrome --app (ลื่น 60fps และเสถียร 100% บน Windows)"""
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        shutil.which("msedge") or "",
        shutil.which("chrome") or "",
    ]
    for exe in candidates:
        if exe and os.path.isfile(exe):
            try:
                subprocess.Popen(
                    [exe, f"--app={url}", "--window-size=1600,960"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return
            except Exception:
                pass
    webbrowser.open(url)


def _run_uvicorn_with_watchdog(host: str, port: int, enable_mt5: bool, stop_flag: threading.Event) -> None:
    import uvicorn
    from backend.api.routes import create_app

    while not stop_flag.is_set():
        try:
            app = create_app(cockpit_root=COCKPIT_ROOT, enable_mt5=enable_mt5)
            config = uvicorn.Config(app, host=host, port=port, log_level="warning", access_log=False)
            server = uvicorn.Server(config)
            server.run()
        except Exception as exc:
            sys.stderr.write(f"[Self-Healing Watchdog] Backend restarted after error: {exc}\n")
        if not stop_flag.is_set():
            time.sleep(1.5)


def main() -> None:
    ap = argparse.ArgumentParser(description="MaePla V3 Trading Cockpit")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--sim-only", action="store_true", help="เริ่มในโหมด SIM โดยไม่เชื่อมต่อ MT5")
    ap.add_argument("--headless", action="store_true", help="รันเฉพาะ API Server ไม่เปิดหน้าต่าง GUI")
    ap.add_argument("--pywebview", action="store_true", help="ใช้หน้าต่าง PyWebView แทน Edge App Mode")
    args = ap.parse_args()

    base_url = f"http://{args.host}:{args.port}"
    health_url = f"{base_url}/api/health"

    # หากเซิร์ฟเวอร์เปิดอยู่แล้ว ให้เปิดหน้าต่างใหม่ทันทีไม่ต้องรอ
    if _check_health(health_url, timeout=1.0):
        print(f"[MaePla V3] Server ทำงานอยู่แล้วที่ {base_url} -> กำลังเปิดหน้าต่าง...")
        if not args.headless:
            _open_native_app_window(base_url)
        return

    print("=" * 64)
    print("  MaePla V3 Trading Cockpit (XAUUSDm • 10 TFs • Self-Healing)")
    print("=" * 64)
    print(f"[1/2] กำลังเปิดเซิร์ฟเวอร์และโหลดข้อมูล 10 ไทม์เฟรมจาก MT5 ({base_url})...")

    stop_flag = threading.Event()
    srv_thread = threading.Thread(
        target=_run_uvicorn_with_watchdog,
        args=(args.host, args.port, not args.sim_only, stop_flag),
        daemon=True,
    )
    srv_thread.start()

    ready = _wait_server_ready(health_url, timeout_sec=35.0)
    if not ready:
        print("[ERROR] เซิร์ฟเวอร์ใช้เวลานานเกินกำหนด กรุณาตรวจสอบ MT5 หรือพอร์ต 8765")
    else:
        print(f"[2/2] พร้อมใช้งาน 100%! เปิดหน้าจอที่ {base_url}")

    if args.headless:
        try:
            while True:
                time.sleep(1.0)
        except KeyboardInterrupt:
            stop_flag.set()
        return

    if args.pywebview:
        try:
            import webview  # type: ignore

            webview.create_window(
                "MaePla V3 Trading Cockpit (XAUUSDm • 10 TFs • Human-in-the-Loop)",
                base_url,
                width=1600,
                height=960,
                min_size=(1200, 760),
                background_color="#0b1120",
            )
            webview.start(gui="edgechromium")
            stop_flag.set()
            return
        except Exception as exc:
            print(f"[WARN] PyWebView เปิดไม่สำเร็จ ({exc}) -> สลับเป็น Edge App Mode อัตโนมัติ")

    _open_native_app_window(base_url)
    print("กด Ctrl+C หรือปิดหน้าต่างนี้เพื่อหยุดเซิร์ฟเวอร์")
    try:
        while True:
            time.sleep(1.0)
    except KeyboardInterrupt:
        stop_flag.set()


if __name__ == "__main__":
    main()
