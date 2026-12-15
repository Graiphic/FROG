#pragma once

#include <array>
#include <span>
#include <string_view>

namespace frog::native_engine::pi_gpio {

struct Port {
    std::string_view id;
    std::string_view type;
    bool input;
    bool required = true;
};

inline constexpr std::string_view referenceType = R"(ref<"frog.pi.gpio">)";
inline constexpr std::string_view errorType = R"(cluster<"status":bool,"code":i32,"source":string>)";
inline constexpr std::string_view eventType =
    R"(cluster<"ready":bool,"edge":u32,"offset":u32,"timestampNs":u64,"requestSequence":u32,"lineSequence":u32>)";

inline constexpr Port errorIn{"error_in", errorType, true, false};
inline constexpr Port errorOut{"error_out", errorType, false};
inline constexpr Port referenceIn{"gpio", referenceType, true};
inline constexpr Port referenceOut{"gpio_out", referenceType, false};
inline constexpr Port valueIn{"value", "bool", true};
inline constexpr Port valueOut{"value", "bool", false};
inline constexpr Port eventOut{"event", eventType, false};

inline constexpr std::array openPorts{
    Port{"alias", "string", true}, Port{"output", "bool", true}, errorIn, referenceOut, errorOut,
};
inline constexpr std::array readPorts{referenceIn, errorIn, valueOut, referenceOut, errorOut};
inline constexpr std::array writePorts{referenceIn, valueIn, errorIn, referenceOut, errorOut};
inline constexpr std::array pollPorts{referenceIn, errorIn, eventOut, referenceOut, errorOut};
inline constexpr std::array closePorts{referenceIn, errorIn, errorOut};

struct Function {
    std::string_view catalogId;
    std::string_view operationId;
    std::span<const Port> ports;

    [[nodiscard]] constexpr const Port *findPort(std::string_view id, bool input) const noexcept {
        for (const auto &port : ports)
            if (port.id == id && port.input == input) return &port;
        return nullptr;
    }
};

inline constexpr std::array functions{
    Function{"hardware.raspberry_pi.gpio.open", "frog.pi.gpio.open.v1", openPorts},
    Function{"hardware.raspberry_pi.gpio.read", "frog.pi.gpio.read.v1", readPorts},
    Function{"hardware.raspberry_pi.gpio.write", "frog.pi.gpio.write.v1", writePorts},
    Function{"hardware.raspberry_pi.gpio.poll_edge", "frog.pi.gpio.poll-edge.v1", pollPorts},
    Function{"hardware.raspberry_pi.gpio.close", "frog.pi.gpio.close.v1", closePorts},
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

} // namespace frog::native_engine::pi_gpio
