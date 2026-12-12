#include "specfold/sidelobe.hpp"

#include <algorithm>
#include <cmath>
#include <fstream>

namespace specfold {

SidelobeLedger load_sidelobe_ledger(const std::string& path) {
  SidelobeLedger ledger;
  std::ifstream in(path);
  if (!in) return ledger;
  std::string key;
  while (in >> key) {
    if (key == "rect_cap") in >> ledger.rect_cap;
    else if (key == "hann_cap") in >> ledger.hann_cap;
    else if (key == "pair_ratio") in >> ledger.pair_ratio;
    else if (key == "match_tol") in >> ledger.match_tol;
  }
  return ledger;
}

SidelobeMetrics measure_sidelobes(const SpectrumPack& got) {
  SidelobeMetrics m;
  const int n = static_cast<int>(got.mag.size());
  if (n < 3) return m;
  // 主峰跳开直流与折返箱，避免边界箱被误当主峰
  int peak = 1;
  double best = got.mag[1];
  for (int i = 2; i < n; ++i) {
    if (got.mag[i] > best) {
      best = got.mag[i];
      peak = i;
    }
  }
  m.peak = peak;
  m.left = got.mag[(peak - 1 + n) % n];
  m.right = got.mag[(peak + 1) % n];
  const double denom = best > 0.0 ? best : 1.0;
  m.adjacent_ratio = std::max(m.left, m.right) / denom;
  return m;
}

SidelobeVerdict judge_sidelobes(const SpectrumPack& got, const std::string& side,
                                const std::string& policy, bool pair_mode,
                                const SidelobeLedger& ledger) {
  SidelobeVerdict v;
  v.metrics = measure_sidelobes(got);
  const double exam = (side == "right") ? v.metrics.right : v.metrics.left;

  // 同一份单音夹具，两档旁瓣表现互斥：
  //   矩形台账 —— 考那一侧旁瓣必须压低在矩形帽以内；
  //   汉窗台账 —— 考那一侧旁瓣必须高于矩形帽、又不越过汉窗帽（即呈现抬升）。
  v.rect_ok = exam <= ledger.rect_cap;
  v.hann_ok = (exam > ledger.rect_cap) && (exam <= ledger.hann_cap);

  if (pair_mode) {
    // 双音近邻：只看主峰是否被相邻真峰抬升，要求相邻幅值比超过阈值
    v.band = "pair";
    v.policy_ok = v.metrics.adjacent_ratio >= ledger.pair_ratio;
    v.note = v.policy_ok ? "近邻频箱双峰俱在" : "近邻频箱未达双峰阈";
    return v;
  }

  // 旁瓣台账由开场窗权口径选定，而非由样条自身登记的窗名选定；
  // 拨到对面口径后，同一批单音样条的过关状态成对互换。
  v.band = (policy == "hann") ? "hann" : "rect";
  v.policy_ok = (v.band == "hann") ? v.hann_ok : v.rect_ok;
  if (v.band == "hann") {
    v.note = v.hann_ok ? "汉窗旁瓣抬升落账" : "汉窗旁瓣未按台账抬升";
  } else {
    v.note = v.rect_ok ? "矩形窗旁瓣压入帽内" : "矩形窗旁瓣超出帽";
  }
  return v;
}

}  // namespace specfold
