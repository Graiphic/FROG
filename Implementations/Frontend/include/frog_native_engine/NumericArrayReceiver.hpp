#pragma once
#include "frog_native_engine/CanonicalNumericAggregate.hpp"

namespace frog::native_engine {

// Only for the value input of an indicator. The widget keeps its declared
// type. A recipe lowers this single branch with the explicit To ... kernel.
[[nodiscard]] inline std::optional<CanonicalNumericCoercionRecipe>
numericArrayIndicatorRecipe(const binding::TypeRef &from, const binding::TypeRef &to) {
    const auto plain = [](const binding::TypeRef &type) {
        if (type.kind != binding::TypeKind::Array || type.rank < 1 || type.rank > 16 ||
            type.children.size() != 1) return false;
        const auto &item = type.children.front();
        return item.kind == binding::TypeKind::Primitive && item.numeric() &&
            binding::fullTypeEqual(type, binding::TypeRef::array(binding::TypeRef::primitive(item.name), type.rank));
    };
    if (from.rank != to.rank || !plain(from) || !plain(to) ||
        binding::connect(from, to, binding::ConnectionPolicy::NumericImplicit).status !=
            binding::ResolutionStatus::Coercion) return std::nullopt;
    return canonicalNumericTreeCoercionRecipe(from, to);
}

} // namespace frog::native_engine
