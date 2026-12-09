// SPDX-License-Identifier: Apache-2.0
#pragma once
#include <string_view>

namespace frog::semantics::onnx_indexed {
enum class Kind { GatherElements, GatherND, Scatter, ScatterElements, ScatterND };
struct Spec {
    Kind kind;
    std::string_view catalog;
    constexpr bool tuples() const { return kind==Kind::GatherND || kind==Kind::ScatterND; }
    constexpr bool scatter() const { return kind!=Kind::GatherElements && kind!=Kind::GatherND; }
    constexpr bool result(std::string_view id) const { return id=="result"; }
    constexpr bool operand(std::string_view id) const { return id=="data" || id=="indices" || (id=="updates" && scatter()); }
    constexpr std::string_view setting(std::string_view id) const {
        if(id=="axis" && !tuples()) return "i64";
        if(id=="batch_dims" && kind==Kind::GatherND) return "i64";
        if(id=="reduction" && (kind==Kind::ScatterElements || kind==Kind::ScatterND)) return "string";
        return {};
    }
    constexpr bool valid(std::string_view id,std::string_view base,unsigned d,unsigned ix,std::string_view t,unsigned r) const {
        if(!d || !ix || (!tuples() && ix!=d)) return false;
        if(id=="indices") return r==ix && (t=="i64" || t=="i32");
        if(t!=base || !(t=="f16" || t=="bf16" || t=="f32" || t=="f64" || t=="i64" || t=="u64" || t=="i32" || t=="u32" ||
            t=="i16" || t=="u16" || t=="i8" || t=="u8" || t=="bool" || t=="string" || t=="c32" || t=="c64")) return false;
        if(id=="data" || (id=="result" && scatter())) return r==d;
        if(id=="result" || (scatter() && id=="updates"))
            return tuples() ? r>=ix-1 && r<d+ix-1 : r==ix;
        return false;
    }
};
inline constexpr Spec operations[]{
    {Kind::GatherElements,"array.tensor.gather-elements"},
    {Kind::GatherND,"array.tensor.gather-nd"},
    {Kind::Scatter,"array.tensor.scatter"},
    {Kind::ScatterElements,"array.tensor.scatter-elements"},
    {Kind::ScatterND,"array.tensor.scatter-nd"},
};
inline constexpr const Spec* find(std::string_view id) {
    for(const auto& item:operations) if(item.catalog==id) return &item;
    return nullptr;
}
}
