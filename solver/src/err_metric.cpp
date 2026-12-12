#include "specfold/err_metric.hpp"
#include "specfold/sidelobe.hpp"

#include <cmath>
#include <fstream>
#include <sstream>
#include <stdexcept>
#include <algorithm>

namespace specfold {

static std::vector<double> load_col(const std::string& path) {
  std::ifstream in(path);
  if (!in) throw std::runtime_error("cannot open: " + path);
  std::vector<double> out;
  std::string line;
  while (std::getline(in, line)) {
    if (line.empty() || line[0] == '#') continue;
    out.push_back(std::stod(line));
  }
  return out;
}

SpectrumPack load_spectrum(const std::string& mag_path, const std::string& phase_path) {
  SpectrumPack sp;
  sp.mag = load_col(mag_path);
  sp.phase = load_col(phase_path);
  if (sp.mag.size() != sp.phase.size()) {
    throw std::runtime_error("mag/phase length mismatch");
  }
  return sp;
}

SolveReport compare_spectrum(const SpectrumPack& got, const SpectrumPack& ref, double err_cap) {
  SolveReport rep;
  rep.err_cap = err_cap;
  if (got.mag.size() != ref.mag.size()) {
    rep.ok = false;
    rep.summary = "频箱长度与黄金参考不一致";
    rep.lines.push_back("got=" + std::to_string(got.mag.size()));
    rep.lines.push_back("ref=" + std::to_string(ref.mag.size()));
    return rep;
  }
  double max_e = 0.0;
  size_t worst = 0;
  const double quiet = 1e-9;
  for (size_t i = 0; i < got.mag.size(); ++i) {
    const double em = std::fabs(got.mag[i] - ref.mag[i]);
    double e = em;
    // 近零幅值箱相位无意义，不参与相位偏差
    if (got.mag[i] >= quiet || ref.mag[i] >= quiet) {
      double dp = got.phase[i] - ref.phase[i];
      while (dp > 3.14159265358979323846) dp -= 2.0 * 3.14159265358979323846;
      while (dp < -3.14159265358979323846) dp += 2.0 * 3.14159265358979323846;
      e = std::max(em, std::fabs(dp));
    }
    if (e > max_e) {
      max_e = e;
      worst = i;
    }
  }
  rep.max_abs_err = max_e;
  rep.ok = max_e <= err_cap;
  rep.matched = rep.ok;
  rep.policy_ok = rep.ok;
  rep.summary = rep.ok ? "频箱落在误差帽内" : "频箱超出误差帽";
  rep.lines.push_back("最大偏差=" + std::to_string(max_e));
  rep.lines.push_back("误差帽=" + std::to_string(err_cap));
  rep.lines.push_back("最差箱号=" + std::to_string(worst));
  return rep;
}

SolveReport compare_sidelobe(const SpectrumPack& got, const SpectrumPack& ref,
                             const std::string& side, const std::string& policy,
                             bool pair_mode, const SidelobeLedger& ledger) {
  SolveReport rep;
  rep.err_cap = ledger.match_tol;

  // 旁瓣黄金对读钩（其一）：复现当前样条自身的旁瓣曲线。
  // 该样条按登记窗权施加窗权，黄金也按同一窗权生成，逐箱必须吻合。
  double max_e = 0.0;
  size_t worst = 0;
  const double quiet = 1e-9;
  const size_t limit = std::min(got.mag.size(), ref.mag.size());
  for (size_t i = 0; i < limit; ++i) {
    const double em = std::fabs(got.mag[i] - ref.mag[i]);
    double e = em;
    if (got.mag[i] >= quiet || ref.mag[i] >= quiet) {
      double dp = got.phase[i] - ref.phase[i];
      while (dp > 3.14159265358979323846) dp -= 2.0 * 3.14159265358979323846;
      while (dp < -3.14159265358979323846) dp += 2.0 * 3.14159265358979323846;
      e = std::max(em, std::fabs(dp));
    }
    if (e > max_e) {
      max_e = e;
      worst = i;
    }
  }
  rep.max_abs_err = max_e;
  const bool golden_ok = max_e <= ledger.match_tol;

  // 旁瓣黄金对读钩（其二）：按开场窗权口径裁定旁瓣形态。
  SidelobeVerdict v = judge_sidelobes(got, side, policy, pair_mode, ledger);
  rep.matched = golden_ok;
  rep.policy_ok = v.policy_ok;
  rep.ok = golden_ok && v.policy_ok;
  rep.summary = golden_ok ? v.note : "旁瓣曲线与黄金台账不符";
  rep.lines.push_back(std::string("口径=") + v.band + " 侧=" + side);
  rep.lines.push_back("主峰箱=" + std::to_string(v.metrics.peak));
  rep.lines.push_back("左侧旁瓣=" + std::to_string(v.metrics.left));
  rep.lines.push_back("右侧旁瓣=" + std::to_string(v.metrics.right));
  rep.lines.push_back("考核旁瓣=" + std::to_string(side == "right" ? v.metrics.right : v.metrics.left));
  rep.lines.push_back("相邻幅值比=" + std::to_string(v.metrics.adjacent_ratio));
  rep.lines.push_back("矩形帽=" + std::to_string(ledger.rect_cap));
  rep.lines.push_back("汉窗帽=" + std::to_string(ledger.hann_cap));
  rep.lines.push_back("旁瓣黄金偏差=" + std::to_string(max_e));
  rep.lines.push_back("最差箱号=" + std::to_string(worst));
  return rep;
}

}  // namespace specfold
