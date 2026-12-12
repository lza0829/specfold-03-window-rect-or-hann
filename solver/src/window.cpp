#include "specfold/window.hpp"
#include <cmath>
#include <stdexcept>

namespace specfold {

bool window_supported(const std::string& mode) {
  return mode == "rect" || mode == "none" || mode == "hann" || mode == "hamming";
}

std::string window_shape_class(const std::string& mode) {
  if (mode == "hann" || mode == "hamming") return "raised";
  if (mode == "rect" || mode == "none") return "flat";
  return "unknown";
}

void apply_window(Signal& x, const std::string& mode) {
  if (!window_supported(mode)) {
    // 窗权旁路钩：未知窗名不予直通，避免清册与旁瓣表现脱节
    throw std::runtime_error("unknown window: " + mode);
  }
  const int n = static_cast<int>(x.size());
  if (mode == "rect" || mode == "none") return;
  if (mode == "hann") {
    for (int i = 0; i < n; ++i) {
      const double w = 0.5 * (1.0 - std::cos(2.0 * 3.14159265358979323846 * i / (n - 1)));
      x[i].re *= w;
      x[i].im *= w;
    }
    return;
  }
  if (mode == "hamming") {
    for (int i = 0; i < n; ++i) {
      const double w = 0.54 - 0.46 * std::cos(2.0 * 3.14159265358979323846 * i / (n - 1));
      x[i].re *= w;
      x[i].im *= w;
    }
    return;
  }
}

}  // namespace specfold
