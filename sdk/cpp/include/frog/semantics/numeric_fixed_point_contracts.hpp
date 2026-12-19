#pragma once

#include <array>
#include <string_view>

namespace frog::runtime::numeric_fixed_point {

enum class Kind { Convert, FromI8, ToI8, Include, Remove, Clear, DefaultReal, DefaultComplex, ToDouble, ToComplex, LowBitsFromI8 };

struct Connector {
    std::string_view id;
    std::string_view type;
    bool input = false;
};

struct Contract {
    Kind kind;
    std::string_view catalog;
    std::string_view id;
    std::array<Connector, 3> connectors;
};

inline constexpr Contract contracts[]{
    {Kind::Convert, "numeric.fixed_point.from_number", "frog.studio.numeric.fixed_point.from_number.v1",
        {{{"value", "f64", true}, {"model", "fxp", true}, {"result", "fxp"}}}},
    {Kind::FromI8, "numeric.fixed_point.cast_from_i8", "frog.studio.numeric.fixed_point.cast_from_i8.v1",
        {{{"value", "i8", true}, {"model", "fxp", true}, {"result", "fxp"}}}},
    {Kind::LowBitsFromI8, "numeric.fixed_point.cast_from_i8.low_bits", "frog.studio.numeric.fixed_point.cast_from_i8.low_bits.v1",
        {{{"value", "i8", true}, {"model", "fxp", true}, {"result", "fxp"}}}},
    {Kind::ToI8, "numeric.fixed_point.cast_to_i8", "frog.studio.numeric.fixed_point.cast_to_i8.v1",
        {{{"value", "fxp", true}, {"result", "i8"}, {}}}},
    {Kind::Include, "numeric.fixed_point.include_overflow", "frog.studio.numeric.fixed_point.include_overflow.v1",
        {{{"value", "fxp", true}, {"overflow", "bool", true}, {"result", "fxp"}}}},
    {Kind::Remove, "numeric.fixed_point.remove_overflow", "frog.studio.numeric.fixed_point.remove_overflow.v1",
        {{{"value", "fxp", true}, {"result", "fxp"}, {"overflow", "bool"}}}},
    {Kind::Clear, "numeric.fixed_point.clear_overflow", "frog.studio.numeric.fixed_point.clear_overflow.v1",
        {{{"value", "fxp", true}, {"result", "fxp"}, {"overflow", "bool"}}}},
    {Kind::DefaultReal, "numeric.conversion.to_fxp", "frog.studio.numeric.fixed_point.f64_to_fxp.s16i3_even_sat.v1",
        {{{"value", "f64", true}, {"result", "fxp"}, {}}}},
    {Kind::DefaultComplex, "numeric.conversion.to_cfx", "frog.studio.numeric.fixed_point.f64_to_cfx.s16i3_even_sat.v1",
        {{{"value", "f64", true}, {"result", "cfx"}, {}}}},
    {Kind::DefaultReal, "numeric.conversion.to_fxp", "frog.studio.numeric.fixed_point.f32_to_fxp.s16i3_even_sat.v1",
        {{{"value", "f32", true}, {"result", "fxp"}, {}}}},
    {Kind::DefaultComplex, "numeric.conversion.to_cfx", "frog.studio.numeric.fixed_point.f32_to_cfx.s16i3_even_sat.v1",
        {{{"value", "f32", true}, {"result", "cfx"}, {}}}},
    {Kind::DefaultReal, "numeric.conversion.to_fxp", "frog.studio.numeric.fixed_point.i8_to_fxp.s16i3_even_sat.v1",
        {{{"value", "i8", true}, {"result", "fxp"}, {}}}},
    {Kind::DefaultComplex, "numeric.conversion.to_cfx", "frog.studio.numeric.fixed_point.i8_to_cfx.s16i3_even_sat.v1",
        {{{"value", "i8", true}, {"result", "cfx"}, {}}}},
    {Kind::DefaultReal, "numeric.conversion.to_fxp", "frog.studio.numeric.fixed_point.i16_to_fxp.s16i3_even_sat.v1",
        {{{"value", "i16", true}, {"result", "fxp"}, {}}}},
    {Kind::DefaultComplex, "numeric.conversion.to_cfx", "frog.studio.numeric.fixed_point.i16_to_cfx.s16i3_even_sat.v1",
        {{{"value", "i16", true}, {"result", "cfx"}, {}}}},
    {Kind::DefaultReal, "numeric.conversion.to_fxp", "frog.studio.numeric.fixed_point.i32_to_fxp.s16i3_even_sat.v1",
        {{{"value", "i32", true}, {"result", "fxp"}, {}}}},
    {Kind::DefaultComplex, "numeric.conversion.to_cfx", "frog.studio.numeric.fixed_point.i32_to_cfx.s16i3_even_sat.v1",
        {{{"value", "i32", true}, {"result", "cfx"}, {}}}},
    {Kind::DefaultReal, "numeric.conversion.to_fxp", "frog.studio.numeric.fixed_point.i64_to_fxp.s16i3_even_sat.v1",
        {{{"value", "i64", true}, {"result", "fxp"}, {}}}},
    {Kind::DefaultComplex, "numeric.conversion.to_cfx", "frog.studio.numeric.fixed_point.i64_to_cfx.s16i3_even_sat.v1",
        {{{"value", "i64", true}, {"result", "cfx"}, {}}}},
    {Kind::DefaultReal, "numeric.conversion.to_fxp", "frog.studio.numeric.fixed_point.u8_to_fxp.s16i3_even_sat.v1",
        {{{"value", "u8", true}, {"result", "fxp"}, {}}}},
    {Kind::DefaultComplex, "numeric.conversion.to_cfx", "frog.studio.numeric.fixed_point.u8_to_cfx.s16i3_even_sat.v1",
        {{{"value", "u8", true}, {"result", "cfx"}, {}}}},
    {Kind::DefaultReal, "numeric.conversion.to_fxp", "frog.studio.numeric.fixed_point.u16_to_fxp.s16i3_even_sat.v1",
        {{{"value", "u16", true}, {"result", "fxp"}, {}}}},
    {Kind::DefaultComplex, "numeric.conversion.to_cfx", "frog.studio.numeric.fixed_point.u16_to_cfx.s16i3_even_sat.v1",
        {{{"value", "u16", true}, {"result", "cfx"}, {}}}},
    {Kind::DefaultReal, "numeric.conversion.to_fxp", "frog.studio.numeric.fixed_point.u32_to_fxp.s16i3_even_sat.v1",
        {{{"value", "u32", true}, {"result", "fxp"}, {}}}},
    {Kind::DefaultComplex, "numeric.conversion.to_cfx", "frog.studio.numeric.fixed_point.u32_to_cfx.s16i3_even_sat.v1",
        {{{"value", "u32", true}, {"result", "cfx"}, {}}}},
    {Kind::DefaultReal, "numeric.conversion.to_fxp", "frog.studio.numeric.fixed_point.u64_to_fxp.s16i3_even_sat.v1",
        {{{"value", "u64", true}, {"result", "fxp"}, {}}}},
    {Kind::DefaultComplex, "numeric.conversion.to_cfx", "frog.studio.numeric.fixed_point.u64_to_cfx.s16i3_even_sat.v1",
        {{{"value", "u64", true}, {"result", "cfx"}, {}}}},
    {Kind::DefaultComplex, "numeric.conversion.to_cfx", "frog.studio.numeric.fixed_point.c32_to_cfx.s16i3_even_sat.v1",
        {{{"value", "c32", true}, {"result", "cfx"}, {}}}},
    {Kind::DefaultComplex, "numeric.conversion.to_cfx", "frog.studio.numeric.fixed_point.c64_to_cfx.s16i3_even_sat.v1",
        {{{"value", "c64", true}, {"result", "cfx"}, {}}}},
    {Kind::DefaultReal, "numeric.conversion.to_fxp", "frog.studio.numeric.fixed_point.fxp_to_fxp.s16i3_even_sat.v1",
        {{{"value", "fxp", true}, {"result", "fxp"}, {}}}},
    {Kind::DefaultComplex, "numeric.conversion.to_cfx", "frog.studio.numeric.fixed_point.fxp_to_cfx.s16i3_even_sat.v1",
        {{{"value", "fxp", true}, {"result", "cfx"}, {}}}},
    {Kind::DefaultComplex, "numeric.conversion.to_cfx", "frog.studio.numeric.fixed_point.cfx_to_cfx.s16i3_even_sat.v1",
        {{{"value", "cfx", true}, {"result", "cfx"}, {}}}},
    {Kind::ToDouble, "numeric.conversion.to_dbl", "frog.studio.numeric.fixed_point.fxp_to_f64.v1",
        {{{"value", "fxp", true}, {"result", "f64"}, {}}}},
    {Kind::ToComplex, "numeric.conversion.to_cdb", "frog.studio.numeric.fixed_point.fxp_to_c64.v1",
        {{{"value", "fxp", true}, {"result", "c64"}, {}}}},
    {Kind::ToDouble, "numeric.conversion.to_dbl", "frog.studio.numeric.fixed_point.cfx_to_f64.v1",
        {{{"value", "cfx", true}, {"result", "f64"}, {}}}},
    {Kind::ToComplex, "numeric.conversion.to_cdb", "frog.studio.numeric.fixed_point.cfx_to_c64.v1",
        {{{"value", "cfx", true}, {"result", "c64"}, {}}}}
};

[[nodiscard]] inline constexpr const Contract *contract(std::string_view id) noexcept {
    for (const auto &entry : contracts)
        if (entry.id == id) return &entry;
    return nullptr;
}
} // namespace frog::runtime::numeric_fixed_point
