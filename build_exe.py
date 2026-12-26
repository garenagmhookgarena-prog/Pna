# -*- coding: utf-8 -*-
"""
PyInstaller Builder (--onedir แตกไฟล์เป็นโฟลเดอร์เปิดเร็ว < 1 วินาที)
====================================================================
สร้าง dist/MaePla_V3_Trading_Cockpit/MaePla_V3_Trading_Cockpit.exe
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parent


def main() -> int:
    dist_fe = ROOT / "frontend" / "dist"
    if not (dist_fe / "index.html").exists():
        print("ERROR: frontend/dist/index.html ยังไม่มี! กรุณารัน npm run build ใน frontend/ ก่อน")
        return 1

    cmd = [
        sys.executable,
        "-B",
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--console",
        "--name",
        "MaePla_V3_Trading_Cockpit",
        "--add-data",
        f"{dist_fe};frontend/dist",
        "--add-data",
        f"{ROOT / 'config'};config",
        "--add-data",
        f"{ROOT / 'backend' / 'plugins' / 'builtin'};backend/plugins/builtin",
        "--add-data",
        f"{ROOT / 'user_plugins'};user_plugins",
        "--add-data",
        f"{ROOT / 'master_engine'};master_engine",
        "--hidden-import",
        "uvicorn.logging",
        "--hidden-import",
        "uvicorn.loops.auto",
        "--hidden-import",
        "uvicorn.protocols.http.auto",
        "--hidden-import",
        "uvicorn.protocols.websockets.auto",
        "--hidden-import",
        "uvicorn.lifespan.on",
        "--hidden-import",
        "orjson",
        "--hidden-import",
        "MetaTrader5",
        str(ROOT / "run_cockpit.py"),
    ]
    print("Running:", " ".join(cmd))
    res = subprocess.run(cmd, cwd=str(ROOT))
    if res.returncode == 0:
        exe_path = ROOT / "dist" / "MaePla_V3_Trading_Cockpit" / "MaePla_V3_Trading_Cockpit.exe"
        print("BUILD_ONEDIR_OK:", exe_path, exe_path.stat().st_size if exe_path.exists() else 0)
    return res.returncode


if __name__ == "__main__":
    raise SystemExit(main())
