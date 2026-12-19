#pragma once
// Shared Source/FIR contract projection; no numerical evaluator or backend.
#include "frog_native_engine/CanonicalNumericAggregate.hpp"
#include "frog_native_engine/FunctionBindingCatalog.hpp"
#include "frog_native_engine/OrdinaryDifferentialBinding.hpp"
#include "frog_native_engine/PartialDifferentialBinding.hpp"
#include <algorithm>
#include <set>
namespace frog::native_engine {
inline bool isLabViewPde(std::string_view id) noexcept {
    if (id.starts_with("frog.studio.")) id.remove_prefix(12);
    return id=="math.pde.define_boundary.heat1d.numeric" ||
        id=="math.pde.define_boundary.heat1d.reference" ||
        id=="math.pde.define_boundary.heat2d.numeric" ||
        id=="math.pde.define_boundary.heat2d.reference" ||
        id=="math.pde.define_boundary.helmholtz2d.rectangle.numeric" ||
        id=="math.pde.define_boundary.helmholtz2d.rectangle.reference" ||
        id=="math.pde.define_boundary.wave1d.numeric" ||
        id=="math.pde.define_boundary.wave1d.reference" ||
        id=="math.pde.define_boundary.wave2d.numeric" ||
        id=="math.pde.define_boundary.wave2d.reference" ||
        id=="math.pde.define_domain.heat1d" ||
        id=="math.pde.define_domain.heat2d" ||
        id=="math.pde.define_domain.helmholtz2d.polygon" ||
        id=="math.pde.define_domain.helmholtz2d.rectangle" ||
        id=="math.pde.define_domain.wave1d" ||
        id=="math.pde.define_domain.wave2d" ||
        id=="math.pde.define_equation.heat1d.numeric" ||
        id=="math.pde.define_equation.heat1d.reference" ||
        id=="math.pde.define_equation.heat2d.numeric" ||
        id=="math.pde.define_equation.heat2d.reference" ||
        id=="math.pde.define_equation.helmholtz2d.numeric" ||
        id=="math.pde.define_equation.helmholtz2d.reference" ||
        id=="math.pde.define_equation.wave1d.numeric" ||
        id=="math.pde.define_equation.wave1d.reference" ||
        id=="math.pde.define_equation.wave2d.numeric" ||
        id=="math.pde.define_equation.wave2d.reference" ||
        id=="math.pde.define_initial.heat1d.numeric" ||
        id=="math.pde.define_initial.heat1d.reference" ||
        id=="math.pde.define_initial.heat2d.numeric" ||
        id=="math.pde.define_initial.heat2d.reference" ||
        id=="math.pde.define_initial.wave1d.numeric" ||
        id=="math.pde.define_initial.wave1d.reference" ||
        id=="math.pde.define_initial.wave2d.numeric" ||
        id=="math.pde.define_initial.wave2d.reference" ||
        id=="math.pde.render.heat1d" ||
        id=="math.pde.render.heat2d" ||
        id=="math.pde.render.helmholtz2d.polygon" ||
        id=="math.pde.render.helmholtz2d.rectangle" ||
        id=="math.pde.render.wave1d" ||
        id=="math.pde.render.wave2d" ||
        id=="math.pde.solve.heat1d" ||
        id=="math.pde.solve.heat2d" ||
        id=="math.pde.solve.helmholtz2d.polygon" ||
        id=="math.pde.solve.helmholtz2d.rectangle" ||
        id=="math.pde.solve.wave1d" ||
        id=="math.pde.solve.wave2d";
}
inline bool isLabViewOde(std::string_view id) noexcept {
    if (id.starts_with("frog.studio.")) id.remove_prefix(12);
    return id=="math.ode.euler" || id=="math.ode.rk4" || id=="math.ode.cash_karp54"
        || id=="math.ode.linear_nth_numeric" || id=="math.ode.linear_nth_symbolic" || id=="math.ode.linear_system_numeric" || id=="math.ode.linear_system_symbolic"
        || id=="math.dae.radau_iia5" || id=="math.dae.radau_iia5.reference" || id=="math.ode.solve" || id=="math.ode.solve.reference";
}
inline const FunctionBindingDefinition *canonicalDifferentialDefinition(std::string_view id) {
    if (id.ends_with(".labview") && isLabViewPde(id.substr(0,id.size()-8))) id.remove_suffix(8);
    if (id.ends_with(".labview") && isLabViewOde(id.substr(0,id.size()-8))) id.remove_suffix(8);
    if (id.starts_with("frog.studio.")) id.remove_prefix(12);
    if (!isOrdinaryDifferentialFunction(id) && !isPartialDifferentialFunction(id)) return nullptr;
    return findFunctionBindingDefinition(id);
}
inline std::string_view canonicalDifferentialMigrationIdentity(std::string_view id) {
    const auto *definition = canonicalDifferentialDefinition(id);
    return definition ? std::string_view(definition->definitionId) : std::string_view{};
}
inline std::string_view importedDifferentialFieldType(std::string_view id, std::string_view port, std::string_view original) {
        if (id=="frog.studio.math.dae.radau_iia5.labview" || id=="frog.studio.math.dae.radau_iia5.reference.labview")
            if (port=="residual") return R"LV(cluster<"F(X,X',t)":array<string>,"X":array<string>,"X'":array<string>,"time":string>)LV";
        if (id=="frog.studio.math.dae.radau_iia5.labview" || id=="frog.studio.math.dae.radau_iia5.reference.labview")
            if (port=="parameters") return R"LV(cluster<"initial time":f64,"final time":f64,"Absolute Tolerance":array<f64>,"Relative Tolerance":array<f64>,"minimum time step":f64,"maximum time step":f64,"initial time step":f64>)LV";
        if (id=="frog.studio.math.ode.solve.labview" || id=="frog.studio.math.ode.solve.reference.labview")
            if (port=="parameters") return R"LV(cluster<"Initial Time":f64,"Final Time":f64,"Time Step":f64,"Absolute Tolerance":f64,"Relative Tolerance":f64,"Continuous Solver":enum<"labview.enum.daa581c3960541ca5745b94d",u16>,"Discrete Time Step":f64,"Minimum Time Step":f64,"Maximum Time Step":f64,"Initial Time Step":f64>)LV";
        if (id=="frog.studio.math.ode.solve.labview" || id=="frog.studio.math.ode.solve.reference.labview")
            if (port=="rhs") return R"LV(cluster<"F(X,t)":array<string>,"X":array<string>,"time":string>)LV";
    return original;
}
inline binding::TypeRef parsedDifferentialPort(std::string_view id,std::string_view port,std::string_view original) {
    auto parsed=binding::parseType(importedDifferentialFieldType(id,port,original));
    if(!parsed.valid())return {};
    auto &t=parsed.type;
    if(id.starts_with("frog.studio.math.ode.solve") && id.ends_with(".labview") && port=="parameters") {
        if(t.children.size()!=10 || t.children[5].kind!=binding::TypeKind::Enum)return {};
        auto &choice=t.children[5];
        choice.choiceKind=binding::ChoiceKind::Enum;
        for(const auto *label:{"Runge-Kutta 1 (Euler)","Runge-Kutta 2","Runge-Kutta 3","Runge-Kutta 4",
                "Runge-Kutta 23 (variable)","Runge-Kutta 45 (variable)","BDF (variable)",
                "Adams-Moulton (variable)","Rosenbrock (variable)","Discrete States Only"}){
            auto j=static_cast<std::uint32_t>(choice.choices.size());
            choice.choices.push_back({"lv-ordinal-"+std::to_string(j),label,j});
        }
    }
    return t;
}
inline bool canonicalDifferentialSignatureValid(std::string_view id,
    std::span<const CanonicalNumericAggregatePort> ports, std::string *message = nullptr,
    std::string *at = nullptr) {
    const auto reject = [&](std::string why, std::string_view port = {}) {
        if (message) *message = std::move(why);
        if (at) *at = port;
        return false;
    };
    const auto *definition = canonicalDifferentialDefinition(id);
    if (!definition || definition->ports.size() != ports.size())
        return reject("Differential equations must retain their complete registered connector signature.");
    std::set<std::pair<bool, std::string>> seen;
    for (const auto &port : ports) {
        const auto found = std::find_if(definition->ports.begin(), definition->ports.end(), [&](const auto &expected) {
            return expected.portId == port.id && (expected.direction == FunctionPortDirection::Input) == port.input;
        });
        if (found == definition->ports.end() || !seen.emplace(port.input, port.id).second)
            return reject("Unknown, reversed or duplicate differential connector.", port.id);
        // A saved NI triangulation is a pair of XY traces, not the native single plot.
        const bool importedMesh=id=="frog.studio.math.pde.render.helmholtz2d.polygon.labview" &&
                                !port.input && port.id=="triangulation_plot";
        const auto type = parsedDifferentialPort(id,port.id,importedMesh ? niPolygonTraces : std::string_view(found->defaultValueType));
        if (!type.known() || !binding::fullTypeEqual(type, port.type))
            return reject("Differential connector must retain its exact complete registered type.", port.id);
        if (port.input && found->requirement == FunctionPortRequirement::Required && !port.connected)
            return reject("A required differential input has no source.", port.id);
    }
    return true;
}
}
