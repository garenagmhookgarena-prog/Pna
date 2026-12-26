# -*- coding: utf-8 -*-
"""Plugin Auto-Discovery & Runtime Execution Registry (Built-in + user_plugins)."""
from __future__ import annotations

import dataclasses
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

from .base_plugin import BaseIndicatorPlugin

sys.dont_write_bytecode = True


@dataclasses.dataclass
class LoadedPlugin:
    plugin_id: str
    manifest: dict[str, Any]
    instance: BaseIndicatorPlugin
    source_dir: str
    is_user_plugin: bool


class PluginRegistry:
    """
    ค้นหาและโหลดปลั๊กอินอัตโนมัติจาก backend/plugins/builtin/ และ user_plugins/:
      - จัดการสถานะเปิด/ปิด (enabled), ค่าพารามิเตอร์ (params), สี/ความหนา (plot_overrides), และ slot (overlay/subpane)
      - บันทึกและโหลด layout จาก config/indicator_layout.json
    """

    def __init__(
        self,
        cockpit_root: str | Path | None = None,
        layout_path: str | Path | None = None,
    ) -> None:
        if cockpit_root is None:
            cockpit_root = Path(__file__).resolve().parents[2]
        self.cockpit_root = Path(cockpit_root)
        self.builtin_dir = self.cockpit_root / "backend" / "plugins" / "builtin"
        self.user_dir = self.cockpit_root / "user_plugins"
        self.layout_path = Path(layout_path) if layout_path else (self.cockpit_root / "config" / "indicator_layout.json")
        self.plugins: dict[str, LoadedPlugin] = {}
        self.slot_configs: dict[str, dict[str, Any]] = {}
        self.discover_and_load()

    def discover_and_load(self) -> list[str]:
        self.plugins.clear()
        loaded_ids: list[str] = []
        for scan_dir, is_user in ((self.builtin_dir, False), (self.user_dir, True)):
            if not scan_dir.exists():
                continue
            for item in sorted(scan_dir.iterdir(), key=lambda p: p.name):
                if not item.is_dir():
                    continue
                man_path = item / "manifest.json"
                py_path = item / "plugin.py"
                if not (man_path.exists() and py_path.exists()):
                    continue
                manifest = json.loads(man_path.read_text(encoding="utf-8"))
                pid = str(manifest["plugin_id"])
                mod_name = f"maepla_plugin_{pid}"
                spec = importlib.util.spec_from_file_location(mod_name, str(py_path))
                if spec is None or spec.loader is None:
                    continue
                mod = importlib.util.module_from_spec(spec)
                sys.modules[mod_name] = mod
                spec.loader.exec_module(mod)
                plugin_cls = None
                for attr_name in dir(mod):
                    obj = getattr(mod, attr_name)
                    if isinstance(obj, type) and issubclass(obj, BaseIndicatorPlugin) and obj is not BaseIndicatorPlugin:
                        plugin_cls = obj
                        break
                if plugin_cls is None:
                    continue
                inst = plugin_cls()
                self.plugins[pid] = LoadedPlugin(
                    plugin_id=pid,
                    manifest=manifest,
                    instance=inst,
                    source_dir=str(item),
                    is_user_plugin=is_user,
                )
                loaded_ids.append(pid)

        self._load_or_init_layout()
        return loaded_ids

    def _default_slot_config(self, lp: LoadedPlugin) -> dict[str, Any]:
        params = {str(p["key"]): p["default"] for p in lp.manifest.get("params", [])}
        plots_cfg = {
            str(pl["plot_id"]): {
                "color": pl.get("default_color", "#facc15"),
                "width": float(pl.get("default_width", 1.5)),
                "visible": bool(pl.get("default_visible", True)),
            }
            for pl in lp.manifest.get("plots", [])
        }
        return {
            "plugin_id": lp.plugin_id,
            "enabled": bool(lp.manifest.get("default_enabled", False)),
            "slot": str(lp.manifest.get("default_slot", "subpane")),
            "params": params,
            "plots": plots_cfg,
        }

    def _load_or_init_layout(self) -> None:
        saved: dict[str, Any] = {}
        if self.layout_path.exists():
            try:
                raw = json.loads(self.layout_path.read_text(encoding="utf-8"))
                if isinstance(raw, dict) and "slots" in raw and isinstance(raw["slots"], dict):
                    saved = raw["slots"]
                elif isinstance(raw, dict):
                    saved = raw
            except Exception:
                saved = {}

        new_cfgs: dict[str, dict[str, Any]] = {}
        for pid, lp in self.plugins.items():
            dflt = self._default_slot_config(lp)
            if pid in saved and isinstance(saved[pid], dict):
                s_item = saved[pid]
                dflt["enabled"] = bool(s_item.get("enabled", dflt["enabled"]))
                if lp.manifest.get("allow_slot_switch", False) and s_item.get("slot") in ("overlay", "subpane"):
                    dflt["slot"] = s_item["slot"]
                if isinstance(s_item.get("params"), dict):
                    dflt["params"].update(s_item["params"])
                if isinstance(s_item.get("plots"), dict):
                    for pl_id, pl_v in s_item["plots"].items():
                        if pl_id in dflt["plots"] and isinstance(pl_v, dict):
                            dflt["plots"][pl_id].update(pl_v)
            new_cfgs[pid] = dflt
        self.slot_configs = new_cfgs

    def save_layout(self) -> None:
        try:
            self.layout_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {"version": "1.0", "slots": self.slot_configs}
            self.layout_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def list_plugins(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for pid, lp in self.plugins.items():
            cfg = self.slot_configs.get(pid, self._default_slot_config(lp))
            out.append({
                "plugin_id": pid,
                "is_user_plugin": lp.is_user_plugin,
                "manifest": lp.manifest,
                "config": cfg,
            })
        return out

    def toggle_plugin(self, plugin_id: str, enabled: bool) -> dict[str, Any]:
        if plugin_id not in self.plugins:
            raise KeyError(f"ไม่พบปลั๊กอิน: {plugin_id}")
        self.slot_configs[plugin_id]["enabled"] = bool(enabled)
        self.save_layout()
        return self.slot_configs[plugin_id]

    def update_plugin_config(
        self,
        plugin_id: str,
        params: dict[str, Any] | None = None,
        plots: dict[str, dict[str, Any]] | None = None,
        slot: str | None = None,
        enabled: bool | None = None,
    ) -> dict[str, Any]:
        if plugin_id not in self.plugins:
            raise KeyError(f"ไม่พบปลั๊กอิน: {plugin_id}")
        lp = self.plugins[plugin_id]
        cfg = self.slot_configs[plugin_id]
        if enabled is not None:
            cfg["enabled"] = bool(enabled)
        if slot is not None and slot in ("overlay", "subpane") and lp.manifest.get("allow_slot_switch", False):
            cfg["slot"] = slot
        if params:
            cfg["params"].update(params)
        if plots:
            for pl_id, pl_v in plots.items():
                if pl_id in cfg["plots"] and isinstance(pl_v, dict):
                    cfg["plots"][pl_id].update(pl_v)
        self.save_layout()
        return cfg

    def compute_active_outputs(
        self,
        bars_map: dict[str, dict[str, np.ndarray]],
        view_tf: str,
        as_of_close_ts: int,
        include_disabled_meta: bool = False,
    ) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        for pid, lp in self.plugins.items():
            cfg = self.slot_configs.get(pid, self._default_slot_config(lp))
            if not cfg.get("enabled", False):
                if include_disabled_meta:
                    results.append({
                        "plugin_id": pid,
                        "display_name_th": lp.manifest.get("display_name_th", pid),
                        "enabled": False,
                        "slot": cfg.get("slot", "subpane"),
                        "plots": [],
                        "series": {},
                    })
                continue

            raw_series = lp.instance.compute(bars_map, view_tf, int(as_of_close_ts), dict(cfg.get("params", {})))
            plots_meta = []
            for pl in lp.manifest.get("plots", []):
                pl_id = str(pl["plot_id"])
                ov = cfg.get("plots", {}).get(pl_id, {})
                plots_meta.append({
                    "plot_id": pl_id,
                    "label_th": pl.get("label_th", pl_id),
                    "style": pl.get("style", "line"),
                    "color": ov.get("color", pl.get("default_color", "#facc15")),
                    "width": float(ov.get("width", pl.get("default_width", 1.5))),
                    "visible": bool(ov.get("visible", pl.get("default_visible", True))),
                })
            results.append({
                "plugin_id": pid,
                "display_name_th": lp.manifest.get("display_name_th", pid),
                "enabled": True,
                "slot": cfg.get("slot", lp.manifest.get("default_slot", "subpane")),
                "params": cfg.get("params", {}),
                "plots": plots_meta,
                "series": raw_series,
            })
        return results
