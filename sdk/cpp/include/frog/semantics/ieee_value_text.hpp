// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "frog/semantics/onnx_numeric_cast.hpp"
#include <charconv>
#include <cmath>

namespace frog::semantics::numeric_cast {
// Documents use the same three explicit IEEE spellings as the graph/value codec.
inline std::string_view specialText(double value) {
    if (std::isnan(value)) return "NaN";
    if (std::isinf(value)) return std::signbit(value) ? "-Inf" : "Inf";
    return {};
}
inline std::optional<double> specialValue(std::string_view text,std::string_view type) {
    if (text.empty()) return {};
    if (text.front()=='+') text.remove_prefix(1);
    if (text.empty() || (text.front()!='-' && text.front()!='n' && text.front()!='N' && text.front()!='i' && text.front()!='I')) return {};
    double value{};
    auto end=text.data()+text.size();
    auto result=std::from_chars(text.data(),end,value,std::chars_format::general);
    if (result.ec!=std::errc{} || result.ptr!=end || std::isfinite(value)) return {};
    auto *format=find(type);
    if (!format || !format->real() || !exactlyRepresents(*format,value)) return {};
    return value;
}
}
