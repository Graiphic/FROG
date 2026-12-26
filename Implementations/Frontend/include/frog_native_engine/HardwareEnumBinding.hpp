#pragma once

#include "frog_native_engine/FunctionBindingCatalog.hpp"
#include <string_view>

namespace frog::native_engine {
struct DiagramNode;

// The primitive type is the sole on-disk discriminator, even before wiring.
// These declarations supply no device identity, capability or session right.
namespace hardware_enum {
inline constexpr std::string_view suffix = ".enum_v1";
inline constexpr std::string_view prefix = "frog.studio.hardware.";
inline bool marked(std::string_view type) noexcept {
    return type.starts_with(prefix) && type.ends_with(suffix);
}
[[nodiscard]] bool supports(std::string_view catalogId) noexcept;
[[nodiscard]] const FunctionBindingDefinition *definition(const DiagramNode &) noexcept;
// The returned view borrows the node's catalog ID. Empty for old and invalid nodes.
[[nodiscard]] std::string_view operation(const DiagramNode &) noexcept;
}
} // namespace frog::native_engine
