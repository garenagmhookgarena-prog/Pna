r"""
ตัวดึงสเปกสัญลักษณ์สดจาก MT5 (tick_value, tick_size, volume_step, volume_min, volume_max, stops_level, spread)
พร้อมค่า Fallback ที่ปลอดภัยสำหรับโหมด SIM / Offline Cache (XAUUSDm มาตรฐาน Exness)
"""
from __future__ import annotations

import sys
from typing import Any

from backend.core.models_dto import SymbolSpecsDTO

sys.dont_write_bytecode = True


def default_xauusd_specs(symbol: str = "XAUUSDm", bid: float = 3638.64, spread_usd: float = 0.16) -> SymbolSpecsDTO:
    ask = round(bid + spread_usd, 2)
    return SymbolSpecsDTO(
        symbol=symbol,
        digits=2,
        point=0.01,
        tick_size=0.01,
        tick_value=1.0,
        contract_size=100.0,
        volume_min=0.01,
        volume_max=100.0,
        volume_step=0.01,
        stops_level_pts=0,
        stops_level_usd=0.10,
        bid=round(bid, 2),
        ask=ask,
        spread_usd=round(spread_usd, 2),
        spread_maepla_pts=int(round(spread_usd * 100.0)),
        is_live_mt5=False,
    )


def fetch_symbol_specs_from_mt5(mt5_mod: Any, symbol: str) -> SymbolSpecsDTO | None:
    """อ่านสเปกสัญลักษณ์สดจาก MT5 (ต้องเรียกภายใน MT5GatewayWorker Single-Thread เท่านั้น!)"""
    if mt5_mod is None:
        return None
    info = mt5_mod.symbol_info(symbol)
    if info is None:
        mt5_mod.symbol_select(symbol, True)
        info = mt5_mod.symbol_info(symbol)
    if info is None:
        return None
    tick = mt5_mod.symbol_info_tick(symbol)
    digits = int(getattr(info, "digits", 2) or 2)
    point = float(getattr(info, "point", 0.01) or 0.01)
    tick_size = float(getattr(info, "trade_tick_size", point) or point)
    tick_value = float(getattr(info, "trade_tick_value", 1.0) or 1.0)
    contract_size = float(getattr(info, "trade_contract_size", 100.0) or 100.0)
    vol_min = float(getattr(info, "volume_min", 0.01) or 0.01)
    vol_max = float(getattr(info, "volume_max", 100.0) or 100.0)
    vol_step = float(getattr(info, "volume_step", 0.01) or 0.01)
    stops_lvl = int(getattr(info, "trade_stops_level", 0) or 0)
    stops_usd = max(stops_lvl * point, 0.10)

    bid = float(getattr(tick, "bid", getattr(info, "bid", 0.0)) or 0.0)
    ask = float(getattr(tick, "ask", getattr(info, "ask", 0.0)) or 0.0)
    spread_usd = max(0.0, ask - bid)
    return SymbolSpecsDTO(
        symbol=str(info.name),
        digits=digits,
        point=point,
        tick_size=tick_size,
        tick_value=tick_value,
        contract_size=contract_size,
        volume_min=vol_min,
        volume_max=vol_max,
        volume_step=vol_step,
        stops_level_pts=stops_lvl,
        stops_level_usd=round(stops_usd, digits),
        bid=round(bid, digits),
        ask=round(ask, digits),
        spread_usd=round(spread_usd, digits),
        spread_maepla_pts=int(round(spread_usd * 100.0)),
        is_live_mt5=True,
    )
