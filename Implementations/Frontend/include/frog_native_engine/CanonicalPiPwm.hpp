#pragma once

#include "CanonicalPiGpio.hpp"

namespace frog::native_engine::pi_pwm {

using pi_gpio::Function;
using pi_gpio::Port;

inline constexpr std::string_view referenceType = R"contracts(ref<"frog.pi.pwm.channel">)contracts";
inline constexpr auto errorType = pi_gpio::errorType;
inline constexpr std::array openPorts{
    Port{"alias", "string", true},
    Port{"mode", "u8", true},
    Port{"error_in", errorType, true, false},
    Port{"channel_out", referenceType, false},
    Port{"status", "u32", false},
    Port{"native_errno", "i32", false},
    Port{"effects_possible", "bool", false},
    Port{"error_out", errorType, false},
};

inline constexpr std::array configurePorts{
    Port{"channel", referenceType, true},
    Port{"period_ns", "u64", true},
    Port{"pulse_ns", "u64", true},
    Port{"inverted", "bool", true},
    Port{"error_in", errorType, true, false},
    Port{"channel_out", referenceType, false},
    Port{"actual_period_ns", "u64", false},
    Port{"actual_pulse_ns", "u64", false},
    Port{"actual_mode", "u8", false},
    Port{"actual_inverted", "bool", false},
    Port{"enabled", "bool", false},
    Port{"configured", "bool", false},
    Port{"status", "u32", false},
    Port{"native_errno", "i32", false},
    Port{"effects_possible", "bool", false},
    Port{"error_out", errorType, false},
};

inline constexpr std::array startPorts{
    Port{"channel", referenceType, true},
    Port{"error_in", errorType, true, false},
    Port{"channel_out", referenceType, false},
    Port{"actual_period_ns", "u64", false},
    Port{"actual_pulse_ns", "u64", false},
    Port{"actual_mode", "u8", false},
    Port{"actual_inverted", "bool", false},
    Port{"enabled", "bool", false},
    Port{"configured", "bool", false},
    Port{"status", "u32", false},
    Port{"native_errno", "i32", false},
    Port{"effects_possible", "bool", false},
    Port{"error_out", errorType, false},
};

inline constexpr std::array modifyPorts{
    Port{"channel", referenceType, true},
    Port{"pulse_ns", "u64", true},
    Port{"error_in", errorType, true, false},
    Port{"channel_out", referenceType, false},
    Port{"actual_period_ns", "u64", false},
    Port{"actual_pulse_ns", "u64", false},
    Port{"actual_mode", "u8", false},
    Port{"actual_inverted", "bool", false},
    Port{"enabled", "bool", false},
    Port{"configured", "bool", false},
    Port{"status", "u32", false},
    Port{"native_errno", "i32", false},
    Port{"effects_possible", "bool", false},
    Port{"error_out", errorType, false},
};

inline constexpr std::array read_configurationPorts{
    Port{"channel", referenceType, true},
    Port{"error_in", errorType, true, false},
    Port{"channel_out", referenceType, false},
    Port{"actual_period_ns", "u64", false},
    Port{"actual_pulse_ns", "u64", false},
    Port{"actual_mode", "u8", false},
    Port{"actual_inverted", "bool", false},
    Port{"enabled", "bool", false},
    Port{"configured", "bool", false},
    Port{"status", "u32", false},
    Port{"native_errno", "i32", false},
    Port{"effects_possible", "bool", false},
    Port{"error_out", errorType, false},
};

inline constexpr std::array stopPorts{
    Port{"channel", referenceType, true},
    Port{"error_in", errorType, true, false},
    Port{"channel_out", referenceType, false},
    Port{"status", "u32", false},
    Port{"native_errno", "i32", false},
    Port{"effects_possible", "bool", false},
    Port{"error_out", errorType, false},
};

inline constexpr std::array closePorts{
    Port{"channel", referenceType, true},
    Port{"error_in", errorType, true, false},
    Port{"status", "u32", false},
    Port{"native_errno", "i32", false},
    Port{"effects_possible", "bool", false},
    Port{"error_out", errorType, false},
};

inline constexpr std::array functions{
    Function{"hardware.raspberry_pi.pwm.open", "frog.pi.pwm.open.v1", openPorts},
    Function{"hardware.raspberry_pi.pwm.configure", "frog.pi.pwm.configure.v1", configurePorts},
    Function{"hardware.raspberry_pi.pwm.start", "frog.pi.pwm.start.v1", startPorts},
    Function{"hardware.raspberry_pi.pwm.modify", "frog.pi.pwm.modify.v1", modifyPorts},
    Function{"hardware.raspberry_pi.pwm.read_configuration", "frog.pi.pwm.read_configuration.v1", read_configurationPorts},
    Function{"hardware.raspberry_pi.pwm.stop", "frog.pi.pwm.stop.v1", stopPorts},
    Function{"hardware.raspberry_pi.pwm.close", "frog.pi.pwm.close.v1", closePorts},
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

} // namespace frog::native_engine::pi_pwm
