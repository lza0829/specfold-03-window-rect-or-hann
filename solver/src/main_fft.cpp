#include "specfold/batch_gate.hpp"
#include "specfold/buffer.hpp"
#include "specfold/butterfly.hpp"
#include "specfold/dual_book.hpp"
#include "specfold/err_metric.hpp"
#include "specfold/io_seal.hpp"
#include "specfold/mid_event.hpp"
#include "specfold/normalize.hpp"
#include "specfold/sidelobe.hpp"
#include "specfold/spectrum.hpp"
#include "specfold/window.hpp"

#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>

namespace fs = std::filesystem;
using namespace specfold;

static bool is_pow2(int n) { return n > 0 && (n & (n - 1)) == 0; }

// 窗权口径：由环境变量 SPECFOLD_WINDOW_POLICY 或窗权目录里的登记文件决定。
// 冷启动后仍须保持同一口径，因此以落盘的登记文件为准。
static std::string resolve_window_policy() {
  if (const char* env = std::getenv("SPECFOLD_WINDOW_POLICY")) {
    std::string s(env);
    if (s == "rect" || s == "hann") return s;
  }
  const fs::path root = std::getenv("SPECFOLD_ROOT") ? std::getenv("SPECFOLD_ROOT") : "/app";
  const fs::path file = root / "policies" / "window_policy.txt";
  if (fs::exists(file)) {
    std::ifstream in(file);
    std::string s;
    if (in >> s && (s == "rect" || s == "hann")) return s;
  }
  return "rect";
}

static SolveReport run_one(const fs::path& case_dir, const fs::path& out_dir, double err_cap,
                           const std::string& policy, const SidelobeLedger& ledger) {
  CaseMeta meta = load_meta((case_dir / "meta.txt").string());
  Signal sig = load_signal((case_dir / "signal.txt").string());
  if (meta.n > 0 && static_cast<int>(sig.size()) != meta.n) {
    throw std::runtime_error("signal length != meta.n");
  }
  if (!is_pow2(static_cast<int>(sig.size()))) {
    if (meta.reject_non_pow2) {
      SolveReport r;
      r.ok = false;
      r.err_cap = err_cap;
      r.summary = "长度不是二的幂，已拒收";
      r.lines.push_back("长度=" + std::to_string(sig.size()));
      return r;
    }
  }

  if (fs::exists(case_dir / "signal_b.txt")) {
    Signal b = load_signal((case_dir / "signal_b.txt").string());
    sig = pick_dual_book(sig, b, meta.dual_lock);
  }

  apply_mid_event(sig, meta.mid_event);
  apply_window(sig, meta.window);
  Signal work = sig;
  radix2_forward(work);
  apply_scale(work, meta.scale);
  SpectrumPack got = to_spectrum(work);

  fs::create_directories(out_dir);
  save_spectrum_csv(got, (out_dir / "spectrum.csv").string());
  save_signal(work, (out_dir / "bins.txt").string());

  SpectrumPack ref = load_spectrum(
      (case_dir / "golden_mag.txt").string(),
      (case_dir / "golden_phase.txt").string());

  // 复现观测量（与窗权口径无关）：本样条按登记窗权是否复现黄金曲线。
  // 观测页据此判“样条是否照旧跑通”，不因开场口径拨动而翻红。
  const bool reproduce_ok = compare_spectrum(got, ref, err_cap).ok;

  // 旁瓣黄金对读钩：凡登记了 band 的样条，除常规频箱对读外还要走旁瓣台账；
  // 未登记 band 的既有样条仍走原来的频箱对读规矩。
  if (meta.band == "rect" || meta.band == "hann" || meta.band == "pair") {
    const bool pair_mode = (meta.band == "pair");
    SolveReport sb = compare_sidelobe(got, ref, meta.side, policy, pair_mode, ledger);
    sb.err_cap = err_cap;
    sb.matched = reproduce_ok;
    sb.lines.push_back(std::string("窗权口径=") + policy);
    sb.lines.push_back(std::string("窗权登记=") + meta.window);
    sb.lines.push_back(std::string("复现=") + (reproduce_ok ? "吻合" : "失配"));
    return sb;
  }

  return compare_spectrum(got, ref, err_cap);
}

int main(int argc, char** argv) {
  try {
    if (argc < 3) {
      std::cerr << "usage: fft_solve <case_dir> <out_dir> [err_cap]\n";
      return 2;
    }
    const fs::path case_dir = argv[1];
    const fs::path out_dir = argv[2];
    const double err_cap = argc >= 4 ? std::stod(argv[3]) : 1e-6;
    const std::string policy = resolve_window_policy();
    const SidelobeLedger ledger = load_sidelobe_ledger(
        (case_dir.parent_path().parent_path() / "sidelobe_ledger.txt").string());
    SolveReport rep = run_one(case_dir, out_dir, err_cap, policy, ledger);
    std::cout << "OK=" << (rep.ok ? 1 : 0) << "\n";
    std::cout << "MATCHED=" << (rep.matched ? 1 : 0) << "\n";
    std::cout << "MAX_ABS_ERR=" << rep.max_abs_err << "\n";
    std::cout << "ERR_CAP=" << rep.err_cap << "\n";
    std::cout << "SUMMARY=" << rep.summary << "\n";
    for (const auto& line : rep.lines) std::cout << "LINE=" << line << "\n";
    return rep.ok ? 0 : 1;
  } catch (const std::exception& e) {
    std::cerr << "error: " << e.what() << "\n";
    return 3;
  }
}
