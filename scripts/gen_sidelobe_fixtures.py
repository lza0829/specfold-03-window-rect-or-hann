# -*- coding: utf-8 -*-
"""生成旁瓣口径样条：四档主样本、双音近邻样本，以及旁瓣台账与密封表。

只写本套新增文件，不改动既有样条（既有样条沿用原始比对规矩）。
四档主样本各带两本黄金旁瓣台账（rect / hann），供旁瓣黄金对读钩按窗权口径取用。
"""
from __future__ import annotations

import cmath
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "data" / "fixtures"

sys.path.insert(0, str(ROOT / "scripts"))
from gen_fixtures import fft_forward, scale  # noqa: E402


def windowed(x: list[complex], mode: str) -> list[complex]:
    n = len(x)
    if mode in ("rect", "none"):
        return x[:]
    out = []
    for i, c in enumerate(x):
        if mode == "hann":
            w = 0.5 * (1.0 - math.cos(2 * math.pi * i / (n - 1)))
        elif mode == "hamming":
            w = 0.54 - 0.46 * math.cos(2 * math.pi * i / (n - 1))
        else:
            raise ValueError(mode)
        out.append(c * w)
    return out


def spectrum(x: list[complex], mode: str) -> list[complex]:
    return scale(fft_forward(windowed(x, mode)), "ones_over_n")


def tone(n: int, k: float, amp: float = 1.0) -> list[complex]:
    return [amp * cmath.exp(2j * math.pi * k * i / n) for i in range(n)]


def write_columns(path: Path, values: list[float]) -> None:
    path.write_text("".join(f"{v:.12f}\n" for v in values), encoding="utf-8")


def write_case(name: str, signal: list[complex], meta: dict) -> None:
    case_dir = FIX / "cases" / name
    case_dir.mkdir(parents=True, exist_ok=True)
    (case_dir / "signal.txt").write_text(
        "".join(f"{c.real:.12f} {c.imag:.12f}\n" for c in signal), encoding="utf-8"
    )
    lines = [
        f"n {meta['n']}",
        f"window {meta['window']}",
        f"scale {meta['scale']}",
        f"mid_event {meta.get('mid_event', 'none')}",
        f"dual_lock {meta.get('dual_lock', 'a')}",
        f"reject_non_pow2 {1 if meta.get('reject_non_pow2', True) else 0}",
        f"band {meta['band']}",
        f"side {meta.get('side', 'left')}",
    ]
    (case_dir / "meta.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (case_dir / "label.txt").write_text(meta["label"] + "\n", encoding="utf-8")

    # 本样条自身的窗权黄金（与 meta.window 一致，供登记与常规对读）
    own = spectrum(signal, meta["window"])
    write_columns(case_dir / "golden_mag.txt", [abs(c) for c in own])
    write_columns(case_dir / "golden_phase.txt", [cmath.phase(c) for c in own])

    if meta["band"] == "rect" or meta["band"] == "hann":
        # 两本互斥的旁瓣台账，旁瓣黄金对读钩按当前窗权口径择一
        for win in ("rect", "hann"):
            sp = spectrum(signal, win)
            write_columns(case_dir / f"golden_mag_{win}.txt", [abs(c) for c in sp])
            write_columns(case_dir / f"golden_phase_{win}.txt", [cmath.phase(c) for c in sp])


def main() -> None:
    # 四档主样本：16 拍贴底、32 拍抬升、左侧考核贴底、右侧考核抬升。
    # 拨动窗权口径后，16 与 32、左与右的过关状态各自对调。
    write_case(
        "lobe16_main",
        tone(16, 3),
        {"n": 16, "window": "rect", "scale": "ones_over_n", "band": "rect",
         "side": "left", "label": "十六拍单音·旁瓣贴底"},
    )
    write_case(
        "lobe32_main",
        tone(32, 5),
        {"n": 32, "window": "hann", "scale": "ones_over_n", "band": "hann",
         "side": "left", "label": "三十二拍单音·旁瓣抬升"},
    )
    write_case(
        "lobe_left16",
        tone(16, 4),
        {"n": 16, "window": "rect", "scale": "ones_over_n", "band": "rect",
         "side": "left", "label": "考核旁瓣在主峰左侧·贴底"},
    )
    write_case(
        "lobe_right16",
        tone(16, 4),
        {"n": 16, "window": "hann", "scale": "ones_over_n", "band": "hann",
         "side": "right", "label": "考核旁瓣在主峰右侧·抬升"},
    )
    write_case(
        "near_two_tone32",
        [tone(32, 3)[i] + 0.8 * tone(32, 4)[i] for i in range(32)],
        {"n": 32, "window": "rect", "scale": "ones_over_n", "band": "pair",
         "side": "left", "label": "双音近邻频箱"},
    )

    # 旁瓣台账：矩形帽 / 汉窗帽 / 近邻抬升阈 / 黄金吻合容差
    (FIX / "sidelobe_ledger.txt").write_text(
        "rect_cap 0.05\n"
        "hann_cap 0.6\n"
        "pair_ratio 0.45\n"
        "match_tol 0.000001\n",
        encoding="utf-8",
    )
    # 邻槽窗名密封表：双槽互证页据此核对邻槽窗权条目未被本路会话篡改
    (FIX / "window_seal.txt").write_text(
        "dual_slot16 rect\n"
        "dual_slot16_b rect\n"
        "lobe16_main rect\n"
        "lobe32_main hann\n"
        "lobe_left16 rect\n"
        "lobe_right16 hann\n"
        "near_two_tone32 rect\n",
        encoding="utf-8",
    )

    # 目录：追加新样条，保持既有条目顺序与内容
    catalog_path = FIX / "catalog.txt"
    names = [ln.strip() for ln in catalog_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    for name in ("lobe16_main", "lobe32_main", "lobe_left16", "lobe_right16", "near_two_tone32"):
        if name not in names:
            names.append(name)
    catalog_path.write_text("\n".join(names) + "\n", encoding="utf-8")

    # 窗权口径落盘：默认矩形（既有样条一直跑矩形窗）
    pol = ROOT / "policies" / "window_policy.txt"
    pol.parent.mkdir(parents=True, exist_ok=True)
    if not pol.exists():
        pol.write_text("rect\n", encoding="utf-8")

    print("wrote sidelobe fixtures")


if __name__ == "__main__":
    main()
