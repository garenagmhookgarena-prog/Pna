# -*- coding: utf-8 -*-
"""
orjson WebSocket Hub (Delta Push 40-50ms + 10-TF Switch + Self-Healing Health)
=============================================================================
"""
from __future__ import annotations

import asyncio
import sys
from typing import Any

import orjson
from fastapi import WebSocket

sys.dont_write_bytecode = True


class CockpitWsHub:
    def __init__(self) -> None:
        self.clients: dict[WebSocket, str] = {}  # ws -> active_view_tf
        self._lock = asyncio.Lock()

    async def connect(self, ws: WebSocket, default_tf: str = "M5") -> None:
        await ws.accept()
        async with self._lock:
            self.clients[ws] = default_tf

    async def disconnect(self, ws: WebSocket) -> None:
        async with self._lock:
            self.clients.pop(ws, None)

    async def set_client_tf(self, ws: WebSocket, tf: str) -> None:
        async with self._lock:
            if ws in self.clients:
                self.clients[ws] = tf

    def get_active_view_tfs(self) -> set[str]:
        return set(self.clients.values()) or {"M5"}

    async def send_json_fast(self, ws: WebSocket, payload: dict[str, Any]) -> bool:
        try:
            raw = orjson.dumps(payload, option=orjson.OPT_SERIALIZE_NUMPY).decode("utf-8")
            await ws.send_text(raw)
            return True
        except Exception:
            await self.disconnect(ws)
            return False

    async def broadcast_by_tf(self, build_payload_fn: Any) -> None:
        async with self._lock:
            items = list(self.clients.items())
        if not items:
            return
        cache: dict[str, str] = {}
        dead: list[WebSocket] = []
        for ws, tf in items:
            if tf not in cache:
                payload = build_payload_fn(tf)
                if payload is None:
                    continue
                cache[tf] = orjson.dumps(payload, option=orjson.OPT_SERIALIZE_NUMPY).decode("utf-8")
            try:
                await ws.send_text(cache[tf])
            except Exception:
                dead.append(ws)
        for ws in dead:
            await self.disconnect(ws)

    async def broadcast_all(self, payload: dict[str, Any]) -> None:
        async with self._lock:
            clients = list(self.clients.keys())
        if not clients:
            return
        raw = orjson.dumps(payload, option=orjson.OPT_SERIALIZE_NUMPY).decode("utf-8")
        dead: list[WebSocket] = []
        for ws in clients:
            try:
                await ws.send_text(raw)
            except Exception:
                dead.append(ws)
        for ws in dead:
            await self.disconnect(ws)
