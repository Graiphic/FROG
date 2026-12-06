#pragma once

#include <array>
#include <string_view>

namespace frog::runtime::numeric_fixed_point {

enum class Kind { Convert, FromI8, ToI8, Include, Remove, Clear };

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
    {Kind::ToI8, "numeric.fixed_point.cast_to_i8", "frog.studio.numeric.fixed_point.cast_to_i8.v1",
        {{{"value", "fxp", true}, {"result", "i8"}, {}}}},
    {Kind::Include, "numeric.fixed_point.include_overflow", "frog.studio.numeric.fixed_point.include_overflow.v1",
        {{{"value", "fxp", true}, {"overflow", "bool", true}, {"result", "fxp"}}}},
    {Kind::Remove, "numeric.fixed_point.remove_overflow", "frog.studio.numeric.fixed_point.remove_overflow.v1",
        {{{"value", "fxp", true}, {"result", "fxp"}, {"overflow", "bool"}}}},
    {Kind::Clear, "numeric.fixed_point.clear_overflow", "frog.studio.numeric.fixed_point.clear_overflow.v1",
        {{{"value", "fxp", true}, {"result", "fxp"}, {"overflow", "bool"}}}}
};

[[nodiscard]] inline constexpr const Contract *contract(std::string_view id) noexcept {
    for (const auto &entry : contracts)
        if (entry.id == id) return &entry;
    return nullptr;
}
} // namespace frog::runtime::numeric_fixed_point
