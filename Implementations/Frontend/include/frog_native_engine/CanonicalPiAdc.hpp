#pragma once

#include "CanonicalPiGpio.hpp"

namespace frog::native_engine::pi_adc {

using pi_gpio::Function;
using pi_gpio::Port;

inline constexpr std::array configurePorts{
    Port{"channel", "u32", true},
    Port{"data_rate", "u32", true},
    Port{"block_period_ms", "u32", true},
    Port{"samples_per_block", "u32", true},
    Port{"capacity_blocks", "u32", true},
    Port{"policy", "u32", true},
    Port{"error_in", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", true, false},
    Port{"task_out", "ref<\"frog.pi.stream.task\">", false},
    Port{"status", "cluster<\"state\":u32,\"queuedBlocks\":u32,\"queuedBytes\":u32,\"lastValue\":u32,\"nextSample\":u64,\"produced\":u64,\"read\":u64,\"accepted\":u64,\"consumed\":u64,\"overrun\":u64,\"underrun\":u64,\"rejectedWrites\":u64,\"missedPeriods\":u64,\"discarded\":u64,\"lastConsumeNs\":u64,\"lastConsumedFirstSample\":u64>", false},
    Port{"error_out", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", false},
};

inline constexpr std::array readPorts{
    Port{"task", "ref<\"frog.pi.stream.task\">", true},
    Port{"error_in", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", true, false},
    Port{"raw_codes", "array<i16>", false},
    Port{"observation_times_ns", "array<u64>", false},
    Port{"first_sample", "u64", false},
    Port{"task_out", "ref<\"frog.pi.stream.task\">", false},
    Port{"status", "cluster<\"state\":u32,\"queuedBlocks\":u32,\"queuedBytes\":u32,\"lastValue\":u32,\"nextSample\":u64,\"produced\":u64,\"read\":u64,\"accepted\":u64,\"consumed\":u64,\"overrun\":u64,\"underrun\":u64,\"rejectedWrites\":u64,\"missedPeriods\":u64,\"discarded\":u64,\"lastConsumeNs\":u64,\"lastConsumedFirstSample\":u64>", false},
    Port{"counters", "cluster<\"acquiredSamples\":u64,\"unpublishedSamples\":u64,\"evictedBlocks\":u64>", false},
    Port{"error_out", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", false},
};

inline constexpr std::array statusPorts{
    Port{"task", "ref<\"frog.pi.stream.task\">", true},
    Port{"error_in", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", true, false},
    Port{"task_out", "ref<\"frog.pi.stream.task\">", false},
    Port{"status", "cluster<\"state\":u32,\"queuedBlocks\":u32,\"queuedBytes\":u32,\"lastValue\":u32,\"nextSample\":u64,\"produced\":u64,\"read\":u64,\"accepted\":u64,\"consumed\":u64,\"overrun\":u64,\"underrun\":u64,\"rejectedWrites\":u64,\"missedPeriods\":u64,\"discarded\":u64,\"lastConsumeNs\":u64,\"lastConsumedFirstSample\":u64>", false},
    Port{"counters", "cluster<\"acquiredSamples\":u64,\"unpublishedSamples\":u64,\"evictedBlocks\":u64>", false},
    Port{"error_out", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", false},
};

inline constexpr std::array functions{
    Function{"hardware.raspberry_pi.adc.configure", "frog.pi.adc.configure.v1", configurePorts},
    Function{"hardware.raspberry_pi.adc.read", "frog.pi.adc.read.v1", readPorts},
    Function{"hardware.raspberry_pi.adc.status", "frog.pi.adc.status.v1", statusPorts},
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

} // namespace frog::native_engine::pi_adc
