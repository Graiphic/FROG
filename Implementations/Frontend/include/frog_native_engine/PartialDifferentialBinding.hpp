#pragma once
#include "frog_native_engine/BindingType.hpp"
#include <optional>
#include <span>
#include <string_view>
namespace frog::native_engine {
inline constexpr std::string_view niPolygonTraces =
    R"FROG(array<cluster<"X":array<f64>,"U(x, y)":array<f64>>>)FROG";
struct PartialDifferentialTypeEvidence { std::string_view portId; binding::TypeRef valueType; };
struct PartialDifferentialTypeResult { binding::TypeResolution resolution; bool complete = false; };
[[nodiscard]] bool isPartialDifferentialFunction(std::string_view id) noexcept;
[[nodiscard]] binding::TypeRef partialDifferentialProblemType(std::string_view family);
[[nodiscard]] binding::TypeRef partialDifferentialCallableType(std::string_view family);
[[nodiscard]] PartialDifferentialTypeResult resolvePartialDifferentialPort(std::string_view id, std::string_view port,
    std::span<const PartialDifferentialTypeEvidence> evidence = {});
}
