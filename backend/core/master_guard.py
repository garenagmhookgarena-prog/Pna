r"""
Startup Integrity Guard สำหรับคลังสะอาด C:\MaePla_V3_Master_Clean\ (Read-Only 100%)
ตรวจ SHA-256 ของ maepla_pure_engine.py และยืนยันว่าไม่มีการสร้าง __pycache__ ลงในคลังมาสเตอร์เด็ดขาด
"""
from __future__ import annotations

import hashlib
import os
import sys
from dataclasses import dataclass
from pathlib import Path

sys.dont_write_bytecode = True
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")

MASTER_CLEAN_ROOT = Path(r"C:\MaePla_V3_Master_Clean")
MASTER_ENGINE_PATH = MASTER_CLEAN_ROOT / "02_pure_engine_v3" / "maepla_pure_engine.py"
_COCKPIT_BASE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
BUNDLED_ENGINE_PATH = _COCKPIT_BASE / "master_engine" / "maepla_pure_engine.py"
EXPECTED_ENGINE_SHA256 = "8c0d77bba01893e54b18fe7ea411ce6dd32d757ed7b1a55c272839ab634edbd3"


class MasterIntegrityError(RuntimeError):
    """โยนข้อผิดพลาดทันทีหากไฟล์แกนหลัก maepla_pure_engine.py สูญหายหรือ SHA-256 ไม่ตรง"""


@dataclass(frozen=True)
class MasterIntegrityReport:
    engine_path: str
    expected_sha256: str
    actual_sha256: str
    size_bytes: int
    ok: bool
    master_junk_count: int
    checked_clean: bool


def compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def count_master_clean_junk(root: Path = MASTER_CLEAN_ROOT) -> int:
    if not root.exists():
        return 0
    junk = 0
    for p in root.rglob("*"):
        if p.name == "__pycache__" or p.suffix.lower() in (".pyc", ".pyo", ".html"):
            junk += 1
    return junk


def verify_master_engine_integrity(
    engine_path: Path | str = MASTER_ENGINE_PATH,
    expected_sha256: str = EXPECTED_ENGINE_SHA256,
    raise_on_mismatch: bool = True,
) -> MasterIntegrityReport:
    """
    ตรวจความถูกต้องของ maepla_pure_engine.py แบบ Read-Only 100%
    """
    sys.dont_write_bytecode = True
    p = Path(engine_path)
    # หากย้ายไปติดตั้งบนเครื่องใหม่ที่ไม่มี C:\MaePla_V3_Master_Clean\ ให้ใช้ไฟล์แกนหลักที่แนบมากับโปรเจกต์โดยอัตโนมัติ (ยังคงตรวจ SHA-256 เข้มงวด 100%)
    if not p.exists() and p == MASTER_ENGINE_PATH and BUNDLED_ENGINE_PATH.exists():
        p = BUNDLED_ENGINE_PATH
    if not p.exists():
        if raise_on_mismatch:
            raise MasterIntegrityError(f"ไม่พบไฟล์แกนหลักแม่ปลา V3 ที่ {p}")
        return MasterIntegrityReport(
            engine_path=str(p),
            expected_sha256=expected_sha256.lower(),
            actual_sha256="",
            size_bytes=0,
            ok=False,
            master_junk_count=count_master_clean_junk(),
            checked_clean=False,
        )

    actual = compute_sha256(p)
    size_b = p.stat().st_size
    junk_root = MASTER_CLEAN_ROOT if MASTER_CLEAN_ROOT.exists() else p.parent
    junk_n = count_master_clean_junk(junk_root)
    ok = (actual == expected_sha256.lower())
    report = MasterIntegrityReport(
        engine_path=str(p),
        expected_sha256=expected_sha256.lower(),
        actual_sha256=actual,
        size_bytes=size_b,
        ok=ok,
        master_junk_count=junk_n,
        checked_clean=(ok and junk_n == 0),
    )
    if raise_on_mismatch and not ok:
        raise MasterIntegrityError(
            f"SHA-256 ของ {p} ไม่ตรงมาตรฐาน! คาดหวัง={expected_sha256} แต่ได้={actual}"
        )
    return report


def verify_master_clean_integrity(
    engine_path: Path | str = MASTER_ENGINE_PATH,
    expected_sha256: str = EXPECTED_ENGINE_SHA256,
    raise_on_mismatch: bool = False,
) -> dict[str, object]:
    """Wrapper คืนค่า dict สำหรับ FastAPI /api/health และ CockpitRuntimeState"""
    rep = verify_master_engine_integrity(
        engine_path=engine_path,
        expected_sha256=expected_sha256,
        raise_on_mismatch=raise_on_mismatch,
    )
    return {
        "ok": rep.ok,
        "checked_clean": rep.checked_clean,
        "engine_path": rep.engine_path,
        "expected_sha256": rep.expected_sha256,
        "actual_sha256": rep.actual_sha256,
        "size_bytes": rep.size_bytes,
        "master_junk_count": rep.master_junk_count,
    }
