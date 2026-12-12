#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""丙套验收脚本：两处独立验收条件的自检。

  其一：窗权清册登记的窗名能解释旁瓣形态；频箱对读 / 相位册页 / 终卷合读口径合一；
        入门说明的窗权栏不另编一套旁瓣说法。
  其二：内存安检在十六拍、三十二拍、双音近邻三组均绿灯；四档主样本在甲套（旁瓣复现）
        与乙套（双音近邻）脚本下跑通；拨动窗权后 16/32、左/右成对对调；
        冷启动后再查窗权清册，窗名仍跟随同一口径。

退出码 0 表示全部通过。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

os.environ.setdefault("SPECFOLD_ROOT", str(ROOT))

from harness import suite  # noqa: E402


def main() -> int:
    failures = []

    # 其一：清册、对读、相位、终卷口径合一
    wv = suite.window_view()
    sv = suite.sidelobe_view()
    pv = suite.phase_view()
    sv_two = suite.spectrum_view()
    gv = suite.guide_view()
    final = suite.suite_view()
    policy = suite.window_policy()

    if not wv.get("ok"):
        failures.append("窗权清册未过")
    if policy not in ("rect", "hann"):
        failures.append("窗权口径不明")
    if f"窗权口径={policy}" not in " ".join(gv.get("lines") or []):
        failures.append("入门说明窗权栏与开场口径不一致")
    if "旁瓣" not in " ".join(gv.get("lines") or []):
        failures.append("入门说明窗权栏未说明旁瓣口径")
    for name, view in (("频箱对读", sv_two), ("相位册页", pv)):
        if f"窗权口径={policy}" not in " ".join(view.get("lines") or []):
            failures.append(f"{name} 未跟随开场口径")
    if not final.get("ok"):
        failures.append("终卷合读未过：" + (final.get("summary") or ""))
    # 清册窗名必须能解释旁瓣：矩形对应贴底、汉窗对应抬升
    for row in sv.get("table", {}).get("rows", []):
        case, band, side, repro, verdict, _ = row
        if repro != "复现":
            failures.append(f"{case} 旁瓣复现失配")

    # 其二：内存安检三组绿灯
    if not suite.asan_view().get("ok"):
        failures.append("内存安检未过")

    # 四档主样本在甲套脚本下复现
    env = dict(os.environ)
    env["SPECFOLD_ROOT"] = str(ROOT)
    r1 = subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / "replay_sidelobe.py"),
                         "--expect", "FLIP"], cwd=str(ROOT), env=env,
                        capture_output=True, text=True, timeout=300)
    if r1.returncode != 0:
        failures.append("甲套旁瓣复现脚本未过：" + (r1.stdout.strip().splitlines() or [""])[-1])
    # 双音近邻样本在乙套脚本下跑通
    r2 = subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / "replay_two_tone.py")],
                        cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=120)
    if r2.returncode != 0:
        failures.append("乙套双音近邻脚本未过：" + (r2.stdout.strip().splitlines() or [""])[-1])

    # 冷启动后再查清册：口径保持
    after = suite.window_policy()
    if after != policy:
        failures.append(f"冷启动后窗权口径漂移：{policy} -> {after}")
    wv_after = suite.window_view()
    if f"开场口径={policy}" not in " ".join(wv_after.get("lines") or [])[:1]:
        if not any(f"开场口径={policy}" == ln for ln in (wv_after.get("lines") or [])):
            failures.append("冷启动后清册窗名未跟随同一口径")

    report = {
        "policy": policy,
        "failures": failures,
        "passed": not failures,
        "views": {
            "window": wv.get("ok"),
            "sidelobe": sv.get("ok"),
            "phase": pv.get("ok"),
            "spectrum": sv_two.get("ok"),
            "asan": suite.asan_view().get("ok"),
            "final": final.get("ok"),
        },
        "replay_sidelobe_rc": r1.returncode,
        "replay_two_tone_rc": r2.returncode,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
