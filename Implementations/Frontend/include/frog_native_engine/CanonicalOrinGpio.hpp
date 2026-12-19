#pragma once

#include "frog_native_engine/BindingType.hpp"
#include "frog_native_engine/CanonicalObjectReferenceDescriptor.hpp"
#include <array>
#include <span>
#include <string_view>

namespace frog::native_engine::orin_gpio {

inline binding::TypeRef gpioDirectionType() {
    auto t = binding::TypeRef::enumeration("jetson.orin.gpio.direction", binding::TypeRef::primitive("u16"));
    t.choiceKind = binding::ChoiceKind::Enum;
    t.choices = {{"in","In",0}, {"out","Out",1}};
    return t;
}

inline binding::TypeRef flowDirectionType() {
    auto t = binding::TypeRef::enumeration("jetson.orin.stream.direction", binding::TypeRef::primitive("u16"));
    t.choiceKind = binding::ChoiceKind::Enum;
    t.choices = {{"pc-to-target","PC to target",0}, {"target-to-pc","Target to PC",1}};
    return t;
}

struct Port {
    std::string_view id;
    std::string_view type;
    bool input;
    bool required = true;
};

inline constexpr std::array target_identifyPorts{
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"profile", R"type(cluster<"name":string,"model":string,"mode":string,"instance":string,"time_ms":u32,"physical":bool>)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array target_enumeratePorts{
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"resources", R"type(array<cluster<"alias":string,"provider":string,"simulated":bool,"reserved":bool,"owner":string>,rank=1>)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array target_capabilitiesPorts{
    Port{"alias", R"type(string)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"supported", R"type(array<string,rank=1>)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array target_clockPorts{
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"time_ms", R"type(u32)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array gpio_openPorts{
    Port{"alias", R"type(string)type", true, true},
    Port{"direction", R"type(enum<jetson.orin.gpio.direction,u16>)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref", R"type(ref<"frog.jetson_orin.gpio">)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array gpio_writePorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.gpio">)type", true, true},
    Port{"value", R"type(bool)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array gpio_readPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.gpio">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"value", R"type(bool)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array gpio_edgePorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.gpio">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"edge", R"type(cluster<"present":bool,"rising":bool,"time_ms":u32,"lost":u64>)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array gpio_closePorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.gpio">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array i2c_openPorts{
    Port{"alias", R"type(string)type", true, true},
    Port{"address", R"type(u8)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref", R"type(ref<"frog.jetson_orin.i2c">)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array i2c_transferPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.i2c">)type", true, true},
    Port{"tx", R"type(array<u8,rank=1>)type", true, true},
    Port{"count", R"type(u32)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"rx", R"type(array<u8,rank=1>)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array i2c_closePorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.i2c">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array spi_openPorts{
    Port{"alias", R"type(string)type", true, true},
    Port{"mode", R"type(u8)type", true, true},
    Port{"clock_hz", R"type(u32)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref", R"type(ref<"frog.jetson_orin.spi">)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array spi_transferPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.spi">)type", true, true},
    Port{"tx", R"type(array<u8,rank=1>)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"rx", R"type(array<u8,rank=1>)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array spi_closePorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.spi">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array uart_openPorts{
    Port{"alias", R"type(string)type", true, true},
    Port{"baud", R"type(u32)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref", R"type(ref<"frog.jetson_orin.uart">)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array uart_writePorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.uart">)type", true, true},
    Port{"data", R"type(array<u8,rank=1>)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"accepted", R"type(u32)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array uart_availablePorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.uart">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"count", R"type(u32)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array uart_readPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.uart">)type", true, true},
    Port{"count", R"type(u32)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"data", R"type(array<u8,rank=1>)type", false, true},
    Port{"complete", R"type(bool)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array uart_read_untilPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.uart">)type", true, true},
    Port{"delimiter", R"type(u8)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"data", R"type(array<u8,rank=1>)type", false, true},
    Port{"complete", R"type(bool)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array uart_closePorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.uart">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array pwm_openPorts{
    Port{"alias", R"type(string)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref", R"type(ref<"frog.jetson_orin.pwm">)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array pwm_setPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.pwm">)type", true, true},
    Port{"frequency_hz", R"type(u32)type", true, true},
    Port{"duty", R"type(f64)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array pwm_readPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.pwm">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"frequency_hz", R"type(u32)type", false, true},
    Port{"duty", R"type(f64)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array pwm_closePorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.pwm">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array can_openPorts{
    Port{"alias", R"type(string)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref", R"type(ref<"frog.jetson_orin.can">)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array can_sendPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.can">)type", true, true},
    Port{"identifier", R"type(u32)type", true, true},
    Port{"data", R"type(array<u8,rank=1>)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array can_receivePorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.can">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"frame", R"type(cluster<"present":bool,"identifier":u32,"data":array<u8,rank=1>,"time_ms":u32>)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array can_closePorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.can">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array analog_openPorts{
    Port{"alias", R"type(string)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref", R"type(ref<"frog.jetson_orin.analog">)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array analog_writePorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.analog">)type", true, true},
    Port{"volts", R"type(f64)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array analog_readPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.analog">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"raw", R"type(u32)type", false, true},
    Port{"volts", R"type(f64)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array analog_closePorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.analog">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array audio_openPorts{
    Port{"alias", R"type(string)type", true, true},
    Port{"sample_rate", R"type(u32)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref", R"type(ref<"frog.jetson_orin.audio">)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array audio_writePorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.audio">)type", true, true},
    Port{"samples", R"type(array<i16,rank=1>)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"accepted", R"type(u32)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array audio_readPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.audio">)type", true, true},
    Port{"count", R"type(u32)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"samples", R"type(array<i16,rank=1>)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array audio_closePorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.audio">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array stream_openPorts{
    Port{"alias", R"type(string)type", true, true},
    Port{"direction", R"type(enum<jetson.orin.stream.direction,u16>)type", true, true},
    Port{"capacity", R"type(u32)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref", R"type(ref<"frog.jetson_orin.stream">)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array stream_startPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.stream">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array stream_writePorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.stream">)type", true, true},
    Port{"samples", R"type(array<u32,rank=1>)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"accepted", R"type(u32)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array stream_readPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.stream">)type", true, true},
    Port{"count", R"type(u32)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"samples", R"type(array<u32,rank=1>)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array stream_statusPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.stream">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"status", R"type(cluster<"active":bool,"capacity":u32,"queued":u32,"accepted":u64,"rejected":u64>)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array stream_stopPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.stream">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array stream_closePorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.stream">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array camera_openPorts{
    Port{"alias", R"type(string)type", true, true},
    Port{"width", R"type(u32)type", true, true},
    Port{"height", R"type(u32)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref", R"type(ref<"frog.jetson_orin.camera">)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array camera_capturePorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.camera">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"frame", R"type(cluster<"format":string,"width":u32,"height":u32,"stride":u32,"data":array<u8,rank=1>,"sequence":u32,"time_ms":u32>)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array camera_closePorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.camera">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array vision_thresholdPorts{
    Port{"frame", R"type(cluster<"format":string,"width":u32,"height":u32,"stride":u32,"data":array<u8,rank=1>,"sequence":u32,"time_ms":u32>)type", true, true},
    Port{"level", R"type(u8)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"frame_out", R"type(cluster<"format":string,"width":u32,"height":u32,"stride":u32,"data":array<u8,rank=1>,"sequence":u32,"time_ms":u32>)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array vision_to_tensorPorts{
    Port{"frame", R"type(cluster<"format":string,"width":u32,"height":u32,"stride":u32,"data":array<u8,rank=1>,"sequence":u32,"time_ms":u32>)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"tensor", R"type(cluster<"dtype":string,"shape":array<u32,rank=1>,"data":array<f64,rank=1>>)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array vision_acceleratorsPorts{
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"backends", R"type(array<string,rank=1>)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array compute_openPorts{
    Port{"alias", R"type(string)type", true, true},
    Port{"length", R"type(u32)type", true, true},
    Port{"backend", R"type(string)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref", R"type(ref<"frog.jetson_orin.compute">)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array compute_uploadPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.compute">)type", true, true},
    Port{"values", R"type(array<f64,rank=1>)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array compute_submitPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.compute">)type", true, true},
    Port{"factor", R"type(f64)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ticket", R"type(u32)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array compute_waitPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.compute">)type", true, true},
    Port{"ticket", R"type(u32)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array compute_downloadPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.compute">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"values", R"type(array<f64,rank=1>)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array compute_closePorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.compute">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array inference_openPorts{
    Port{"alias", R"type(string)type", true, true},
    Port{"model", R"type(string)type", true, true},
    Port{"backend", R"type(string)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref", R"type(ref<"frog.jetson_orin.inference">)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array inference_runPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.inference">)type", true, true},
    Port{"tensor", R"type(cluster<"dtype":string,"shape":array<u32,rank=1>,"data":array<f64,rank=1>>)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"scores", R"type(array<f64,rank=1>)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array inference_closePorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.inference">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array monitor_openPorts{
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"time_ms", R"type(u32)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array monitor_refreshPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"time_ms", R"type(u32)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array monitor_identityPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"model", R"type(string)type", false, true},
    Port{"simulated", R"type(bool)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array monitor_uptimePorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"seconds", R"type(f64)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array monitor_capabilitiesPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"sensors", R"type(array<string,rank=1>)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array monitor_closePorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array power_railsPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"rails", R"type(array<string,rank=1>)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array power_readPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"rail", R"type(string)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"volts", R"type(f64)type", false, true},
    Port{"amps", R"type(f64)type", false, true},
    Port{"watts", R"type(f64)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array power_energyPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"rail", R"type(string)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"joules", R"type(f64)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array power_modePorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"profile", R"type(string)type", false, true},
    Port{"budget_w", R"type(f64)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array power_eventsPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"low_voltage", R"type(bool)type", false, true},
    Port{"overcurrent", R"type(bool)type", false, true},
    Port{"occurrences", R"type(u32)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array thermal_zonesPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"zones", R"type(array<string,rank=1>)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array thermal_readPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"zone", R"type(string)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"celsius", R"type(f64)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array thermal_fanPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"rpm", R"type(u32)type", false, true},
    Port{"duty_percent", R"type(f64)type", false, true},
    Port{"stalled", R"type(bool)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array thermal_limitsPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"thermal", R"type(bool)type", false, true},
    Port{"electrical", R"type(bool)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array performance_coresPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"count", R"type(u32)type", false, true},
    Port{"online", R"type(u32)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array performance_cpuPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"core", R"type(u32)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"online", R"type(bool)type", false, true},
    Port{"load_percent", R"type(f64)type", false, true},
    Port{"clock_mhz", R"type(f64)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array performance_gpuPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"load_percent", R"type(f64)type", false, true},
    Port{"clocks_mhz", R"type(array<f64,rank=1>)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array performance_emcPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"load_percent", R"type(f64)type", false, true},
    Port{"clock_mhz", R"type(f64)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array performance_enginesPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"engines", R"type(array<string,rank=1>)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array performance_enginePorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"engine", R"type(string)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"active", R"type(bool)type", false, true},
    Port{"clock_mhz", R"type(f64)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array system_memoryPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"total_mib", R"type(u32)type", false, true},
    Port{"used_mib", R"type(u32)type", false, true},
    Port{"available_mib", R"type(u32)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array system_swapPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"total_mib", R"type(u32)type", false, true},
    Port{"used_mib", R"type(u32)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array system_storagePorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"total_mib", R"type(u32)type", false, true},
    Port{"available_mib", R"type(u32)type", false, true},
    Port{"read_only", R"type(bool)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array system_networkPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"link_up", R"type(bool)type", false, true},
    Port{"speed_mbps", R"type(u32)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array pwm_startPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.pwm">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.pwm">)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array pwm_stopPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.pwm">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.pwm">)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array pwm_configurePorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.pwm">)type", true, true},
    Port{"period_ns", R"type(u32)type", true, true},
    Port{"pulse_ns", R"type(u32)type", true, true},
    Port{"inverted", R"type(bool)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.pwm">)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array pwm_widthPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.pwm">)type", true, true},
    Port{"pulse_ns", R"type(u32)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.pwm">)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array pwm_statusPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.pwm">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.pwm">)type", false, true},
    Port{"period_ns", R"type(u32)type", false, true},
    Port{"pulse_ns", R"type(u32)type", false, true},
    Port{"inverted", R"type(bool)type", false, true},
    Port{"running", R"type(bool)type", false, true},
    Port{"level", R"type(bool)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array adc_configurePorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.stream">)type", true, true},
    Port{"alias", R"type(string)type", true, true},
    Port{"rate_hz", R"type(u32)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.stream">)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array adc_readPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.stream">)type", true, true},
    Port{"count", R"type(u32)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.stream">)type", false, true},
    Port{"samples", R"type(array<u32,rank=1>)type", false, true},
    Port{"block", R"type(cluster<"stream_id":string,"generation":u64,"sequence":u64,"first_index":u64,"count":u32,"clock_id":string,"timestamp_valid":bool,"timestamp_ns":u64,"data_type":string,"losses":u64>)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array adc_statusPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.stream">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.stream">)type", false, true},
    Port{"status", R"type(cluster<"active":bool,"capacity":u32,"queued":u32,"accepted":u64,"rejected":u64,"rate_hz":u32,"source":string,"produced":u64,"sequence":u64,"discarded":u64>)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array power_current_limitPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"limit_amps", R"type(f64)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array power_usbPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"enabled", R"type(bool)type", false, true},
    Port{"overcurrent", R"type(bool)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array power_resetPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"cause", R"type(string)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array thermal_pmicPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"celsius", R"type(f64)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array rtc_batteryPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"volts", R"type(f64)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array rtc_readPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"utc", R"type(string)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array setup_gpioPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.gpio">)type", true, true},
    Port{"pull", R"type(string)type", true, true},
    Port{"active_low", R"type(bool)type", true, true},
    Port{"debounce_ms", R"type(u32)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.gpio">)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array setup_spiPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.spi">)type", true, true},
    Port{"mode", R"type(u8)type", true, true},
    Port{"clock_hz", R"type(u32)type", true, true},
    Port{"chip_select", R"type(u8)type", true, true},
    Port{"lsb_first", R"type(bool)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.spi">)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array setup_uartPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.uart">)type", true, true},
    Port{"baud", R"type(u32)type", true, true},
    Port{"data_bits", R"type(u8)type", true, true},
    Port{"stop_bits", R"type(u8)type", true, true},
    Port{"parity", R"type(string)type", true, true},
    Port{"flow", R"type(string)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.uart">)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array setup_streamPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.stream">)type", true, true},
    Port{"clock_id", R"type(string)type", true, true},
    Port{"overflow", R"type(string)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.stream">)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array board_informationPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"module", R"type(string)type", false, true},
    Port{"carrier", R"type(string)type", false, true},
    Port{"profile_id", R"type(string)type", false, true},
    Port{"simulated", R"type(bool)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array board_alertsPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"time_ms", R"type(u32)type", false, true},
    Port{"low_voltage", R"type(bool)type", false, true},
    Port{"overcurrent", R"type(bool)type", false, true},
    Port{"occurrences", R"type(u32)type", false, true},
    Port{"thermal", R"type(bool)type", false, true},
    Port{"electrical", R"type(bool)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

inline constexpr std::array board_systemPorts{
    Port{"ref", R"type(ref<"frog.jetson_orin.monitor">)type", true, true},
    Port{"error_in", R"type(cluster<"status":bool,"code":i32,"source":string>)type", true, false},
    Port{"ref_out", R"type(ref<"frog.jetson_orin.monitor">)type", false, true},
    Port{"time_ms", R"type(u32)type", false, true},
    Port{"total_mib", R"type(u32)type", false, true},
    Port{"used_mib", R"type(u32)type", false, true},
    Port{"available_mib", R"type(u32)type", false, true},
    Port{"swap_total_mib", R"type(u32)type", false, true},
    Port{"swap_used_mib", R"type(u32)type", false, true},
    Port{"storage_total_mib", R"type(u32)type", false, true},
    Port{"storage_available_mib", R"type(u32)type", false, true},
    Port{"read_only", R"type(bool)type", false, true},
    Port{"link_up", R"type(bool)type", false, true},
    Port{"speed_mbps", R"type(u32)type", false, true},
    Port{"error_out", R"type(cluster<"status":bool,"code":i32,"source":string>)type", false, true}
};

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
    Function{"hardware.jetson_orin.target.identify","frog.jetson_orin.target.identify.v1",target_identifyPorts},
    Function{"hardware.jetson_orin.target.enumerate","frog.jetson_orin.target.enumerate.v1",target_enumeratePorts},
    Function{"hardware.jetson_orin.target.capabilities","frog.jetson_orin.target.capabilities.v1",target_capabilitiesPorts},
    Function{"hardware.jetson_orin.target.clock","frog.jetson_orin.target.clock.v1",target_clockPorts},
    Function{"hardware.jetson_orin.gpio.open","frog.jetson_orin.gpio.open.v1",gpio_openPorts},
    Function{"hardware.jetson_orin.gpio.write","frog.jetson_orin.gpio.write.v1",gpio_writePorts},
    Function{"hardware.jetson_orin.gpio.read","frog.jetson_orin.gpio.read.v1",gpio_readPorts},
    Function{"hardware.jetson_orin.gpio.edge","frog.jetson_orin.gpio.edge.v1",gpio_edgePorts},
    Function{"hardware.jetson_orin.gpio.close","frog.jetson_orin.gpio.close.v1",gpio_closePorts},
    Function{"hardware.jetson_orin.i2c.open","frog.jetson_orin.i2c.open.v1",i2c_openPorts},
    Function{"hardware.jetson_orin.i2c.transfer","frog.jetson_orin.i2c.transfer.v1",i2c_transferPorts},
    Function{"hardware.jetson_orin.i2c.close","frog.jetson_orin.i2c.close.v1",i2c_closePorts},
    Function{"hardware.jetson_orin.spi.open","frog.jetson_orin.spi.open.v1",spi_openPorts},
    Function{"hardware.jetson_orin.spi.transfer","frog.jetson_orin.spi.transfer.v1",spi_transferPorts},
    Function{"hardware.jetson_orin.spi.close","frog.jetson_orin.spi.close.v1",spi_closePorts},
    Function{"hardware.jetson_orin.uart.open","frog.jetson_orin.uart.open.v1",uart_openPorts},
    Function{"hardware.jetson_orin.uart.write","frog.jetson_orin.uart.write.v1",uart_writePorts},
    Function{"hardware.jetson_orin.uart.available","frog.jetson_orin.uart.available.v1",uart_availablePorts},
    Function{"hardware.jetson_orin.uart.read","frog.jetson_orin.uart.read.v1",uart_readPorts},
    Function{"hardware.jetson_orin.uart.read_until","frog.jetson_orin.uart.read_until.v1",uart_read_untilPorts},
    Function{"hardware.jetson_orin.uart.close","frog.jetson_orin.uart.close.v1",uart_closePorts},
    Function{"hardware.jetson_orin.pwm.open","frog.jetson_orin.pwm.open.v1",pwm_openPorts},
    Function{"hardware.jetson_orin.pwm.set","frog.jetson_orin.pwm.set.v1",pwm_setPorts},
    Function{"hardware.jetson_orin.pwm.read","frog.jetson_orin.pwm.read.v1",pwm_readPorts},
    Function{"hardware.jetson_orin.pwm.close","frog.jetson_orin.pwm.close.v1",pwm_closePorts},
    Function{"hardware.jetson_orin.can.open","frog.jetson_orin.can.open.v1",can_openPorts},
    Function{"hardware.jetson_orin.can.send","frog.jetson_orin.can.send.v1",can_sendPorts},
    Function{"hardware.jetson_orin.can.receive","frog.jetson_orin.can.receive.v1",can_receivePorts},
    Function{"hardware.jetson_orin.can.close","frog.jetson_orin.can.close.v1",can_closePorts},
    Function{"hardware.jetson_orin.analog.open","frog.jetson_orin.analog.open.v1",analog_openPorts},
    Function{"hardware.jetson_orin.analog.write","frog.jetson_orin.analog.write.v1",analog_writePorts},
    Function{"hardware.jetson_orin.analog.read","frog.jetson_orin.analog.read.v1",analog_readPorts},
    Function{"hardware.jetson_orin.analog.close","frog.jetson_orin.analog.close.v1",analog_closePorts},
    Function{"hardware.jetson_orin.audio.open","frog.jetson_orin.audio.open.v1",audio_openPorts},
    Function{"hardware.jetson_orin.audio.write","frog.jetson_orin.audio.write.v1",audio_writePorts},
    Function{"hardware.jetson_orin.audio.read","frog.jetson_orin.audio.read.v1",audio_readPorts},
    Function{"hardware.jetson_orin.audio.close","frog.jetson_orin.audio.close.v1",audio_closePorts},
    Function{"hardware.jetson_orin.stream.open","frog.jetson_orin.stream.open.v1",stream_openPorts},
    Function{"hardware.jetson_orin.stream.start","frog.jetson_orin.stream.start.v1",stream_startPorts},
    Function{"hardware.jetson_orin.stream.write","frog.jetson_orin.stream.write.v1",stream_writePorts},
    Function{"hardware.jetson_orin.stream.read","frog.jetson_orin.stream.read.v1",stream_readPorts},
    Function{"hardware.jetson_orin.stream.status","frog.jetson_orin.stream.status.v1",stream_statusPorts},
    Function{"hardware.jetson_orin.stream.stop","frog.jetson_orin.stream.stop.v1",stream_stopPorts},
    Function{"hardware.jetson_orin.stream.close","frog.jetson_orin.stream.close.v1",stream_closePorts},
    Function{"hardware.jetson_orin.camera.open","frog.jetson_orin.camera.open.v1",camera_openPorts},
    Function{"hardware.jetson_orin.camera.capture","frog.jetson_orin.camera.capture.v1",camera_capturePorts},
    Function{"hardware.jetson_orin.camera.close","frog.jetson_orin.camera.close.v1",camera_closePorts},
    Function{"hardware.jetson_orin.vision.threshold","frog.jetson_orin.vision.threshold.v1",vision_thresholdPorts},
    Function{"hardware.jetson_orin.vision.to_tensor","frog.jetson_orin.vision.to_tensor.v1",vision_to_tensorPorts},
    Function{"hardware.jetson_orin.vision.accelerators","frog.jetson_orin.vision.accelerators.v1",vision_acceleratorsPorts},
    Function{"hardware.jetson_orin.compute.open","frog.jetson_orin.compute.open.v1",compute_openPorts},
    Function{"hardware.jetson_orin.compute.upload","frog.jetson_orin.compute.upload.v1",compute_uploadPorts},
    Function{"hardware.jetson_orin.compute.submit","frog.jetson_orin.compute.submit.v1",compute_submitPorts},
    Function{"hardware.jetson_orin.compute.wait","frog.jetson_orin.compute.wait.v1",compute_waitPorts},
    Function{"hardware.jetson_orin.compute.download","frog.jetson_orin.compute.download.v1",compute_downloadPorts},
    Function{"hardware.jetson_orin.compute.close","frog.jetson_orin.compute.close.v1",compute_closePorts},
    Function{"hardware.jetson_orin.inference.open","frog.jetson_orin.inference.open.v1",inference_openPorts},
    Function{"hardware.jetson_orin.inference.run","frog.jetson_orin.inference.run.v1",inference_runPorts},
    Function{"hardware.jetson_orin.inference.close","frog.jetson_orin.inference.close.v1",inference_closePorts},
    Function{"hardware.jetson_orin.monitor.open","frog.jetson_orin.monitor.open.v1",monitor_openPorts},
    Function{"hardware.jetson_orin.monitor.refresh","frog.jetson_orin.monitor.refresh.v1",monitor_refreshPorts},
    Function{"hardware.jetson_orin.monitor.identity","frog.jetson_orin.monitor.identity.v1",monitor_identityPorts},
    Function{"hardware.jetson_orin.monitor.uptime","frog.jetson_orin.monitor.uptime.v1",monitor_uptimePorts},
    Function{"hardware.jetson_orin.monitor.capabilities","frog.jetson_orin.monitor.capabilities.v1",monitor_capabilitiesPorts},
    Function{"hardware.jetson_orin.monitor.close","frog.jetson_orin.monitor.close.v1",monitor_closePorts},
    Function{"hardware.jetson_orin.power.rails","frog.jetson_orin.power.rails.v1",power_railsPorts},
    Function{"hardware.jetson_orin.power.read","frog.jetson_orin.power.read.v1",power_readPorts},
    Function{"hardware.jetson_orin.power.energy","frog.jetson_orin.power.energy.v1",power_energyPorts},
    Function{"hardware.jetson_orin.power.mode","frog.jetson_orin.power.mode.v1",power_modePorts},
    Function{"hardware.jetson_orin.power.events","frog.jetson_orin.power.events.v1",power_eventsPorts},
    Function{"hardware.jetson_orin.thermal.zones","frog.jetson_orin.thermal.zones.v1",thermal_zonesPorts},
    Function{"hardware.jetson_orin.thermal.read","frog.jetson_orin.thermal.read.v1",thermal_readPorts},
    Function{"hardware.jetson_orin.thermal.fan","frog.jetson_orin.thermal.fan.v1",thermal_fanPorts},
    Function{"hardware.jetson_orin.thermal.limits","frog.jetson_orin.thermal.limits.v1",thermal_limitsPorts},
    Function{"hardware.jetson_orin.performance.cores","frog.jetson_orin.performance.cores.v1",performance_coresPorts},
    Function{"hardware.jetson_orin.performance.cpu","frog.jetson_orin.performance.cpu.v1",performance_cpuPorts},
    Function{"hardware.jetson_orin.performance.gpu","frog.jetson_orin.performance.gpu.v1",performance_gpuPorts},
    Function{"hardware.jetson_orin.performance.emc","frog.jetson_orin.performance.emc.v1",performance_emcPorts},
    Function{"hardware.jetson_orin.performance.engines","frog.jetson_orin.performance.engines.v1",performance_enginesPorts},
    Function{"hardware.jetson_orin.performance.engine","frog.jetson_orin.performance.engine.v1",performance_enginePorts},
    Function{"hardware.jetson_orin.system.memory","frog.jetson_orin.system.memory.v1",system_memoryPorts},
    Function{"hardware.jetson_orin.system.swap","frog.jetson_orin.system.swap.v1",system_swapPorts},
    Function{"hardware.jetson_orin.system.storage","frog.jetson_orin.system.storage.v1",system_storagePorts},
    Function{"hardware.jetson_orin.system.network","frog.jetson_orin.system.network.v1",system_networkPorts},
    Function{"hardware.jetson_orin.pwm.start","frog.jetson_orin.pwm.start.v1",pwm_startPorts},
    Function{"hardware.jetson_orin.pwm.stop","frog.jetson_orin.pwm.stop.v1",pwm_stopPorts},
    Function{"hardware.jetson_orin.pwm.configure","frog.jetson_orin.pwm.configure.v1",pwm_configurePorts},
    Function{"hardware.jetson_orin.pwm.width","frog.jetson_orin.pwm.width.v1",pwm_widthPorts},
    Function{"hardware.jetson_orin.pwm.status","frog.jetson_orin.pwm.status.v1",pwm_statusPorts},
    Function{"hardware.jetson_orin.adc.configure","frog.jetson_orin.adc.configure.v1",adc_configurePorts},
    Function{"hardware.jetson_orin.adc.read","frog.jetson_orin.adc.read.v1",adc_readPorts},
    Function{"hardware.jetson_orin.adc.status","frog.jetson_orin.adc.status.v1",adc_statusPorts},
    Function{"hardware.jetson_orin.power.current_limit","frog.jetson_orin.power.current_limit.v1",power_current_limitPorts},
    Function{"hardware.jetson_orin.power.usb","frog.jetson_orin.power.usb.v1",power_usbPorts},
    Function{"hardware.jetson_orin.power.reset","frog.jetson_orin.power.reset.v1",power_resetPorts},
    Function{"hardware.jetson_orin.thermal.pmic","frog.jetson_orin.thermal.pmic.v1",thermal_pmicPorts},
    Function{"hardware.jetson_orin.rtc.battery","frog.jetson_orin.rtc.battery.v1",rtc_batteryPorts},
    Function{"hardware.jetson_orin.rtc.read","frog.jetson_orin.rtc.read.v1",rtc_readPorts},
    Function{"hardware.jetson_orin.setup.gpio","frog.jetson_orin.setup.gpio.v1",setup_gpioPorts},
    Function{"hardware.jetson_orin.setup.spi","frog.jetson_orin.setup.spi.v1",setup_spiPorts},
    Function{"hardware.jetson_orin.setup.uart","frog.jetson_orin.setup.uart.v1",setup_uartPorts},
    Function{"hardware.jetson_orin.setup.stream","frog.jetson_orin.setup.stream.v1",setup_streamPorts},
    Function{"hardware.jetson_orin.board.information","frog.jetson_orin.board.information.v1",board_informationPorts},
    Function{"hardware.jetson_orin.board.alerts","frog.jetson_orin.board.alerts.v1",board_alertsPorts},
    Function{"hardware.jetson_orin.board.system","frog.jetson_orin.board.system.v1",board_systemPorts}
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


inline binding::TypeRef directionType(const Port &p) {
    return p.type=="enum<jetson.orin.stream.direction,u16>" ? flowDirectionType() : gpioDirectionType();
}

inline bool matches(const Port &p, std::string_view physical, const binding::TypeRef &schema) {
    auto expected=binding::parseType(p.type);
    if(!expected.valid())return false;
    if(p.id=="direction")expected.type=directionType(p);
    return physical==canonicalObjectReferencePhysicalType(expected.type).canonical()
        && canonicalObjectReferenceFullTypeEqual(schema,expected.type);
}

inline constexpr std::string_view stateAccess(std::string_view id) {
    if(id.starts_with("hardware.jetson_orin.stream.") || id.starts_with("hardware.jetson_orin.adc.") ||
       id=="hardware.jetson_orin.setup.stream")return "stream_task_operation";
    if(id.starts_with("hardware.jetson_orin.monitor.") && (id.ends_with(".open") || id.ends_with(".close")))
        return "gpio_resource_operation";
    if(id.starts_with("hardware.jetson_orin.board.") || id.starts_with("hardware.jetson_orin.power.") ||
       id.starts_with("hardware.jetson_orin.thermal.") || id.starts_with("hardware.jetson_orin.performance.") ||
       id.starts_with("hardware.jetson_orin.system.") || id.starts_with("hardware.jetson_orin.rtc.") ||
       id.starts_with("hardware.jetson_orin.monitor."))return "board_telemetry_read";
    return "gpio_resource_operation";
}

} // namespace frog::native_engine::orin_gpio
