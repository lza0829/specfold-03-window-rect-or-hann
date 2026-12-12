#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""甲套旁瓣复现脚本：对四档主样本逐条复现旁瓣口径并核对成对对调。

用法：
  python3 scripts/replay_sidelobe.py [--root /workspace] [--expect OK|FLIP]

默认口径由 policies/window_policy.txt 决定；--expect FLIP 时会把口径临时
拨到对面、复核四档状态确实成对对调，最后还原原口径。退出码 0 表示通过。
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

MAIN = ["lobe16_main", "lobe32_main", "lobe_left16", "lobe_right16"]
PAIR = "near_two_tone32"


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


def set_policy(mode: str) -> None:
    POLICY_FILE.parent.mkdir(parents=True, exist_ok=True)
    POLICY_FILE.write_text(mode + "\n", encoding="utf-8")


def run_case(case: str, pol: str) -> dict:
    env = dict(os.environ)
    env["SPECFOLD_ROOT"] = str(ROOT)
    env["SPECFOLD_WINDOW_POLICY"] = pol
    out = ROOT / "data" / "runs" / "replay" / f"{case}_{pol}"
    out.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [str(binary()), str(FIX / "cases" / case), str(out), str(err_cap())],
        cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=120,
    )
    ok = None
    matched = None
    summary = ""
    for ln in proc.stdout.splitlines():
        if ln.startswith("OK="):
            ok = ln.split("=", 1)[1].strip() == "1"
        elif ln.startswith("MATCHED="):
            matched = ln.split("=", 1)[1].strip() == "1"
        elif ln.startswith("SUMMARY="):
            summary = ln.split("=", 1)[1].strip()
    if ok is None:
        ok = proc.returncode == 0
    return {"case": case, "policy": pol, "ok": bool(ok), "matched": bool(matched),
            "summary": summary}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--expect", choices=["OK", "FLIP"], default="OK")
    args = ap.parse_args()

    base_pol = policy()
    base = {c: run_case(c, base_pol) for c in MAIN}
    pair = run_case(PAIR, base_pol)
    report = {"base_policy": base_pol, "base": base, "pair": pair}
    failures = []

    # 两处独立验收：全部主样本须按登记窗权复现黄金曲线（matched），
    # 且按开场口径须有恰好一对互换（各对里一过一灭由口径决定）。
    for c, r in base.items():
        if not r["matched"]:
            failures.append(f"{c} 在口径 {base_pol} 下未复现黄金曲线：{r['summary']}")
    if not pair["ok"]:
        failures.append(f"{PAIR} 未过：{pair['summary']}")

    if args.expect == "FLIP":
        other = "hann" if base_pol == "rect" else "rect"
        flipped = {c: run_case(c, other) for c in MAIN}
        report["flip_policy"] = other
        report["flip"] = flipped
        # 成对对调：16/32 互换、左/右互换
        for a, b in (("lobe16_main", "lobe32_main"), ("lobe_left16", "lobe_right16")):
            if flipped[a]["ok"] == base[a]["ok"]:
                failures.append(f"{a} 拨动口径后未与 {b} 对调")
            if flipped[b]["ok"] == base[b]["ok"]:
                failures.append(f"{b} 拨动口径后未与 {a} 对调")
        if not (flipped["lobe16_main"]["ok"] and flipped["lobe32_main"]["ok"]):
            if not any(flipped[c]["ok"] for c in ("lobe16_main", "lobe32_main")):
                failures.append("对调后 16/32 两侧全灭，未形成互换")
        # 再核近邻样本也随口径跑通
        if not run_case(PAIR, other)["ok"]:
            failures.append(f"{PAIR} 拨动口径后未过")
        # 还原原口径
        set_policy(base_pol)

    report["ok"] = not failures
    report["failures"] = failures
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
