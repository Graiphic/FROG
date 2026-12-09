// SPDX-License-Identifier: Apache-2.0
#pragma once
#include <string_view>
namespace frog::semantics::onnx_composed {
enum class Kind { Celu, HardSigmoid, Mish, Swish, MeanVarianceNormalization };
struct Spec {
    Kind kind;
    std::string_view catalog,types;
    bool accepts(std::string_view leaf) const {
        if (leaf.empty()) return false;
        auto list=types.substr(1);
        while (!list.empty()) {
            const auto bar=list.find('|');
            if (list.substr(0,bar)==leaf) return true;
            list.remove_prefix(bar+1);
        }
        return false;
    }
    std::string_view parameter(std::string_view port) const {
        if (port=="alpha" && (kind==Kind::HardSigmoid || kind==Kind::Celu || kind==Kind::Swish)) return "f32";
        if (port=="beta" && kind==Kind::HardSigmoid) return "f32";
        if (kind==Kind::MeanVarianceNormalization) {
            if (port=="axes") return "array<i64>";
            if (port=="epsilon") return "f32";
            if (port=="centered") return "bool";
        }
        return {};
    }
};
inline constexpr Spec operations[]{
    {Kind::Celu, "array.tensor.celu", "|f32|f16|f64|bf16|"},
    {Kind::HardSigmoid, "array.tensor.hard-sigmoid", "|f32|f16|f64|bf16|"},
    {Kind::Mish, "array.tensor.mish", "|f32|f16|f64|bf16|"},
    {Kind::Swish, "array.tensor.swish", "|f32|f16|f64|bf16|"},
    {Kind::MeanVarianceNormalization, "array.tensor.mean-variance-normalization", "|f32|f16|f64|bf16|"},
};
inline constexpr const Spec* find(std::string_view catalog) {
    for (const auto& spec:operations) if (spec.catalog==catalog) return &spec;
    return nullptr;
}
}
