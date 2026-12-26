#pragma once
#include "frog_native_engine/CollectionAuthoringState.hpp"

namespace frog::native_engine {
// Match the original Map key or Set element, not its formatted preview.
[[nodiscard]] std::optional<std::size_t> correspondingCollectionEntry(
    const CollectionAuthoringState &before, std::size_t index,
    const CollectionAuthoringState &after);
}
