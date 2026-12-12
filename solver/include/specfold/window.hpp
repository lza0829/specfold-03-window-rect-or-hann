#pragma once
#include "specfold/types.hpp"
#include <string>

namespace specfold {

// 窗权清册钩：登记的窗名必须是可解释旁瓣形态的一种，未知窗名直接拒收，
// 不允许“旁路直通”（静默跳过窗权而让旁瓣与清册脱节）。
bool window_supported(const std::string& mode);

// 窗权形态归类：flat（矩形，旁瓣贴底）/ raised（汉窗、海明，旁瓣抬高）。
std::string window_shape_class(const std::string& mode);

// 按样条登记（meta.window）施加窗权；旁路钩在此处统一校验。
void apply_window(Signal& x, const std::string& mode);

}  // namespace specfold
