#pragma once
#include "specfold/types.hpp"
#include <string>

namespace specfold {
SpectrumPack load_spectrum(const std::string& mag_path, const std::string& phase_path);
SolveReport compare_spectrum(const SpectrumPack& got, const SpectrumPack& ref, double err_cap);

struct SidelobeLedger;
// 旁瓣黄金对读钩：先按样条自身登记窗权与黄金曲线逐箱对读（复现该样条），
// 再按开场窗权口径对考核旁瓣做形态裁定。
SolveReport compare_sidelobe(const SpectrumPack& got, const SpectrumPack& ref,
                             const std::string& side, const std::string& policy,
                             bool pair_mode, const SidelobeLedger& ledger);
}  // namespace specfold
