#pragma once

#include "CanonicalPiGpio.hpp"

namespace frog::native_engine::pi_serial {

using pi_gpio::Function;
using pi_gpio::Port;

inline constexpr std::string_view referenceType = R"contracts(ref<"frog.pi.serial.port">)contracts";
inline constexpr auto errorType = pi_gpio::errorType;

inline constexpr std::array openPorts{
    Port{"alias", "string", true},
    Port{"baud", "u32", true},
    Port{"data_bits", "u32", true},
    Port{"parity", "u32", true},
    Port{"stop_bits", "u32", true},
    Port{"flow_control", "u32", true},
    Port{"error_in", errorType, true, false},
    Port{"port_out", referenceType, false},
    Port{"status", "u32", false},
    Port{"native_errno", "i32", false},
    Port{"error_out", errorType, false},
};
inline constexpr std::array configurePorts{
    Port{"port", referenceType, true},
    Port{"baud", "u32", true},
    Port{"data_bits", "u32", true},
    Port{"parity", "u32", true},
    Port{"stop_bits", "u32", true},
    Port{"flow_control", "u32", true},
    Port{"error_in", errorType, true, false},
    Port{"port_out", referenceType, false},
    Port{"status", "u32", false},
    Port{"native_errno", "i32", false},
    Port{"error_out", errorType, false},
};
inline constexpr std::array readPorts{
    Port{"port", referenceType, true},
    Port{"limit", "u32", true},
    Port{"delimiter", "array<u8>", true, false},
    Port{"timeout_ms", "u32", true},
    Port{"error_in", errorType, true, false},
    Port{"data", "array<u8>", false},
    Port{"port_out", referenceType, false},
    Port{"status", "u32", false},
    Port{"native_errno", "i32", false},
    Port{"error_out", errorType, false},
};
inline constexpr std::array writePorts{
    Port{"port", referenceType, true},
    Port{"data", "array<u8>", true},
    Port{"timeout_ms", "u32", true},
    Port{"error_in", errorType, true, false},
    Port{"accepted_bytes", "u32", false},
    Port{"port_out", referenceType, false},
    Port{"status", "u32", false},
    Port{"native_errno", "i32", false},
    Port{"error_out", errorType, false},
};
inline constexpr std::array availablePorts{
    Port{"port", referenceType, true},
    Port{"error_in", errorType, true, false},
    Port{"bytes_available", "u32", false},
    Port{"port_out", referenceType, false},
    Port{"status", "u32", false},
    Port{"native_errno", "i32", false},
    Port{"error_out", errorType, false},
};
inline constexpr std::array closePorts{
    Port{"port", referenceType, true},
    Port{"error_in", errorType, true, false},
    Port{"status", "u32", false},
    Port{"native_errno", "i32", false},
    Port{"error_out", errorType, false},
};

inline constexpr std::array functions{
    Function{"hardware.raspberry_pi.serial.open", "frog.pi.serial.open.v1", openPorts},
    Function{"hardware.raspberry_pi.serial.configure", "frog.pi.serial.configure.v1", configurePorts},
    Function{"hardware.raspberry_pi.serial.read", "frog.pi.serial.read.v1", readPorts},
    Function{"hardware.raspberry_pi.serial.write", "frog.pi.serial.write.v1", writePorts},
    Function{"hardware.raspberry_pi.serial.available", "frog.pi.serial.available.v1", availablePorts},
    Function{"hardware.raspberry_pi.serial.close", "frog.pi.serial.close.v1", closePorts},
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

} // namespace frog::native_engine::pi_serial
