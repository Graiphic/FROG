// SPDX-License-Identifier: Apache-2.0
#pragma once

#include "frog/semantics/onnx_numeric_cast.hpp"

namespace frog::semantics::onnx_bitcast {

namespace numeric = numeric_cast;

constexpr unsigned physicalWidth(const numeric::Format &format) noexcept {
    return format.encoding == numeric::Encoding::boolean ? 8 : format.width;
}

constexpr bool compatible(const numeric::Format &source, const numeric::Format &target) noexcept {
    return physicalWidth(source) == physicalWidth(target);
}

// The generic floating carrier is binary64. Copy the sign and significand
// explicitly for IEEE NaNs to avoid quieting a signalling NaN during a host
// floating conversion. No operations on the carrier's floating value are needed.
constexpr std::uint64_t realWord(const numeric::Format &format, double value) {
    constexpr auto binary64 = *numeric::find(numeric::Type::f64);
    constexpr auto sign64 = UINT64_C(1) << 63;
    const auto carrier = std::bit_cast<std::uint64_t>(value);
    if (format.type == binary64.type) return carrier;
    if (format.encoding == numeric::Encoding::ieee &&
        numeric::decode(binary64, carrier).category == numeric::Class::nan) {
        const auto sign = (carrier & sign64) ? UINT64_C(1) << (format.width - 1) : 0;
        const auto exponent = numeric::mask(format.width - 1) & ~numeric::mask(format.fraction);
        const auto fraction = (carrier & numeric::mask(binary64.fraction)) >> (binary64.fraction - format.fraction);
        return sign | exponent | (fraction ? fraction : UINT64_C(1) << (format.fraction - 1));
    }
    return numeric::narrow(format, value, {false, numeric::Round::nearest});
}

constexpr double realCarrier(const numeric::Format &format, std::uint64_t raw) {
    constexpr auto binary64 = *numeric::find(numeric::Type::f64);
    if (format.type == binary64.type) return std::bit_cast<double>(raw);
    if (format.encoding == numeric::Encoding::ieee &&
        numeric::decode(format, raw).category == numeric::Class::nan) {
        constexpr auto exponent64 = UINT64_C(0x7ff0000000000000);
        const auto sign = (raw >> (format.width - 1)) << 63;
        const auto fraction = (raw & numeric::mask(format.fraction)) << (binary64.fraction - format.fraction);
        return std::bit_cast<double>(sign | exponent64 | fraction);
    }
    return numeric::widen(format, raw);
}

} // namespace frog::semantics::onnx_bitcast
