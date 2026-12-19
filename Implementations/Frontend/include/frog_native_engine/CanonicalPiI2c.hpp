#pragma once

#include "CanonicalPiGpio.hpp"

namespace frog::native_engine::pi_i2c {

using pi_gpio::Function;
using pi_gpio::Port;

inline constexpr std::string_view referenceType = R"contracts(ref<"frog.pi.i2c.device">)contracts";
inline constexpr auto errorType = pi_gpio::errorType;
inline constexpr std::string_view messagesType = R"contracts(array<cluster<"read":bool,"length":u32>>)contracts";

inline constexpr std::array openPorts{
    Port{"alias", "string", true},
    Port{"address", "u32", true},
    Port{"ten_bit", "bool", true},
    Port{"error_in", errorType, true, false},
    Port{"device_out", referenceType, false},
    Port{"status", "u32", false},
    Port{"native_errno", "i32", false},
    Port{"error_out", errorType, false},
};

inline constexpr std::array transferPorts{
    Port{"device", referenceType, true},
    Port{"messages", messagesType, true},
    Port{"data_in", "array<u8>", true, false},
    Port{"error_in", errorType, true, false},
    Port{"data_out", "array<u8>", false},
    Port{"device_out", referenceType, false},
    Port{"status", "u32", false},
    Port{"native_errno", "i32", false},
    Port{"completed_messages", "u32", false},
    Port{"completed_known", "bool", false},
    Port{"effects_possible", "bool", false},
    Port{"error_out", errorType, false},
};

inline constexpr std::array closePorts{
    Port{"device", referenceType, true},
    Port{"error_in", errorType, true, false},
    Port{"status", "u32", false},
    Port{"native_errno", "i32", false},
    Port{"error_out", errorType, false},
};

inline constexpr std::array functions{
    Function{"hardware.raspberry_pi.i2c.open", "frog.pi.i2c.open.v1", openPorts},
    Function{"hardware.raspberry_pi.i2c.transfer", "frog.pi.i2c.transfer.v1", transferPorts},
    Function{"hardware.raspberry_pi.i2c.close", "frog.pi.i2c.close.v1", closePorts},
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

} // namespace frog::native_engine::pi_i2c
