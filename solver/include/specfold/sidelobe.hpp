#pragma once
#include "specfold/types.hpp"
#include <string>

namespace specfold {

// 旁瓣台账：矩形口径要求考核旁瓣压低在矩形帽以内；汉窗口径要求考核旁瓣
// 高于矩形帽、又不越过汉窗帽（即呈现抬升）。两档互斥，由开场窗权口径选定。
struct SidelobeLedger {
  double rect_cap{0.05};
  double hann_cap{0.6};
  double pair_ratio{0.45};
  double match_tol{1e-6};
};

struct SidelobeMetrics {
  int peak{0};
  double left{0.0};
  double right{0.0};
  double adjacent_ratio{0.0};
};

struct SidelobeVerdict {
  bool rect_ok{false};
  bool hann_ok{false};
  bool policy_ok{false};
  std::string band;   // rect / hann / pair
  std::string note;   // 观测页转述用的裁定说明
  SidelobeMetrics metrics;
};

SidelobeLedger load_sidelobe_ledger(const std::string& path);
SidelobeMetrics measure_sidelobes(const SpectrumPack& got);
SidelobeVerdict judge_sidelobes(const SpectrumPack& got, const std::string& side,
                                const std::string& policy, bool pair_mode,
                                const SidelobeLedger& ledger);

}  // namespace specfold
