// SPDX-License-Identifier: Apache-2.0
#pragma once
#include <cstdint>
#include <string_view>
namespace frog::semantics::onnx_normalization_activation {
enum class Kind { Erf, Reciprocal, HardSwish, Gelu, SwiGLU, LpNormalization, LayerNormalization, RMSNormalization, GroupNormalization };
constexpr std::string_view stashFormat(std::int64_t onnxType) {
    switch (onnxType) {
        case 1: return "f32";
        case 10: return "f16";
        case 11: return "f64";
        case 16: return "bf16";
        default: return {};
    }
}
struct Spec {
    Kind kind;
    std::string_view catalog;
    constexpr bool normalizes() const {
        return kind==Kind::LpNormalization || kind==Kind::LayerNormalization || kind==Kind::RMSNormalization || kind==Kind::GroupNormalization;
    }
    constexpr bool accepts(std::string_view leaf) const {
        if (leaf=="f32" || leaf=="f64" || leaf=="f16" || leaf=="bf16") return true;
        return kind==Kind::Erf && (leaf=="i8" || leaf=="i16" || leaf=="i32" || leaf=="i64" ||
                                    leaf=="u8" || leaf=="u16" || leaf=="u32" || leaf=="u64");
    }
    constexpr bool statistics(std::string_view slot) const {
        return kind==Kind::LayerNormalization && (slot=="mean" || slot=="inv_stddev");
    }
    constexpr std::string_view stash(std::int64_t code) const {
        if (kind==Kind::LayerNormalization && code!=1 && code!=16) return {};
        return stashFormat(code);
    }
    constexpr bool acceptsPort(std::string_view slot, std::string_view data,
                               std::string_view scale, std::string_view candidate) const {
        if (statistics(slot)) return candidate=="f32" || candidate=="bf16";
        if (kind==Kind::RMSNormalization && (slot=="scale" || slot=="result"))
            return accepts(scale) && candidate==scale;
        return candidate==data;
    }
    constexpr bool result(std::string_view slot) const {
        return slot=="result" || statistics(slot);
    }
    constexpr bool operand(std::string_view slot) const {
        if (slot=="data") return true;
        if (slot=="other") return kind==Kind::SwiGLU;
        if (slot=="scale") return normalizes() && kind!=Kind::LpNormalization;
        return slot=="bias" && (kind==Kind::GroupNormalization || kind==Kind::LayerNormalization);
    }
    constexpr bool required(std::string_view slot) const {
        if (slot=="num_groups") return kind==Kind::GroupNormalization;
        return operand(slot) && (slot!="bias" || kind==Kind::GroupNormalization);
    }
    constexpr bool rank(std::string_view port, unsigned source, unsigned candidate) const {
        if (normalizes() && !source) return false;
        if (kind==Kind::GroupNormalization && source<2) return false;
        if (port=="scale" || port=="bias") return kind==Kind::GroupNormalization ? candidate==1 : candidate<=source;
        return candidate==source;
    }
    constexpr std::string_view setting(std::string_view s) const {
        if (s=="alpha" && kind==Kind::SwiGLU) return "f32";
        if (s=="approximate" && kind==Kind::Gelu) return "string";
        if (s=="per_group" && kind==Kind::GroupNormalization) return "bool";
        if (s=="num_groups" && kind==Kind::GroupNormalization) return "i64";
        if (s=="p" && kind==Kind::LpNormalization) return "i64";
        if (s=="axis" && normalizes() && kind!=Kind::GroupNormalization) return "i64";
        if (normalizes() && kind!=Kind::LpNormalization) {
            if (s=="epsilon") return "f32";
            if (s=="stash_type") return "i64";
        }
        return {};
    }
};
inline constexpr Spec operations[]{
    {Kind::Erf,"array.tensor.erf"},
    {Kind::Reciprocal,"array.tensor.reciprocal"},
    {Kind::HardSwish,"array.tensor.hard-swish"},
    {Kind::Gelu,"array.tensor.gelu"},
    {Kind::SwiGLU,"array.tensor.swiglu"},
    {Kind::LpNormalization,"array.tensor.lp-normalization"},
    {Kind::LayerNormalization,"array.tensor.layer-normalization"},
    {Kind::RMSNormalization,"array.tensor.rms-normalization"},
    {Kind::GroupNormalization,"array.tensor.group-normalization"},
};
inline constexpr const Spec* find(std::string_view catalog) {
    for (const auto& spec:operations) if (spec.catalog==catalog) return &spec;
    return nullptr;
}
}
