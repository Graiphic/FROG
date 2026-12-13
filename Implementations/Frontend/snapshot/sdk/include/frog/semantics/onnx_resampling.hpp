// SPDX-License-Identifier: Apache-2.0
#pragma once

#include "frog/semantics/onnx_numeric_cast.hpp"

#include <map>
#include <optional>
#include <span>
#include <string>

namespace frog::semantics::onnx_resampling {
inline constexpr std::string_view resizeCatalog = "array.tensor.resize";
inline constexpr std::string_view resizeDefinition = "frog.core.tensor.resize.v1";
inline constexpr std::string_view gridCatalog = "array.tensor.grid-sample";
inline constexpr std::string_view gridDefinition = "frog.core.tensor.grid-sample.v1";

struct Port {
    std::string_view id, type;
    bool required, output;
};
inline constexpr Port resizePorts[]{
    {"data", "T:any", true, false},
    {"roi", "T:any", false, false},
    {"scales", "array<f32>", false, false},
    {"sizes", "array<i64>", false, false},
    {"axes", "array<i64>", false, false},
    {"mode", "string", false, false},
    {"nearest_mode", "string", false, false},
    {"coordinate_transformation_mode", "string", false, false},
    {"keep_aspect_ratio_policy", "string", false, false},
    {"cubic_coeff_a", "f32", false, false},
    {"extrapolation_value", "f32", false, false},
    {"antialias", "bool", false, false},
    {"exclude_outside", "bool", false, false},
    {"result", "T:any", true, true}
};
inline constexpr Port gridPorts[]{
    {"data", "T:any", true, false},
    {"grid", "T:any", true, false},
    {"mode", "string", false, false},
    {"padding_mode", "string", false, false},
    {"align_corners", "bool", false, false},
    {"result", "T:any", true, true}
};

struct Spec {
    std::string_view catalog, definition;
    std::span<const Port> ports;
    bool grid;

    const Port *find(std::string_view id) const {
        for (const auto &port : ports) if (port.id == id) return &port;
        return nullptr;
    }
};
inline constexpr Spec specs[]{
    {resizeCatalog, resizeDefinition, resizePorts, false},
    {gridCatalog, gridDefinition, gridPorts, true}
};

inline const Spec *find(std::string_view catalog) {
    for (const auto &spec : specs) if (spec.catalog == catalog) return &spec;
    return nullptr;
}

struct Operand {
    std::string leaf;
    unsigned rank{};
    bool operator==(const Operand &) const = default;
};
using Types = std::map<std::string, Operand, std::less<>>;

inline bool supported(const Operand &operand) {
    using numeric_cast::Type;
    const auto *format = numeric_cast::find(operand.leaf);
    return format && operand.rank <= 16 &&
           (format->type == Type::f32 || format->type == Type::f64 ||
            format->type == Type::f16 || format->type == Type::bf16);
}

inline bool integerSignal(std::string_view leaf) {
    using numeric_cast::Encoding;
    const auto *format = numeric_cast::find(leaf);
    return format && format->width >= 8 &&
           (format->encoding == Encoding::signedInt || format->encoding == Encoding::unsignedInt);
}

inline bool typedNearest(std::string_view leaf) {
    return leaf == "bool" || leaf == "string" || integerSignal(leaf);
}

inline bool validRoi(std::string_view leaf, unsigned rank) {
    return rank == 1 && (leaf == "f16" || leaf == "f32" || leaf == "f64");
}

inline std::optional<Operand> infer(const Spec &spec, const Types &args) {
    if (const auto roi = args.find("roi"); roi != args.end() &&
        (spec.grid || !validRoi(roi->second.leaf, roi->second.rank)))
        return {};
    const auto signal = args.find("data");
    if (signal == args.end() || signal->second.rank < (spec.grid ? 3u : 1u) ||
        signal->second.rank > 16 ||
        (!supported(signal->second) && signal->second.leaf != "c32" && signal->second.leaf != "c64" && !typedNearest(signal->second.leaf)))
        return {};
    if (spec.grid) {
        const auto grid = args.find("grid");
        if (grid == args.end() || grid->second.rank != signal->second.rank || !supported(grid->second))
            return {};
    }
    return signal->second;
}
} // namespace frog::semantics::onnx_resampling
