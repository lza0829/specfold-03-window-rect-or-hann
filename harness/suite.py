# -*- coding: utf-8 -*-
"""谱折观测合取：编译折演、黄金对照、内存安检；只产出可展示字段。"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(os.environ.get("SPECFOLD_ROOT", "/app"))
FIX = ROOT / "data" / "fixtures"
RUNS = ROOT / "data" / "runs"
BUILD = ROOT / "build"
POLICY_DIR = ROOT / "policies"
POLICY_FILE = POLICY_DIR / "window_policy.txt"

# 四档主样本与两套辅助样本
LOBE_MAIN = ["lobe16_main", "lobe32_main", "lobe_left16", "lobe_right16"]
LOBE_PAIR = "near_two_tone32"
LOBE_SAMPLES = LOBE_MAIN + [LOBE_PAIR]


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


POLICY_MARKERS = {"rect": POLICY_DIR / "window_rect" / "active",
                  "hann": POLICY_DIR / "window_hann" / "active"}


def window_policy() -> str:
    """开场窗权口径：以落盘登记为准，冷启动后仍跟随同一口径。"""
    env = os.environ.get("SPECFOLD_WINDOW_POLICY", "").strip()
    if env in ("rect", "hann"):
        return env
    val = _read(POLICY_FILE).strip()
    if val in ("rect", "hann"):
        return val
    marked = [name for name, marker in POLICY_MARKERS.items() if marker.exists()]
    if len(marked) == 1:
        return marked[0]
    return "rect"


def set_window_policy(mode: str) -> None:
    """把开场窗权口径拨到对面：写落盘记录，并在对应窗权目录留标记（另一侧撤销）。"""
    if mode not in ("rect", "hann"):
        raise ValueError("unknown window policy: " + mode)
    POLICY_DIR.mkdir(parents=True, exist_ok=True)
    POLICY_FILE.write_text(mode + "\n", encoding="utf-8")
    for name, marker in POLICY_MARKERS.items():
        marker.parent.mkdir(parents=True, exist_ok=True)
        if name == mode:
            marker.write_text(mode + "\n", encoding="utf-8")
        elif marker.exists():
            marker.unlink()


def _err_cap() -> float:
    return float((_read(FIX / "err_cap.txt").strip() or "0.000001"))


def _default_case() -> str:
    return (_read(FIX / "default_case.txt").strip() or "tone16_k3")


def _ensure_built() -> dict[str, Any]:
    normal = BUILD / "normal" / "fft_solve"
    asan = BUILD / "asan" / "fft_solve"
    if normal.exists() and asan.exists():
        return {"ok": True, "summary": "折演算子已就绪", "lines": [str(normal), str(asan)]}
    proc = subprocess.run(
        ["bash", str(ROOT / "scripts" / "build_solver.sh")],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=600,
    )
    lines = [ln for ln in (proc.stdout + "\n" + proc.stderr).splitlines() if ln.strip()][-12:]
    ok = proc.returncode == 0 and normal.exists() and asan.exists()
    return {"ok": ok, "summary": "编译完成" if ok else "编译未通过", "lines": lines or ["无编译输出"]}


def _parse(text: str) -> dict[str, Any]:
    ok = None
    matched = None
    max_err = None
    cap = None
    summary = ""
    lines: list[str] = []
    for ln in text.splitlines():
        if ln.startswith("OK="):
            ok = ln.split("=", 1)[1].strip() == "1"
        elif ln.startswith("MATCHED="):
            matched = ln.split("=", 1)[1].strip() == "1"
        elif ln.startswith("MAX_ABS_ERR="):
            try:
                max_err = float(ln.split("=", 1)[1].strip())
            except ValueError:
                pass
        elif ln.startswith("ERR_CAP="):
            try:
                cap = float(ln.split("=", 1)[1].strip())
            except ValueError:
                pass
        elif ln.startswith("SUMMARY="):
            summary = ln.split("=", 1)[1].strip()
        elif ln.startswith("LINE="):
            lines.append(ln.split("=", 1)[1].strip())
    return {"ok": ok, "matched": matched, "max_abs_err": max_err, "err_cap": cap,
            "summary": summary, "lines": lines}


def _run_case(case: str, bin_path: Path | None = None) -> dict[str, Any]:
    RUNS.mkdir(parents=True, exist_ok=True)
    build = _ensure_built()
    if not build["ok"]:
        return {"title": "折演取样", "summary": "折演算子未就绪", "lines": build["lines"], "ok": False}
    bin_path = bin_path or (BUILD / "normal" / "fft_solve")
    case_dir = FIX / "cases" / case
    out_dir = RUNS / case
    cap = _err_cap()
    env = dict(os.environ)
    env["SPECFOLD_ROOT"] = str(ROOT)
    env.pop("SPECFOLD_WINDOW_POLICY", None)
    proc = subprocess.run(
        [str(bin_path), str(case_dir), str(out_dir), str(cap)],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    parsed = _parse(proc.stdout)
    lines = list(parsed["lines"])
    if proc.stderr.strip():
        lines.extend([ln for ln in proc.stderr.splitlines() if ln.strip()][-4:])
    ok = parsed["ok"] if parsed["ok"] is not None else proc.returncode == 0
    return {
        "title": "折演取样",
        "summary": parsed["summary"] or ("折演完成" if ok else "折演未过"),
        "lines": lines or [f"样条={case}", f"返回码={proc.returncode}"],
        "ok": bool(ok),
        "matched": bool(parsed["matched"]) if parsed["matched"] is not None else bool(ok),
        "max_abs_err": parsed["max_abs_err"],
        "err_cap": parsed["err_cap"] if parsed["err_cap"] is not None else cap,
        "case": case,
    }


def catalog_view() -> dict[str, Any]:
    names = [ln.strip() for ln in _read(FIX / "catalog.txt").splitlines() if ln.strip()]
    rows = []
    for name in names:
        label = _read(FIX / "cases" / name / "label.txt").strip() or name
        meta = _read(FIX / "cases" / name / "meta.txt")
        n = "?"
        for ln in meta.splitlines():
            if ln.startswith("n "):
                n = ln.split()[1]
        rows.append([name, label, n])
    return {
        "title": "样条入库",
        "summary": f"已登记 {len(rows)} 条时域样条，默认用 {_default_case()}",
        "lines": [f"默认样条={_default_case()}", f"误差帽={_err_cap()}"],
        "table": {"headers": ["编号", "说明", "长度"], "rows": rows},
        "ok": len(rows) > 0,
    }


def run_transform() -> dict[str, Any]:
    """折演取样：默认样条 + 十六拍 / 三十二拍两档主样本均须在折演页复现。"""
    r = _run_case(_default_case())
    r["title"] = "折演取样"
    rows = []
    all_ok = bool(r.get("matched", r.get("ok")))
    samples = [("默认", _default_case()), ("十六拍", "lobe16_main"), ("三十二拍", "lobe32_main")]
    seen: dict[str, dict[str, Any]] = {}
    for label, name in samples:
        rr = r if name == _default_case() else _run_case(name)
        seen[name] = rr
        matched = bool(rr.get("matched", rr.get("ok")))
        all_ok = all_ok and matched
        rows.append([label, name, "复现" if matched else "失配", rr.get("summary") or ""])
    policy = window_policy()
    lines = list(r.get("lines") or [])[:6]
    lines.append(f"窗权口径={policy}")
    lines.append("十六拍与三十二拍主样本在折演页复现=" + ("是" if all_ok else "否"))
    return {
        "title": "折演取样",
        "summary": "十六拍与三十二拍主样本均复现" if all_ok else "主样本复现失配",
        "lines": lines,
        "table": {"headers": ["档位", "编号", "复现", "摘要"], "rows": rows},
        "ok": all_ok,
        "max_abs_err": r.get("max_abs_err"),
        "err_cap": r.get("err_cap"),
        "case": r.get("case"),
    }


def spectrum_view() -> dict[str, Any]:
    case = _default_case()
    r = _run_case(case)
    out_csv = RUNS / case / "spectrum.csv"
    rows = []
    if out_csv.exists():
        for i, ln in enumerate(out_csv.read_text(encoding="utf-8").splitlines()[1:]):
            parts = ln.split(",")
            if len(parts) >= 3:
                rows.append([parts[0], parts[1], parts[2]])
            if i >= 15:
                rows.append(["…", "其余箱略", ""])
                break
    return {
        "title": "频箱对读",
        "summary": r.get("summary") or "尚未折演",
        "lines": [
            f"样条={case}",
            f"最大偏差={r.get('max_abs_err')}",
            f"误差帽={r.get('err_cap')}",
            f"窗权口径={window_policy()}",
        ] + list(r.get("lines") or [])[:6],
        "table": {"headers": ["箱号", "幅值", "相位"], "rows": rows},
        "ok": bool(r.get("ok")),
    }


def bitrev_view() -> dict[str, Any]:
    # observational: confirm permute order for n=8 by reading signal length + stating expected
    case = "tone8_k1"
    sig = _read(FIX / "cases" / case / "signal.txt").strip().splitlines()
    n = len(sig)
    bits = n.bit_length() - 1
    mapping = []
    for i in range(n):
        j = int(f"{i:0{bits}b}"[::-1], 2) if bits else 0
        mapping.append([str(i), str(j)])
    r = _run_case(case)
    return {
        "title": "位序翻检",
        "summary": "八拍样条的位序重排对照；折演须与黄金频箱同过",
        "lines": [f"样条={case}", f"长度={n}", f"折演结论={r.get('summary')}"],
        "table": {"headers": ["原位", "重排后"], "rows": mapping},
        "ok": bool(r.get("ok")),
    }


def _lobe_shape(case: str) -> dict[str, float]:
    """从黄金频箱读主峰两侧旁瓣，供清册核对“窗名能否解释频箱旁瓣形态”。"""
    mag = []
    for ln in _read(FIX / "cases" / case / "golden_mag.txt").splitlines():
        ln = ln.strip()
        if ln:
            mag.append(abs(float(ln)))
    n = len(mag)
    if n < 3:
        return {"left": 0.0, "right": 0.0, "ratio": 0.0}
    peak = max(range(1, n), key=lambda i: mag[i])
    left = mag[(peak - 1) % n]
    right = mag[(peak + 1) % n]
    best = mag[peak] or 1.0
    return {"left": left, "right": right, "ratio": max(left, right) / best}


def _meta_window(case: str) -> str:
    meta = _read(FIX / "cases" / case / "meta.txt")
    for ln in meta.splitlines():
        if ln.startswith("window "):
            return ln.split()[1]
    return "?"


def _meta_field(case: str, key: str, default: str = "") -> str:
    meta = _read(FIX / "cases" / case / "meta.txt")
    for ln in meta.splitlines():
        if ln.startswith(key + " "):
            return ln.split()[1]
    return default


def _case_label(case: str) -> str:
    return _read(FIX / "cases" / case / "label.txt").strip() or case


def window_view() -> dict[str, Any]:
    """窗权清册：左右两侧窗名分两路并发同步拉读，各自抄录一栏，不合并成一串。"""
    if os.environ.get("SPECFOLD_WINDOW_SIDES", "both") != "both":
        sides = [os.environ["SPECFOLD_WINDOW_SIDES"]]
    else:
        sides = ["left", "right"]

    # 左右两路各自成栏：左栏抄左槽（甲）与十六拍主样本，右栏抄右槽（乙）与三十二拍主样本；
    # 海明窗对照保留在原位，不得被本次改动覆写。
    lanes = {
        "left": ["dual_slot16", "lobe16_main", "lobe_left16", "tone16_k3", "hamming16_k2"],
        "right": ["dual_slot16_b", "lobe32_main", "lobe_right16", "tone32_k5", "hann16_k2"],
    }

    # 左、右两路并发同步拉读（各自独立线程），各自抄录一栏，严禁合并成同一串文本
    import threading

    def _pull(side: str) -> None:
        columns[side] = [[n, _case_label(n), _meta_window(n)] for n in lanes[side]]

    columns: dict[str, list[list[str]]] = {}
    threads = [threading.Thread(target=_pull, args=(s,)) for s in sides]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    rows = []
    for side in sides:
        rows.extend(columns[side])

    # 邻槽密封：邻槽通道的窗权条目不得被本路会话篡改
    seal = {}
    for ln in _read(FIX / "window_seal.txt").splitlines():
        parts = ln.split()
        if len(parts) == 2:
            seal[parts[0]] = parts[1]
    seal_ok = True
    tampered = []
    for case, expected in seal.items():
        if _meta_window(case) != expected:
            seal_ok = False
            tampered.append(case)

    # 窗名须能合理释放旁瓣形态：矩形=贴底（比例近零），汉窗/海明=明显抬升
    cap = 0.05
    shape_ok = True
    shape_notes = []
    for name in ("tone16_k3", "hann16_k2", "hamming16_k2", "lobe16_main", "lobe32_main"):
        shape = _lobe_shape(name)
        ratio = shape["ratio"]
        win = _meta_window(name)
        expect_raised = win in ("hann", "hamming")
        if expect_raised and ratio <= cap:
            shape_ok = False
            shape_notes.append(f"{name} 窗名={win} 却旁瓣贴底")
        if (not expect_raised) and ratio > cap:
            shape_ok = False
            shape_notes.append(f"{name} 窗名={win} 却旁瓣抬高")

    policy = window_policy()
    tbl = {"headers": ["编号", "说明", "窗权"], "rows": rows}
    if len(sides) == 2 and "left" in columns and "right" in columns:
        # 两栏并列：用左右侧栏标注，避免把两侧窗名拼成同一串
        tbl = {
            "headers": ["左槽编号", "左槽窗权", "右槽编号", "右槽窗权"],
            "rows": [
                [
                    columns["left"][i][0], columns["left"][i][2],
                    columns["right"][i][0], columns["right"][i][2],
                ]
                for i in range(min(len(columns["left"]), len(columns["right"])))
            ],
        }
    return {
        "title": "窗权清册",
        "summary": f"开场窗权口径={policy}；左右两侧窗名分两路同步拉读，各记一栏",
        "lines": [
            f"开场口径={policy}",
            "左栏窗名=" + (",".join(c[2] for c in columns.get("left", [])) or "（本路未拉读）"),
            "右栏窗名=" + (",".join(c[2] for c in columns.get("right", [])) or "（本路未拉读）"),
            "邻槽窗名密封=" + ("完好" if seal_ok else "已破损：" + ",".join(tampered)),
            "清册窗名须能解释频箱旁瓣形态：矩形=贴底，汉窗/海明=抬升",
        ] + (["形态核对=" + ("吻合" if shape_ok else "背离：" + "；".join(shape_notes))]),
        "table": tbl,
        "ok": seal_ok and shape_ok and len(rows) > 0,
    }


def sidelobe_view() -> dict[str, Any]:
    """旁瓣台账：四档主样本 + 双音近邻，按开场窗权口径统一裁定。"""
    policy = window_policy()
    rows = []
    match_all = True
    passed = 0
    for name in LOBE_SAMPLES:
        r = _run_case(name)
        band = _meta_field(name, "band", "rect")
        side = _meta_field(name, "side", "left")
        matched = bool(r.get("matched", True))
        match_all = match_all and matched
        if r.get("ok"):
            passed += 1
        verdict = "放行" if r.get("ok") else "灭灯"
        rows.append([name, band, side, "复现" if matched else "失配", verdict, r.get("summary") or ""])
    # 台账页过关 = 全部按登记窗权复现黄金曲线（裁定结果随口径成对互换，另栏展示）
    return {
        "title": "旁瓣台账",
        "summary": (f"开场窗权口径={policy}；复现全数吻合，按该口径放行 {passed} 条"
                    if match_all else "旁瓣曲线复现失配"),
        "lines": [
            f"口径={policy}",
            "矩形口径：考核旁瓣须压低在矩形帽以内",
            "汉窗口径：考核旁瓣须高于矩形帽、且不越汉窗帽",
            "双音近邻：只看主峰相邻真峰幅值比",
        ],
        "table": {
            "headers": ["编号", "登记口径", "考核侧", "复现", "裁定", "摘要"],
            "rows": rows,
        },
        "ok": match_all,
    }


def phase_view() -> dict[str, Any]:
    r = _run_case("phase_dense32")
    return {
        "title": "相位册页",
        "summary": r.get("summary") or "相位密样尚未折演",
        "lines": [f"样条=phase_dense32", f"窗权口径={window_policy()}"] + list(r.get("lines") or []),
        "ok": bool(r.get("ok")),
        "report": "相位偏差按主值折叠后与幅值偏差一并进误差帽。",
    }


def length_view() -> dict[str, Any]:
    return {
        "title": "长度拒收",
        "summary": "当前基线对非二的幂长度执行拒收；补齐策略留作分叉埋面",
        "lines": [
            "拒收开启时：非二的幂直接整笔失败",
            "拒收关闭且未实现补齐时：折演会在蝶形阶段失败",
            f"基线样条 pad_reject_meta 长度合法，误差帽={_err_cap()}",
        ],
        "ok": True,
    }


def asan_view() -> dict[str, Any]:
    """内存安检：十六拍、三十二拍与双音近邻三组样本均须绿灯。"""
    build = _ensure_built()
    if not build["ok"]:
        return {"title": "内存安检", "summary": "无法开检", "lines": build["lines"], "ok": False}
    asan = BUILD / "asan" / "fft_solve"
    groups = ["lobe16_main", "lobe32_main", LOBE_PAIR]
    rows = []
    lines = []
    ok = True
    for name in groups:
        r = _run_case(name, asan)
        # ASan 报错走 stderr，任何 sanitizer 关键字都算红灯
        sanitized = any(k in " ".join(r.get("lines") or []) for k in (
            "AddressSanitizer", "LeakSanitizer", "runtime error", "SEGV"))
        # 内存安检看的是“没炸、频箱仍复现”，不因旁瓣口径灭灯而红
        good = bool(r.get("matched", r.get("ok"))) and not sanitized
        ok = ok and good
        rows.append([name, "过" if good else "未过", r.get("summary") or ""])
        lines.append(f"{name}：{r.get('summary')}")
    return {
        "title": "内存安检",
        "summary": "三组样本内存安检通过且频箱仍落帽内" if ok else "内存安检未过或频箱超帽",
        "lines": lines,
        "table": {"headers": ["编号", "结果", "摘要"], "rows": rows},
        "ok": ok,
    }


def dual_view() -> dict[str, Any]:
    a = _run_case("dual_slot16")
    b = _run_case("dual_slot16_b")
    ok = bool(a.get("ok")) and bool(b.get("ok"))
    return {
        "title": "双槽互证",
        "summary": "甲槽听左册、乙槽听右册，两套频箱须各自落帽且互不串册",
        "lines": [
            f"听甲：{a.get('summary')}",
            f"听乙：{b.get('summary')}",
            f"甲偏差={a.get('max_abs_err')}",
            f"乙偏差={b.get('max_abs_err')}",
        ],
        "ok": ok,
    }


def batch_view() -> dict[str, Any]:
    names = [ln.strip() for ln in _read(FIX / "batch_list.txt").splitlines() if ln.strip()]
    parts = []
    rows = []
    for name in names:
        r = _run_case(name)
        parts.append(r)
        rows.append([name, "过" if r.get("ok") else "未过", str(r.get("max_abs_err"))])
    bad = sum(1 for p in parts if not p.get("ok"))
    mode = _read(FIX / "batch_mode.txt").strip() or "all_must_pass"
    if mode == "all_must_pass":
        ok = bad == 0
        summary = "成批全部过关" if ok else "成批存在未过条目"
    else:
        ok = bad < len(parts)
        summary = "成批切除坏条后仍有存活" if ok else "成批全灭"
    return {
        "title": "成批抽检",
        "summary": summary,
        "lines": [f"口径={mode}", f"条目={len(parts)}", f"未过={bad}"],
        "table": {"headers": ["编号", "结果", "最大偏差"], "rows": rows},
        "ok": ok,
    }


def suite_view() -> dict[str, Any]:
    checks = [
        ("样条入库", catalog_view()),
        ("折演取样", run_transform()),
        ("频箱对读", spectrum_view()),
        ("窗权清册", window_view()),
        ("旁瓣台账", sidelobe_view()),
        ("相位册页", phase_view()),
        ("内存安检", asan_view()),
        ("双槽互证", dual_view()),
        ("成批抽检", batch_view()),
    ]
    rows = [[name, "过" if v.get("ok") else "未过", v.get("summary") or ""] for name, v in checks]
    ok = all(v.get("ok") for _, v in checks)
    return {
        "title": "终卷合读",
        "summary": "全部合取页通过" if ok else "仍有合取页未过",
        "lines": [f"合取项={len(checks)}", f"通过项={sum(1 for _, v in checks if v.get('ok'))}"],
        "table": {"headers": ["合取页", "结果", "摘要"], "rows": rows},
        "ok": ok,
    }


def guide_view() -> dict[str, Any]:
    return {
        "title": "入门说明",
        "summary": "谱折用于时域样条的频域折演观测：入库、折演、对读、安检、双槽与成批须同时成立。",
        "lines": [
            "左侧主画布看表与结论，右侧竖条切换页面",
            "页面只展示标题、摘要、条目与表格，不展示原始结构包",
            "改动折演算子后请重新编译并重跑终卷合读",
            f"窗权口径={window_policy()}：矩形需旁瓣贴底、汉窗需旁瓣抬升，两者互斥",
            "旁瓣裁定以窗权清册登记的窗名与旁瓣台账为准：频箱对读、相位册页、终卷合读同一口径",
            "既有一直跑矩形窗的样条，原比对规矩不变；海明窗对照保持原表现",
        ],
        "ok": True,
        "report": "本观测面不提供音乐播放、报表导出或命令行玩具入口。",
    }
