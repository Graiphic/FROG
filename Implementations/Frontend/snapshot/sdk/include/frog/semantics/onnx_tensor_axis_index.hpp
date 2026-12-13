// SPDX-License-Identifier: Apache-2.0
#pragma once
#include <string_view>
namespace frog::semantics::onnx_axis_index {
enum class Kind { ArgMax, ArgMin, CumSum, CumProd, Trilu, TopK, ReverseSequence };
struct Spec {
    Kind kind;
    std::string_view catalog,types;
    bool extreme() const { return kind==Kind::ArgMin || kind==Kind::ArgMax; }
    bool scan() const { return kind==Kind::CumSum || kind==Kind::CumProd; }
    std::string_view second() const {
        if (scan()) return "axis";
        if (kind==Kind::TopK) return "k";
        if (kind==Kind::ReverseSequence) return "sequence_lens";
        return {};
    }
    bool result(std::string_view id) const { return id=="result" || (kind==Kind::TopK && id=="indices"); }
    std::string_view setting(std::string_view id) const {
        if (extreme() || kind==Kind::TopK) {
            if (id=="axis") return "i64";
            if (extreme() && (id=="keepdims" || id=="select_last_index")) return "bool";
            if (kind==Kind::TopK && (id=="largest" || id=="sorted")) return "bool";
        }
        if (scan() && (id=="exclusive" || id=="reverse")) return "bool";
        if (kind==Kind::Trilu) {
            if (id=="k") return "i64";
            if (id=="upper") return "bool";
        }
        if (kind==Kind::ReverseSequence && (id=="time_axis" || id=="batch_axis")) return "i64";
        return {};
    }
    bool accepts(std::string_view leaf,unsigned rank) const {
        if (leaf.empty() || !rank || ((kind==Kind::Trilu || kind==Kind::ReverseSequence) && rank<2)) return false;
        auto list=types.substr(1);
        while (!list.empty()) {
            const auto bar=list.find('|');
            if (list.substr(0,bar)==leaf) return true;
            list.remove_prefix(bar+1);
        }
        return false;
    }
    bool acceptsSecond(std::string_view leaf,unsigned rank) const {
        return scan()?rank==0 && (leaf=="i32" || leaf=="i64"):rank==1 && leaf=="i64";
    }
    bool resultRank(unsigned source,unsigned dest,bool hasKeep) const {
        return dest==source || (extreme() && hasKeep && source && dest==source-1);
    }
    std::string_view resultLeaf(std::string_view id,std::string_view data) const {
        return extreme() || id=="indices"?"i64":data;
    }
};
inline constexpr Spec operations[]{
    {Kind::ArgMax, "array.tensor.arg-max", "|f32|u8|i8|u16|i16|i32|i64|f16|f64|u32|u64|bf16|"},
    {Kind::ArgMin, "array.tensor.arg-min", "|f32|u8|i8|u16|i16|i32|i64|f16|f64|u32|u64|bf16|"},
    {Kind::CumSum, "array.tensor.cum-sum", "|f32|i32|i64|f16|f64|u32|u64|bf16|"},
    {Kind::CumProd, "array.tensor.cum-prod", "|f32|i32|i64|f16|f64|u32|u64|bf16|"},
    {Kind::Trilu, "array.tensor.trilu", "|f32|u8|i8|u16|i16|i32|i64|string|bool|f16|f64|u32|u64|bf16|c32|c64|"},
    {Kind::TopK, "array.tensor.top-k", "|f32|u8|i8|u16|i16|i32|i64|f16|f64|u32|u64|bf16|"},
    {Kind::ReverseSequence, "array.tensor.reverse-sequence", "|f32|u8|i8|u16|i16|i32|i64|string|bool|f16|f64|u32|u64|bf16|c32|c64|"},
};
inline constexpr const Spec* find(std::string_view catalog) {
    for (const auto& spec:operations) if (spec.catalog==catalog) return &spec;
    return nullptr;
}
}
