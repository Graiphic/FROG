#pragma once

#include "CanonicalPiGpio.hpp"

namespace frog::native_engine::pi_board {

using pi_gpio::Function;
using pi_gpio::Port;

inline constexpr std::array infoPorts{
    Port{"error_in", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", true, false},
    Port{"model", "string", false},
    Port{"revision", "u32", false},
    Port{"observed_ns", "u64", false},
    Port{"error_out", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", false},
};

inline constexpr std::array supplyPorts{
    Port{"error_in", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", true, false},
    Port{"input_v", "f64", false},
    Port{"observed_ns", "u64", false},
    Port{"error_out", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", false},
};

inline constexpr std::array power_limitPorts{
    Port{"error_in", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", true, false},
    Port{"max_current_ma", "u32", false},
    Port{"observed_ns", "u64", false},
    Port{"error_out", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", false},
};

inline constexpr std::array usb_powerPorts{
    Port{"error_in", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", true, false},
    Port{"high_limit", "bool", false},
    Port{"over_current_at_boot", "bool", false},
    Port{"observed_ns", "u64", false},
    Port{"error_out", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", false},
};

inline constexpr std::array resetPorts{
    Port{"error_in", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", true, false},
    Port{"reset_event", "u32", false},
    Port{"observed_ns", "u64", false},
    Port{"error_out", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", false},
};

inline constexpr std::array railPorts{
    Port{"rail", "string", true},
    Port{"error_in", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", true, false},
    Port{"voltage_v", "f64", false},
    Port{"current_a", "f64", false},
    Port{"rail_power_w", "f64", false},
    Port{"observed_ns", "u64", false},
    Port{"error_out", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", false},
};

inline constexpr std::array alertsPorts{
    Port{"error_in", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", true, false},
    Port{"undervoltage", "bool", false},
    Port{"frequency_capped", "bool", false},
    Port{"throttled", "bool", false},
    Port{"soft_limit", "bool", false},
    Port{"had_undervoltage", "bool", false},
    Port{"had_frequency_cap", "bool", false},
    Port{"had_throttling", "bool", false},
    Port{"had_soft_limit", "bool", false},
    Port{"raw_flags", "u32", false},
    Port{"observed_ns", "u64", false},
    Port{"error_out", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", false},
};

inline constexpr std::array socPorts{
    Port{"error_in", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", true, false},
    Port{"temperature_c", "f64", false},
    Port{"observed_ns", "u64", false},
    Port{"error_out", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", false},
};

inline constexpr std::array pmicPorts{
    Port{"error_in", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", true, false},
    Port{"temperature_c", "f64", false},
    Port{"observed_ns", "u64", false},
    Port{"error_out", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", false},
};

inline constexpr std::array clockPorts{
    Port{"clock", "string", true},
    Port{"error_in", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", true, false},
    Port{"frequency_hz", "u64", false},
    Port{"observed_ns", "u64", false},
    Port{"error_out", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", false},
};

inline constexpr std::array fanPorts{
    Port{"error_in", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", true, false},
    Port{"speed_rpm", "u32", false},
    Port{"observed_ns", "u64", false},
    Port{"error_out", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", false},
};

inline constexpr std::array batteryPorts{
    Port{"error_in", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", true, false},
    Port{"battery_v", "f64", false},
    Port{"observed_ns", "u64", false},
    Port{"error_out", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", false},
};

inline constexpr std::array rtcPorts{
    Port{"error_in", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", true, false},
    Port{"unix_s", "u64", false},
    Port{"observed_ns", "u64", false},
    Port{"error_out", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", false},
};

inline constexpr std::array systemPorts{
    Port{"error_in", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", true, false},
    Port{"uptime_s", "f64", false},
    Port{"ram_total_bytes", "u64", false},
    Port{"ram_available_bytes", "u64", false},
    Port{"observed_ns", "u64", false},
    Port{"error_out", "cluster<\"status\":bool,\"code\":i32,\"source\":string>", false},
};

inline constexpr std::array functions{
    Function{"hardware.raspberry_pi.board.info", "frog.pi.board.info.v1", infoPorts},
    Function{"hardware.raspberry_pi.board.supply", "frog.pi.board.supply.v1", supplyPorts},
    Function{"hardware.raspberry_pi.board.power_limit", "frog.pi.board.power_limit.v1", power_limitPorts},
    Function{"hardware.raspberry_pi.board.usb_power", "frog.pi.board.usb_power.v1", usb_powerPorts},
    Function{"hardware.raspberry_pi.board.reset", "frog.pi.board.reset.v1", resetPorts},
    Function{"hardware.raspberry_pi.board.rail", "frog.pi.board.rail.v1", railPorts},
    Function{"hardware.raspberry_pi.board.alerts", "frog.pi.board.alerts.v1", alertsPorts},
    Function{"hardware.raspberry_pi.board.soc", "frog.pi.board.soc.v1", socPorts},
    Function{"hardware.raspberry_pi.board.pmic", "frog.pi.board.pmic.v1", pmicPorts},
    Function{"hardware.raspberry_pi.board.clock", "frog.pi.board.clock.v1", clockPorts},
    Function{"hardware.raspberry_pi.board.fan", "frog.pi.board.fan.v1", fanPorts},
    Function{"hardware.raspberry_pi.board.battery", "frog.pi.board.battery.v1", batteryPorts},
    Function{"hardware.raspberry_pi.board.rtc", "frog.pi.board.rtc.v1", rtcPorts},
    Function{"hardware.raspberry_pi.board.system", "frog.pi.board.system.v1", systemPorts},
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

} // namespace frog::native_engine::pi_board
