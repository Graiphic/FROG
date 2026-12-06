// SPDX-License-Identifier: Apache-2.0
#pragma once

#include "frog/semantics/onnx_resampling.hpp"

namespace frog::semantics::onnx_spectral {

using onnx_resampling::Operand;
using onnx_resampling::Types;

enum class Kind { dft, stft, blackman, hamming, hann };

struct Port {
    std::string_view id, type;
    bool required, output;
};

inline constexpr Port dftPorts[]{
    {"data", "T:any", true, false},
    {"dft_length", "T:any", false, false},
    {"axis", "i64", false, false},
    {"inverse", "bool", false, false},
    {"onesided", "bool", false, false},
    {"result", "T:any", true, true}
};
inline constexpr Port stftPorts[]{
    {"data", "T:any", true, false},
    {"frame_step", "T:any", true, false},
    {"window", "T:any", false, false},
    {"frame_length", "T:any", false, false},
    {"onesided", "bool", false, false},
    {"result", "T:any", true, true}
};
inline constexpr Port windowPorts[]{
    {"size", "T:any", true, false},
    {"prototype", "T:any", false, false},
    {"periodic", "bool", false, false},
    {"result", "T:any", true, true}
};

struct Spec {
    Kind kind;
    std::string_view catalog, definition;
    std::span<const Port> ports;

    const Port *find(std::string_view id) const {
        for (const auto &port : ports) if (port.id == id) return &port;
        return nullptr;
    }
};

inline constexpr Spec specs[]{
    {Kind::dft, "array.tensor.dft", "frog.core.tensor.dft.v1", dftPorts},
    {Kind::stft, "array.tensor.stft", "frog.core.tensor.stft.v1", stftPorts},
    {Kind::blackman, "array.tensor.blackman-window", "frog.core.tensor.blackman-window.v1", windowPorts},
    {Kind::hamming, "array.tensor.hamming-window", "frog.core.tensor.hamming-window.v1", windowPorts},
    {Kind::hann, "array.tensor.hann-window", "frog.core.tensor.hann-window.v1", windowPorts}
};

inline const Spec *find(std::string_view catalog) {
    for (const auto &spec : specs) if (spec.catalog == catalog) return &spec;
    return nullptr;
}

inline bool index(const Operand &arg) {
    return arg.rank == 0 && (arg.leaf == "i32" || arg.leaf == "i64");
}

inline bool windowType(const Operand &arg) {
    if (arg.rank) return false;
    const auto *format = numeric_cast::find(arg.leaf);
    if (!format) return false;
    using numeric_cast::Encoding;
    return onnx_resampling::supported(arg) ||
        ((format->encoding == Encoding::signedInt || format->encoding == Encoding::unsignedInt) && format->width >= 8);
}

inline bool accepts(Kind kind, std::string_view id, const Operand &operand) {
    if (id == "data") {
        return onnx_resampling::supported(operand) &&
            (kind == Kind::stft ? operand.rank == 3 : operand.rank >= 2);
    }
    if (id == "window") return operand.rank == 1 && onnx_resampling::supported(operand);
    if (id == "prototype") return windowType(operand);
    return index(operand);
}

inline std::optional<Operand> infer(const Spec &spec, const Types &args) {
    for (const auto &port : spec.ports) {
        if (port.output || port.type != "T:any") continue;
        const auto actual = args.find(port.id);
        if (actual == args.end()) {
            if (port.required) return {};
        } else if (!accepts(spec.kind, port.id, actual->second)) return {};
    }
    if (spec.kind == Kind::dft) return args.find("data")->second;
    if (spec.kind == Kind::stft) {
        const auto &data = args.find("data")->second;
        const auto window = args.find("window");
        const auto length = args.find("frame_length");
        if ((window != args.end() && window->second.leaf != data.leaf) ||
            (length != args.end() && length->second != args.find("frame_step")->second)) return {};
        return Operand{data.leaf, 4};
    }
    const auto prototype = args.find("prototype");
    return Operand{prototype == args.end() ? "f32" : prototype->second.leaf, 1};
}

} // namespace frog::semantics::onnx_spectral