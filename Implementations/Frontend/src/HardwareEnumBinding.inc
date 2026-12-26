// Editor-side hardware signatures. The writer preserves the primitive type
// and the palette catalog ID. The provider only receives a separately checked,
// projected copy. Dynamic choices always come from the current profile.
namespace hardware_enum {
namespace {
struct SelectorInput {
    std::string_view catalog;
    std::size_t ordinal;
    std::string_view legacyPort, legacyType, port, domain;
};
constexpr SelectorInput inputs[] = {
    {"hardware.jetson_orin.adc.configure", 1, "alias", "string", "converter", "jetson.orin.converter"},
    {"hardware.jetson_orin.analog.open", 0, "alias", "string", "channel", "jetson.orin.converter"},
    {"hardware.jetson_orin.audio.open", 0, "alias", "string", "codec", "jetson.orin.audio"},
    {"hardware.jetson_orin.audio.open", 1, "sample_rate", "u32", "sample_rate", "jetson.orin.audio.rate"},
    {"hardware.jetson_orin.camera.open", 0, "alias", "string", "camera", "jetson.orin.camera"},
    {"hardware.jetson_orin.can.open", 0, "alias", "string", "bus", "jetson.orin.can"},
    {"hardware.jetson_orin.compute.open", 0, "alias", "string", "memory", "jetson.orin.compute"},
    {"hardware.jetson_orin.compute.open", 2, "backend", "string", "backend", "jetson.orin.backend"},
    {"hardware.jetson_orin.gpio.open", 0, "alias", "string", "line", "jetson.orin.gpio.line"},
    {"hardware.jetson_orin.gpio.open", 1, "direction", "enum<jetson.orin.gpio.direction,u16>", "direction", "jetson.orin.gpio.direction"},
    {"hardware.jetson_orin.i2c.open", 0, "alias", "string", "bus", "jetson.orin.i2c"},
    {"hardware.jetson_orin.i2c.open", 1, "address", "u8", "address", "jetson.orin.i2c.address"},
    {"hardware.jetson_orin.inference.open", 0, "alias", "string", "processor", "jetson.orin.inference"},
    {"hardware.jetson_orin.inference.open", 1, "model", "string", "model", "jetson.orin.model"},
    {"hardware.jetson_orin.inference.open", 2, "backend", "string", "backend", "jetson.orin.backend"},
    {"hardware.jetson_orin.performance.cpu", 1, "core", "u32", "core", "jetson.orin.core"},
    {"hardware.jetson_orin.performance.engine", 1, "engine", "string", "engine", "jetson.orin.engine"},
    {"hardware.jetson_orin.power.energy", 1, "rail", "string", "rail", "jetson.orin.rail"},
    {"hardware.jetson_orin.power.read", 1, "rail", "string", "rail", "jetson.orin.rail"},
    {"hardware.jetson_orin.pwm.configure", 3, "inverted", "bool", "polarity", "hardware.pwm.polarity"},
    {"hardware.jetson_orin.pwm.open", 0, "alias", "string", "channel", "jetson.orin.pwm"},
    {"hardware.jetson_orin.setup.gpio", 1, "pull", "string", "pull", "jetson.orin.pull"},
    {"hardware.jetson_orin.setup.gpio", 2, "active_low", "bool", "active", "jetson.orin.gpio.active"},
    {"hardware.jetson_orin.setup.spi", 1, "mode", "u8", "mode", "hardware.spi.mode"},
    {"hardware.jetson_orin.setup.spi", 3, "chip_select", "u8", "chip_select", "jetson.orin.spi.cs"},
    {"hardware.jetson_orin.setup.spi", 4, "lsb_first", "bool", "order", "hardware.spi.order"},
    {"hardware.jetson_orin.setup.stream", 1, "clock_id", "string", "clock", "jetson.orin.clock"},
    {"hardware.jetson_orin.setup.stream", 2, "overflow", "string", "overflow", "jetson.orin.overflow"},
    {"hardware.jetson_orin.setup.uart", 1, "baud", "u32", "baud", "jetson.orin.baud"},
    {"hardware.jetson_orin.setup.uart", 2, "data_bits", "u8", "data_bits", "jetson.orin.uart.bits"},
    {"hardware.jetson_orin.setup.uart", 3, "stop_bits", "u8", "stop_bits", "jetson.orin.uart.stop"},
    {"hardware.jetson_orin.setup.uart", 4, "parity", "string", "parity", "jetson.orin.parity"},
    {"hardware.jetson_orin.setup.uart", 5, "flow", "string", "flow", "jetson.orin.flow"},
    {"hardware.jetson_orin.spi.open", 0, "alias", "string", "bus", "jetson.orin.spi"},
    {"hardware.jetson_orin.spi.open", 1, "mode", "u8", "mode", "hardware.spi.mode"},
    {"hardware.jetson_orin.stream.open", 0, "alias", "string", "channel", "jetson.orin.stream"},
    {"hardware.jetson_orin.stream.open", 1, "direction", "enum<jetson.orin.stream.direction,u16>", "direction", "jetson.orin.stream.direction"},
    {"hardware.jetson_orin.target.capabilities", 0, "alias", "string", "resource", "jetson.orin.resource"},
    {"hardware.jetson_orin.thermal.read", 1, "zone", "string", "zone", "jetson.orin.zone"},
    {"hardware.jetson_orin.uart.open", 0, "alias", "string", "port", "jetson.orin.uart"},
    {"hardware.jetson_orin.uart.open", 1, "baud", "u32", "baud", "jetson.orin.baud"},
    {"hardware.raspberry_pi.adc.configure", 0, "channel", "u32", "channel", "pi5.adc.input"},
    {"hardware.raspberry_pi.adc.configure", 1, "data_rate", "u32", "data_rate", "pi5.adc.rate"},
    {"hardware.raspberry_pi.adc.configure", 5, "policy", "u32", "policy", "pi5.stream.policy"},
    {"hardware.raspberry_pi.board.clock", 0, "clock", "string", "clock", "pi5.clock"},
    {"hardware.raspberry_pi.board.rail", 0, "rail", "string", "rail", "pi5.rail"},
    {"hardware.raspberry_pi.gpio.open", 0, "alias", "string", "pin", "raspberry.pi5.gpio.pin"},
    {"hardware.raspberry_pi.gpio.open", 1, "output", "bool", "direction", "raspberry.pi5.gpio.direction"},
    {"hardware.raspberry_pi.i2c.open", 0, "alias", "string", "bus", "pi5.i2c.bus"},
    {"hardware.raspberry_pi.i2c.open", 1, "address", "u32", "address", "pi5.i2c.address"},
    {"hardware.raspberry_pi.i2c.open", 2, "ten_bit", "bool", "address_width", "pi5.i2c.address.bits"},
    {"hardware.raspberry_pi.pwm.configure", 3, "inverted", "bool", "polarity", "hardware.pwm.polarity"},
    {"hardware.raspberry_pi.pwm.open", 0, "alias", "string", "channel", "pi5.pwm.channel"},
    {"hardware.raspberry_pi.pwm.open", 1, "mode", "u8", "mode", "pi5.pwm.mode"},
    {"hardware.raspberry_pi.serial.configure", 1, "baud", "u32", "baud", "pi5.serial.baud"},
    {"hardware.raspberry_pi.serial.configure", 2, "data_bits", "u32", "data_bits", "pi5.serial.data.bits"},
    {"hardware.raspberry_pi.serial.configure", 3, "parity", "u32", "parity", "pi5.serial.parity"},
    {"hardware.raspberry_pi.serial.configure", 4, "stop_bits", "u32", "stop_bits", "pi5.serial.stop.bits"},
    {"hardware.raspberry_pi.serial.configure", 5, "flow_control", "u32", "flow_control", "pi5.serial.flow"},
    {"hardware.raspberry_pi.serial.open", 0, "alias", "string", "port", "pi5.serial.port"},
    {"hardware.raspberry_pi.serial.open", 1, "baud", "u32", "baud", "pi5.serial.baud"},
    {"hardware.raspberry_pi.serial.open", 2, "data_bits", "u32", "data_bits", "pi5.serial.data.bits"},
    {"hardware.raspberry_pi.serial.open", 3, "parity", "u32", "parity", "pi5.serial.parity"},
    {"hardware.raspberry_pi.serial.open", 4, "stop_bits", "u32", "stop_bits", "pi5.serial.stop.bits"},
    {"hardware.raspberry_pi.serial.open", 5, "flow_control", "u32", "flow_control", "pi5.serial.flow"},
    {"hardware.raspberry_pi.spi.configure", 2, "mode", "u8", "mode", "hardware.spi.mode"},
    {"hardware.raspberry_pi.spi.configure", 3, "bits_per_word", "u8", "bits_per_word", "pi5.spi.bits"},
    {"hardware.raspberry_pi.spi.configure", 4, "lsb_first", "bool", "order", "hardware.spi.order"},
    {"hardware.raspberry_pi.spi.open", 0, "alias", "string", "bus", "pi5.spi.bus"},
    {"hardware.raspberry_pi.stream.configure", 0, "direction", "u32", "direction", "pi5.stream.direction"},
    {"hardware.raspberry_pi.stream.configure", 1, "timing", "u32", "timing", "pi5.stream.timing"},
    {"hardware.raspberry_pi.stream.configure", 5, "policy", "u32", "policy", "pi5.stream.policy"},
};

bool specialize(FunctionBindingDefinition &def) {
    // Refuse drift of a v1 signature. Never reassign a port just by position.
    if (def.schemaVersion != 1 || def.typeResolution != FunctionTypeResolutionPolicy::Fixed ||
        def.definitionId != "frog.studio." + def.catalogId) return false;
    bool changed = false;
    for (const auto &input : inputs) {
        if (input.catalog != def.catalogId) continue;
        std::size_t ordinal = 0;
        FunctionPortBinding *target = nullptr;
        for (auto &port : def.ports)
            if (port.direction == FunctionPortDirection::Input && ordinal++ == input.ordinal) {
                target = &port;
                break;
            }
        if (!target || target->portId != input.legacyPort || target->typeExpression != input.legacyType ||
            target->defaultValueType != input.legacyType ||
            target->requirement != FunctionPortRequirement::Required ||
            target->cardinality != FunctionPortCardinality::Single) return false;
        if (input.legacyPort != input.port) {
            if (findFunctionBindingPort(def, input.port)) return false;
            target->portId = input.port;
            target->displayName = target->portId;
            for (auto &ch : target->displayName) if (ch == '_') ch = ' ';
        }
        target->typeExpression = target->defaultValueType =
            "enum<" + std::string(input.domain) + ",u16>";
        target->connectionPolicy = FunctionPortConnectionPolicy::Exact;
        changed = true;
    }
    def.definitionId += suffix;
    // The v1 provider must never receive enum codes as ordinary integer inputs.
    def.implementationId.clear();
    def.implementationKind = FunctionImplementationKind::None;
    return changed;
}
} // namespace

bool supports(std::string_view id) noexcept {
    if (!id.starts_with("hardware.")) return false;
    for (const auto &input : inputs) if (input.catalog == id) return true;
    return false;
}
const FunctionBindingDefinition *definition(const DiagramNode &node) noexcept {
    if (node.kind != "primitive" || !marked(node.type)) return nullptr;
    static const auto definitions = [] {
        std::map<std::string_view, FunctionBindingDefinition, std::less<>> result;
        for (const auto &input : inputs) {
            if (result.contains(input.catalog)) continue;
            const auto *base = findFunctionBindingDefinition(input.catalog);
            if (!base || base->catalogId != input.catalog) continue;
            auto typed = *base;
            if (specialize(typed)) result.emplace(input.catalog, std::move(typed));
        }
        return result;
    }();
    const auto found = definitions.find(node.paletteCatalogId);
    return found != definitions.end() && node.type == found->second.definitionId ? &found->second : nullptr;
}

std::string_view operation(const DiagramNode &node) noexcept {
    if (!definition(node)) return {};
    const std::string_view catalog = node.paletteCatalogId;
    for (const auto family : {std::string_view{"hardware.raspberry_pi."},
                              std::string_view{"hardware.jetson_orin."}})
        if (catalog.starts_with(family)) return catalog.substr(family.size());
    return {};
}
} // namespace hardware_enum
