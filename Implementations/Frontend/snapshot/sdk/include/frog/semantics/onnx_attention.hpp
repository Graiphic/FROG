// SPDX-License-Identifier: Apache-2.0
#pragma once

#include "frog/semantics/onnx_numeric_cast.hpp"
#include <map>
#include <optional>
#include <string>

namespace frog::semantics::onnx_attention {
inline constexpr std::string_view catalog = "array.tensor.attention";
inline constexpr std::string_view definition = "frog.core.tensor.attention.v1";

struct Port {
    std::string_view id, type;
    bool required, output;
};
inline constexpr Port ports[]{
    {"query", "T:any", true, false},
    {"key", "T:any", true, false},
    {"value", "T:any", true, false},
    {"mask", "T:any", false, false},
    {"past_key", "T:any", false, false},
    {"past_value", "T:any", false, false},
    {"valid_lengths", "array<i64>", false, false},
    {"schema", "i64", false, false},
    {"query_heads", "i64", false, false},
    {"key_value_heads", "i64", false, false},
    {"scale", "f32", false, false},
    {"softcap", "f32", false, false},
    {"causal", "bool", false, false},
    {"softmax_precision", "i64", false, false},
    {"score_mode", "i64", false, false},
    {"left_window", "i64", false, false},
    {"right_window", "i64", false, false},
    {"result", "T:any", true, true},
    {"present_key", "T:any", false, true},
    {"present_value", "T:any", false, true},
    {"scores", "T:any", false, true}
};

struct Operand {
    std::string leaf;
    unsigned rank{};
    bool operator==(const Operand &) const = default;
};
using Types = std::map<std::string, Operand, std::less<>>;

inline const Port *find(std::string_view id) {
    for (const auto &port : ports) if (port.id == id) return &port;
    return nullptr;
}

inline bool real(numeric_cast::Type type) {
    using numeric_cast::Type;
    return type == Type::f64 || type == Type::f32 || type == Type::f16 || type == Type::bf16;
}

inline bool tensorReal(const Operand &operand) {
    const auto *format = numeric_cast::find(operand.leaf);
    return format && real(format->type);
}

inline std::optional<Operand> infer(std::string_view output, const Types &args) {
    const auto *port = find(output);
    if (!port || !port->output) return {};
    for (const auto &p : ports) {
        if (p.required && !p.output && !args.contains(p.id)) return {};
    }
    const auto &q = args.at("query"), &k = args.at("key"), &v = args.at("value");
    if ((q.rank != 3 && q.rank != 4) || q.rank != k.rank || q.rank != v.rank ||
        !tensorReal(q) || !tensorReal(v) || q.leaf != k.leaf) return {};
    if (const auto mask = args.find("mask"); mask != args.end()) {
        const auto *format = numeric_cast::find(mask->second.leaf);
        if (!format || mask->second.rank > 4 || (format->real() && !real(format->type)) ||
            (format->width < 8 && format->type != numeric_cast::Type::boolean)) return {};
    }
    if (args.contains("past_key") != args.contains("past_value")) return {};
    if (args.contains("past_key") &&
        (args.at("past_key") != Operand{q.leaf, 4} || args.at("past_value") != Operand{v.leaf, 4})) return {};
    if (output == "result") return q;
    return Operand{output == "present_value" ? v.leaf : q.leaf, 4};
}
} // namespace frog::semantics::onnx_attention
