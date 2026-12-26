#pragma once

#include "CanonicalPiGpio.hpp"

namespace frog::native_engine::daq {

using pi_gpio::Function;
using pi_gpio::Port;
using pi_gpio::errorIn;
using pi_gpio::errorOut;

// A selection names a portable project requirement. Only the bound station can
// resolve it and create a live reference. DI, DO, AI and AO have distinct nominal types.
inline constexpr std::string_view inputType = R"(ref<"graiphic.daq.input">)";
inline constexpr std::string_view outputType = R"(ref<"graiphic.daq.output">)";
inline constexpr std::string_view aiType = R"(ref<"graiphic.daq.ai">)";
inline constexpr std::string_view aoType = R"(ref<"graiphic.daq.ao">)";
inline constexpr Port aiIn{"task_in", aiType, true};
inline constexpr Port aiOut{"task_out", aiType, false};
inline constexpr Port aoIn{"task_in", aoType, true};
inline constexpr Port aoOut{"task_out", aoType, false};
inline constexpr Port selection{"selection", "string", true};
inline constexpr Port diIn{"task_in", inputType, true};
inline constexpr Port diOut{"task_out", inputType, false};
inline constexpr Port doIn{"task_in", outputType, true};
inline constexpr Port doOut{"task_out", outputType, false};

inline constexpr std::array taskDi{selection, errorIn, diOut, errorOut};
inline constexpr std::array taskDo{selection, errorIn, doOut, errorOut};
inline constexpr std::array controlDi{diIn, errorIn, diOut, errorOut};
inline constexpr std::array controlDo{doIn, errorIn, doOut, errorOut};
inline constexpr std::array readEdges{diIn, errorIn, diOut, Port{"delta", "u32", false}, errorOut};
inline constexpr std::array readLevel{diIn, errorIn, diOut, Port{"data", "bool", false}, errorOut};
inline constexpr std::array writeLine{doIn, Port{"data", "bool", true}, errorIn, doOut, errorOut};
inline constexpr std::array clearDi{diIn, errorIn, errorOut};
inline constexpr std::array clearDo{doIn, errorIn, errorOut};

inline constexpr std::array taskAi{selection, errorIn, aiOut, errorOut};
inline constexpr std::array taskAo{selection, errorIn, aoOut, errorOut};
inline constexpr std::array controlAi{aiIn, errorIn, aiOut, errorOut};
inline constexpr std::array controlAo{aoIn, errorIn, aoOut, errorOut};
inline constexpr std::array readAi{
    aiIn, errorIn, aiOut, Port{"data", "f64", false},
    Port{"raw", "f64", false}, Port{"valid", "bool", false}, Port{"done", "bool", false}, Port{"time", "f64", false}, errorOut};
inline constexpr std::array writeAo{
    aoIn, Port{"data", "f64", true}, errorIn, aoOut,
    Port{"raw", "f64", false}, Port{"valid", "bool", false}, Port{"done", "bool", false}, Port{"time", "f64", false}, errorOut};
inline constexpr std::array clearAi{aiIn, errorIn, errorOut};
inline constexpr std::array clearAo{aoIn, errorIn, errorOut};
inline constexpr std::array scaleAi{
    aiIn, Port{"low", "f64", true}, Port{"high", "f64", true}, Port{"unit", "string", true},
    errorIn, aiOut, errorOut};
inline constexpr std::array scaleAo{
    aoIn, Port{"low", "f64", true}, Port{"high", "f64", true}, Port{"unit", "string", true},
    errorIn, aoOut, errorOut};
inline constexpr std::array timingAi{
    aiIn, Port{"mode", "u32", true}, Port{"hz", "u32", true}, Port{"count", "u32", true},
    errorIn, aiOut, errorOut};
inline constexpr std::array timingAo{
    aoIn, Port{"mode", "u32", true}, Port{"hz", "u32", true}, Port{"count", "u32", true},
    errorIn, aoOut, errorOut};
inline constexpr std::array triggerAi{
    aiIn, Port{"edge", "u32", true}, Port{"threshold", "f64", true}, errorIn,
    aiOut, errorOut};
inline constexpr std::array triggerAo{
    aoIn, Port{"edge", "u32", true}, Port{"threshold", "f64", true}, errorIn,
    aoOut, errorOut};

inline constexpr std::array functions{
    Function{"hardware.daq.task.di", "frog.daq.task.di.v1", taskDi},
    Function{"hardware.daq.task.do", "frog.daq.task.do.v1", taskDo},
    Function{"hardware.daq.start.di", "frog.daq.start.di.v1", controlDi},
    Function{"hardware.daq.start.do", "frog.daq.start.do.v1", controlDo},
    Function{"hardware.daq.read.edges", "frog.daq.read.edges.v1", readEdges},
    Function{"hardware.daq.read.level", "frog.daq.read.level.v1", readLevel},
    Function{"hardware.daq.write.line", "frog.daq.write.line.v1", writeLine},
    Function{"hardware.daq.stop.di", "frog.daq.stop.di.v1", controlDi},
    Function{"hardware.daq.stop.do", "frog.daq.stop.do.v1", controlDo},
    Function{"hardware.daq.clear.di", "frog.daq.clear.di.v1", clearDi},
    Function{"hardware.daq.clear.do", "frog.daq.clear.do.v1", clearDo},
    Function{"hardware.daq.task.ai", "frog.daq.task.ai.v1", taskAi},
    Function{"hardware.daq.task.ao", "frog.daq.task.ao.v1", taskAo},
    Function{"hardware.daq.start.ai", "frog.daq.start.ai.v1", controlAi},
    Function{"hardware.daq.start.ao", "frog.daq.start.ao.v1", controlAo},
    Function{"hardware.daq.read.ai", "frog.daq.read.ai.v1", readAi},
    Function{"hardware.daq.write.ao", "frog.daq.write.ao.v1", writeAo},
    Function{"hardware.daq.stop.ai", "frog.daq.stop.ai.v1", controlAi},
    Function{"hardware.daq.stop.ao", "frog.daq.stop.ao.v1", controlAo},
    Function{"hardware.daq.clear.ai", "frog.daq.clear.ai.v1", clearAi},
    Function{"hardware.daq.clear.ao", "frog.daq.clear.ao.v1", clearAo},
    Function{"hardware.daq.scale.ai", "frog.daq.scale.ai.v1", scaleAi},
    Function{"hardware.daq.scale.ao", "frog.daq.scale.ao.v1", scaleAo},
    Function{"hardware.daq.timing.ai", "frog.daq.timing.ai.v1", timingAi},
    Function{"hardware.daq.timing.ao", "frog.daq.timing.ao.v1", timingAo},
    Function{"hardware.daq.trigger.ai", "frog.daq.trigger.ai.v1", triggerAi},
    Function{"hardware.daq.trigger.ao", "frog.daq.trigger.ao.v1", triggerAo},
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

} // namespace frog::native_engine::daq
