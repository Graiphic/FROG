#pragma once

#include "frog_native_engine/CanonicalNumericAggregate.hpp"
#include "frog/semantics/numeric_fixed_point_contracts.hpp"

#include <algorithm>

namespace frog::native_engine {

[[nodiscard]] inline std::string_view canonicalNumericFixedPointIdentity(std::string_view id) noexcept {
    if (runtime::numeric_fixed_point::contract(id)) return id;
    if (id.starts_with("frog.studio.")) id.remove_prefix(12);
    for (const auto &entry : runtime::numeric_fixed_point::contracts)
        if (entry.catalog == id && id != "numeric.conversion.to_dbl" && id != "numeric.conversion.to_cdb")
            return entry.id;
    return {};
}

[[nodiscard]] inline bool canonicalNumericFixedPointSignatureValid(std::string_view operation,
    std::span<const CanonicalNumericAggregatePort> ports, std::string *at) {
    const auto *signature = runtime::numeric_fixed_point::contract(operation);
    if (!signature) return false;
    const auto count = signature->connectors.back().id.empty() ? 2U : 3U;
    if (ports.size() != count) return false;
    for (const auto &expected : std::span(signature->connectors).first(count)) {
        const auto match = [&](const auto &actual) {
            return actual.id == expected.id && actual.input == expected.input &&
                (!actual.input || actual.connected) &&
                (binding::fullTypeEqual(actual.type, binding::TypeRef::primitive(expected.type)) ||
                 (signature->kind == runtime::numeric_fixed_point::Kind::Convert && expected.id == "value" &&
                  binding::fullTypeEqual(actual.type, binding::TypeRef::primitive("fxp"))));
        };
        if (std::count_if(ports.begin(), ports.end(), match) != 1) {
            if (at) *at = expected.id;
            return false;
        }
    }
    return true;
}
} // namespace frog::native_engine
