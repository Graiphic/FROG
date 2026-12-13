// SPDX-License-Identifier: Apache-2.0
#include "frog_native_engine/ArrayCapacity.hpp"

namespace frog::native_engine {

#ifdef FROG_FRONTEND_HOST_ARRAY_BUDGET
std::uint64_t hostArrayAvailableBytes() noexcept;
#endif

bool arrayAllocationFits(std::size_t count, std::size_t bytesPerElement,
    std::size_t extraBytes) noexcept {
#ifdef FROG_FRONTEND_HOST_ARRAY_BUDGET
    const auto available = hostArrayAvailableBytes();
#else
    // A standalone parser has no host. Document and decoded-word limits
    // still apply independently of the addressable size checked here.
    constexpr auto available = (std::numeric_limits<std::size_t>::max)();
#endif
    return arrayAllocationFitsBudget(count, bytesPerElement, extraBytes, available);
}

} // namespace frog::native_engine
