#pragma once

#include "CanonicalPiGpio.hpp"

namespace frog::native_engine::pi_stream {

using pi_gpio::Function;
using pi_gpio::Port;

inline constexpr std::string_view referenceType = R"(ref<"frog.pi.stream.task">)";
inline constexpr auto errorType = pi_gpio::errorType;
inline constexpr std::string_view snapshotType =
    R"(cluster<"state":u32,"queuedBlocks":u32,"queuedBytes":u32,"lastValue":u32,"nextSample":u64,"produced":u64,"read":u64,"accepted":u64,"consumed":u64,"overrun":u64,"underrun":u64,"rejectedWrites":u64,"missedPeriods":u64,"discarded":u64,"lastConsumeNs":u64,"lastConsumedFirstSample":u64>)";

inline constexpr std::array configurePorts{
    Port{"direction", "u32", true},
    Port{"timing", "u32", true},
    Port{"block_period_ms", "u32", true},
    Port{"samples_per_block", "u32", true},
    Port{"capacity_blocks", "u32", true},
    Port{"policy", "u32", true},
    Port{"error_in", errorType, true, false},
    Port{"task_out", referenceType, false},
    Port{"status", snapshotType, false},
    Port{"error_out", errorType, false},
};
inline constexpr std::array startPorts{
    Port{"task", referenceType, true},
    Port{"error_in", errorType, true, false},
    Port{"task_out", referenceType, false},
    Port{"status", snapshotType, false},
    Port{"error_out", errorType, false},
};
inline constexpr std::array readPorts{
    Port{"task", referenceType, true},
    Port{"error_in", errorType, true, false},
    Port{"block", "array<u32>", false},
    Port{"first_sample", "u64", false},
    Port{"timestamp_ns", "u64", false},
    Port{"task_out", referenceType, false},
    Port{"status", snapshotType, false},
    Port{"error_out", errorType, false},
};
inline constexpr std::array writePorts{
    Port{"task", referenceType, true},
    Port{"block", "array<u32>", true},
    Port{"first_sample", "u64", true},
    Port{"error_in", errorType, true, false},
    Port{"accepted_samples", "u32", false},
    Port{"task_out", referenceType, false},
    Port{"status", snapshotType, false},
    Port{"error_out", errorType, false},
};
inline constexpr std::array statusPorts{
    Port{"task", referenceType, true},
    Port{"error_in", errorType, true, false},
    Port{"task_out", referenceType, false},
    Port{"status", snapshotType, false},
    Port{"error_out", errorType, false},
};
inline constexpr std::array stopPorts{
    Port{"task", referenceType, true},
    Port{"error_in", errorType, true, false},
    Port{"task_out", referenceType, false},
    Port{"status", snapshotType, false},
    Port{"error_out", errorType, false},
};
inline constexpr std::array releasePorts{
    Port{"task", referenceType, true},
    Port{"error_in", errorType, true, false},
    Port{"error_out", errorType, false},
};

inline constexpr std::array functions{
    Function{"hardware.raspberry_pi.stream.configure", "frog.pi.stream.configure.v1", configurePorts},
    Function{"hardware.raspberry_pi.stream.start", "frog.pi.stream.start.v1", startPorts},
    Function{"hardware.raspberry_pi.stream.read", "frog.pi.stream.read.v1", readPorts},
    Function{"hardware.raspberry_pi.stream.write", "frog.pi.stream.write.v1", writePorts},
    Function{"hardware.raspberry_pi.stream.status", "frog.pi.stream.status.v1", statusPorts},
    Function{"hardware.raspberry_pi.stream.stop", "frog.pi.stream.stop.v1", stopPorts},
    Function{"hardware.raspberry_pi.stream.release", "frog.pi.stream.release.v1", releasePorts},
};

[[nodiscard]] constexpr const Function *findAuthored(std::string_view id) noexcept {
    constexpr std::string_view prefix = "frog.studio.";
    if (id.starts_with(prefix)) id.remove_prefix(prefix.size());
    for (const auto &function : functions)
        if (function.catalogId == id) return &function;
    return nullptr;
}

[[nodiscard]] constexpr const Function *findOperation(std::string_view id) noexcept {
    for (const auto &function : functions)
        if (function.operationId == id) return &function;
    return nullptr;
}

} // namespace frog::native_engine::pi_stream
