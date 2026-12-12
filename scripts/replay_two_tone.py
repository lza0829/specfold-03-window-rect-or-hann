#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""乙套双音近邻脚本：对双音近邻样本按当前窗权口径跑通，并核对近邻双峰。

与甲套脚本相互独立：甲套只碰单音四档主样本，乙套只碰双音近邻样本。
退出码 0 表示吻合。
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "data" / "fixtures"
BUILD = ROOT / "build"
POLICY_FILE = ROOT / "policies" / "window_policy.txt"
PAIR = "near_two_tone32"
MAIN = ["lobe16_main", "lobe32_main", "lobe_left16", "lobe_right16"]


def binary() -> Path:
    for cand in (BUILD / "normal" / "fft_solve", BUILD / "fft_solve"):
        if cand.exists():
            return cand
    raise SystemExit("折演算子未编译，请先运行 scripts/build_solver.sh")


def err_cap() -> float:
    return float((FIX / "err_cap.txt").read_text(encoding="utf-8").strip() or "1e-6")


def policy() -> str:
    val = POLICY_FILE.read_text(encoding="utf-8").strip() if POLICY_FILE.exists() else ""
    return val if val in ("rect", "hann") else "rect"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(ROOT))
    args = ap.parse_args()

    pol = policy()
    env = dict(os.environ)
    env["SPECFOLD_ROOT"] = str(ROOT)
    env["SPECFOLD_WINDOW_POLICY"] = pol
    out = ROOT / "data" / "runs" / "replay" / f"{PAIR}_{pol}"
    out.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [str(binary()), str(FIX / "cases" / PAIR), str(out), str(err_cap())],
        cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=120,
    )
    ok = False
    summary = ""
    ratio = None
    for ln in proc.stdout.splitlines():
        if ln.startswith("OK="):
            ok = ln.split("=", 1)[1].strip() == "1"
        elif ln.startswith("SUMMARY="):
            summary = ln.split("=", 1)[1].strip()
        elif ln.startswith("LINE=相邻幅值比="):
            ratio = float(ln.split("=", 2)[2])
    failures = []
    if not ok:
        failures.append("双音近邻样本未过：" + summary)
    if ratio is None or ratio < 0.45:
        failures.append(f"近邻相邻幅值比不足：{ratio}")

    # 四档主样本也须在本套脚本下跑通吻合（复现登记窗权的黄金曲线）
    main_rows = []
    for name in MAIN:
        env2 = dict(env)
        out2 = ROOT / "data" / "runs" / "replay" / f"{name}_{pol}_two"
        out2.mkdir(parents=True, exist_ok=True)
        proc2 = subprocess.run(
            [str(binary()), str(FIX / "cases" / name), str(out2), str(err_cap())],
            cwd=str(ROOT), env=env2, capture_output=True, text=True, timeout=120,
        )
        matched = None
        for ln in proc2.stdout.splitlines():
            if ln.startswith("MATCHED="):
                matched = ln.split("=", 1)[1].strip() == "1"
        ok2 = bool(matched) if matched is not None else proc2.returncode == 0
        main_rows.append({"case": name, "matched": ok2})
        if not ok2:
            failures.append(f"{name} 在乙套脚本下未复现黄金曲线")
    report = {
        "policy": pol,
        "case": PAIR,
        "ok": ok,
        "summary": summary,
        "adjacent_ratio": ratio,
        "main_samples": main_rows,
        "failures": failures,
        "passed": not failures,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
