#pragma once
#include <cstddef>
#include <string>
#include <vector>

namespace specfold {

struct Complex {
  double re{0.0};
  double im{0.0};
};

using Signal = std::vector<Complex>;

struct CaseMeta {
  int n{0};
  std::string window{"rect"};
  std::string scale{"ones_over_n"};
  std::string mid_event{"none"};
  std::string dual_lock{"a"};
  bool reject_non_pow2{true};
  // 旁瓣考核口径：band = rect / hann / pair；side = left / right。
  // 空 band 表示既有样条，沿用原来的频箱对读规矩，不进入旁瓣台账。
  std::string band{""};
  std::string side{"left"};
};

struct SpectrumPack {
  std::vector<double> mag;
  std::vector<double> phase;
};

struct SolveReport {
  bool ok{false};
  // 复现与裁定分离：rep.matched = 本样条按登记窗权复现黄金曲线；
  // ok = 复现成立 且 按开场窗权口径的旁瓣裁定放行。
  bool matched{false};
  bool policy_ok{false};
  double max_abs_err{0.0};
  double err_cap{0.0};
  std::string summary;
  std::vector<std::string> lines;
};

}  // namespace specfold
