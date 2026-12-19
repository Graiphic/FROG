#pragma once

#include "CanonicalPiGpio.hpp"

namespace frog::native_engine::pi_spi {

using pi_gpio::Function;
using pi_gpio::Port;

inline constexpr std::string_view referenceType = R"contracts(ref<"frog.pi.spi.device">)contracts";
inline constexpr auto errorType = pi_gpio::errorType;
inline constexpr std::string_view segmentsType = R"contracts(array<cluster<"length":u32,"transmit":bool,"receive":bool,"speed_hz":u32,"delay_us":u16,"cs_change":bool>>)contracts";

inline constexpr std::array openPorts{
    Port{"alias", "string", true},
    Port{"error_in", errorType, true, false},
    Port{"device_out", referenceType, false},
    Port{"status", "u32", false},
    Port{"native_errno", "i32", false},
    Port{"error_out", errorType, false},
};

inline constexpr std::array configurePorts{
    Port{"device", referenceType, true},
    Port{"speed_hz", "u32", true},
    Port{"mode", "u8", true},
    Port{"bits_per_word", "u8", true},
    Port{"lsb_first", "bool", true},
    Port{"error_in", errorType, true, false},
    Port{"device_out", referenceType, false},
    Port{"configured_speed_hz", "u32", false},
    Port{"configured_mode", "u8", false},
    Port{"configured_bits_per_word", "u8", false},
    Port{"configured_lsb_first", "bool", false},
    Port{"status", "u32", false},
    Port{"native_errno", "i32", false},
    Port{"error_out", errorType, false},
};

inline constexpr std::array transferPorts{
    Port{"device", referenceType, true},
    Port{"segments", segmentsType, true},
    Port{"data_in", "array<u8>", true, false},
    Port{"error_in", errorType, true, false},
    Port{"data_out", "array<u8>", false},
    Port{"device_out", referenceType, false},
    Port{"status", "u32", false},
    Port{"native_errno", "i32", false},
    Port{"completed_bytes", "u32", false},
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
    Function{"hardware.raspberry_pi.spi.open", "frog.pi.spi.open.v1", openPorts},
    Function{"hardware.raspberry_pi.spi.configure", "frog.pi.spi.configure.v1", configurePorts},
    Function{"hardware.raspberry_pi.spi.transfer", "frog.pi.spi.transfer.v1", transferPorts},
    Function{"hardware.raspberry_pi.spi.close", "frog.pi.spi.close.v1", closePorts},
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

} // namespace frog::native_engine::pi_spi
