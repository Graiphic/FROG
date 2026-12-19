#pragma once
// Source/FIR and authoring projection only. Numerical algorithms are owned by
// Runtime; a strict callable describes a FROG interface, never a UI reference.
#include "frog_native_engine/CanonicalNumericAggregate.hpp"
#include "frog_native_engine/FunctionBindingCatalog.hpp"
#include <algorithm>
#include <array>
#include <set>
namespace frog::native_engine {
inline unsigned optimizationReferenceKindForFunction(std::string_view id) noexcept {
    if(id.starts_with("frog.studio."))id.remove_prefix(12);
    if(id=="math.optimization.constrained")return 2;
    if(id=="math.optimization.global")return 3;
    if(id.starts_with("math.optimization.unconstrained.")&&id.ends_with(".reference"))return 1;
    return 0;
}
inline std::string_view optimizationReferenceOperation(unsigned kind) noexcept {
    constexpr std::array<std::string_view,3> ids{
        "frog.studio.math.optimization.objective_reference.scalar.v1",
        "frog.studio.math.optimization.objective_reference.constrained.v1",
        "frog.studio.math.optimization.objective_reference.vector.v1"};
    return kind>=1&&kind<=3?ids[kind-1]:std::string_view{};
}
inline unsigned optimizationReferenceKind(std::string_view id) noexcept {
    for(unsigned k=1;k<=3;++k)if(id==optimizationReferenceOperation(k))return k;return 0;
}
inline std::string_view optimizationReferenceSchema(unsigned kind) noexcept {
    constexpr std::array<std::string_view,3> types{
        "ref<connectivity.document.strict,cluster<in_parameters:array<f64>,in_data:variant,out_value:f64,out_diagnostic:cluster<status:bool,code:i32,source:string>>>",
        "ref<connectivity.document.strict,cluster<in_parameters:array<f64>,in_data:variant,out_value:f64,out_equalities:array<f64>,out_inequalities:array<f64>,out_diagnostic:cluster<status:bool,code:i32,source:string>>>",
        "ref<connectivity.document.strict,cluster<in_parameters:array<f64>,in_data:variant,out_value:array<f64>,out_equalities:array<f64>,out_inequalities:array<f64>,out_diagnostic:cluster<status:bool,code:i32,source:string>>>"};
    return kind>=1&&kind<=3?types[kind-1]:std::string_view{};
}
inline bool labViewOptimizationFunction(std::string_view id) noexcept {
    if(id.starts_with("frog.studio."))id.remove_prefix(12);
    return id=="math.optimization.brent" ||
           id=="math.optimization.cg_nd" ||
           id=="math.optimization.chebyshev" ||
           id=="math.optimization.constrained" ||
           id=="math.optimization.global" ||
           id=="math.optimization.golden" ||
           id=="math.optimization.lp" ||
           id=="math.optimization.minima_1d" ||
           id=="math.optimization.minima_nd" ||
           id=="math.optimization.qp.as" ||
           id=="math.optimization.qp.ip" ||
           id=="math.optimization.simplex_nd" ||
           id=="math.optimization.unconstrained.conjugate_gradient.formula" ||
           id=="math.optimization.unconstrained.conjugate_gradient.reference" ||
           id=="math.optimization.unconstrained.quasi_newton.formula" ||
           id=="math.optimization.unconstrained.quasi_newton.reference" ||
           id=="math.optimization.unconstrained.simplex.formula" ||
           id=="math.optimization.unconstrained.simplex.reference";
}
inline std::string_view labViewOptimizationType(std::string_view id,std::string_view port, std::string_view original) noexcept {
    if(id.starts_with("frog.studio."))id.remove_prefix(12);
    if(id.ends_with(".labview"))id.remove_suffix(8);
    if(id=="math.optimization.constrained"){
        if(port=="start")return R"FROG(array<f64>)FROG";
        if(port=="function")return R"FROG(ref<"connectivity.document.strict",cluster<"in_parameters":array<f64>,"in_data":variant,"in_selector":cluster<"objective_function":bool,"equality_constraint":bool,"inequality_constraint":bool>,"out_value":f64,"out_equalities":array<f64>,"out_inequalities":array<f64>,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>)FROG";
        if(port=="data")return R"FROG(variant)FROG";
        if(port=="evaluations")return R"FROG(i32)FROG";
        if(port=="minimum")return R"FROG(array<f64>)FROG";
        if(port=="bounds")return R"FROG(cluster<"X minimum":array<f64>,"X maximum":array<f64>,"inequality constraint minimum":array<f64>,"inequality constraint maximum":array<f64>>)FROG";
        if(port=="cost")return R"FROG(f64)FROG";
        if(port=="beginning_state")return R"FROG(cluster<"inequality constraints":array<f64>,"lagrangian multipliers":array<f64>,"hessian":array<f64,rank=2>>)FROG";
        if(port=="ending_state")return R"FROG(cluster<"inequality constraints":array<f64>,"lagrangian multipliers":array<f64>,"hessian":array<f64,rank=2>>)FROG";
        if(port=="error_in")return R"FROG(cluster<"status":bool,"code":i32,"source":string>)FROG";
        if(port=="sqp_settings")return R"FROG(cluster<"constraint weight":f64,"maximum minor iterations":i32>)FROG";
        if(port=="criteria")return R"FROG(cluster<"function tolerance":f64,"parameter tolerance":f64,"max iterations":i32,"max function calls":i32,"gradient tolerance":f64,"max time (sec)":f64>)FROG";
        if(port=="error_out")return R"FROG(cluster<"status":bool,"code":i32,"source":string>)FROG";
    }
    if(id=="math.optimization.global"){
        if(port=="initial_parameters")return R"FROG(array<f64,rank=2>)FROG";
        if(port=="function")return R"FROG(ref<"connectivity.document.strict",cluster<"in_parameters":array<f64>,"in_data":variant,"in_selector":cluster<"objective_function":bool,"equality_constraint":bool,"inequality_constraint":bool>,"out_value":array<f64>,"out_equalities":array<f64>,"out_inequalities":array<f64>,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>)FROG";
        if(port=="data")return R"FROG(variant)FROG";
        if(port=="evaluations")return R"FROG(i32)FROG";
        if(port=="minimum")return R"FROG(array<f64>)FROG";
        if(port=="bounds")return R"FROG(cluster<"Min":array<f64>,"Max":array<f64>>)FROG";
        if(port=="cost")return R"FROG(array<f64>)FROG";
        if(port=="beginning_state")return R"FROG(cluster<"Population":array<cluster<"Parameters":array<f64>,"Objective Functions":array<f64>,"Equality Constraints":array<f64>,"Inequality Constraints":array<f64>>>,"Pareto Indexes":array<i32>>)FROG";
        if(port=="ending_state")return R"FROG(cluster<"Population":array<cluster<"Parameters":array<f64>,"Objective Functions":array<f64>,"Equality Constraints":array<f64>,"Inequality Constraints":array<f64>>>,"Pareto Indexes":array<i32>>)FROG";
        if(port=="error_in")return R"FROG(cluster<"status":bool,"code":i32,"source":string>)FROG";
        if(port=="evolution")return R"FROG(cluster<"population size":i32,"scale factor":f64,"crossover probability":f64,"bound mapping method":u16,"mutation method":u16,"crossover method":u16>)FROG";
        if(port=="criteria")return R"FROG(cluster<"max iterations":i32,"max function calls":i32,"max time (sec)":f64>)FROG";
        if(port=="error_out")return R"FROG(cluster<"status":bool,"code":i32,"source":string>)FROG";
    }

    if(port=="criteria")return R"FROG(cluster<"function tolerance":f64,"parameter tolerance":f64,"max iterations":i32,"max function calls":i32,"gradient tolerance":f64,"max time (sec)":f64>)FROG";
    if(port=="bounds")return R"FROG(cluster<"Xmin":array<f64>,"Xmax":array<f64>>)FROG";
    if(port=="inequalities")return R"FROG(cluster<"D":array<f64,rank=2>,"Imin":array<f64>,"Imax":array<f64>>)FROG";
    if(port=="function")return R"FROG(ref<"connectivity.document.strict",cluster<"in_parameters":array<f64>,"in_data":variant,"in_selector":cluster<"objective_function":bool,"gradient":bool>,"out_value":f64,"out_gradient":array<f64>,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>)FROG";
    if(port=="cg_settings")return R"FROG(cluster<"gradient method":enum<"labview.enum.5d0222e7b7096ed0cdc67119",u16>,"line minimization":enum<"labview.enum.192e79d4e540410c4e7b7acc",u16>>)FROG";
    if(port=="points" || port=="order")return "u32";
    if(port=="algorithm" || port=="line_minimization" || port=="step_type" || port=="gradient_method")return "u16";
    return original;
}
inline const FunctionBindingDefinition *optimizationDefinition(std::string_view id) {
    if(id.ends_with(".labview") && labViewOptimizationFunction(id.substr(0,id.size()-8)))id.remove_suffix(8);
    if(id.starts_with("frog.studio."))id.remove_prefix(12);
    return id.starts_with("math.optimization.")?findFunctionBindingDefinition(id):nullptr;
}
inline bool optimizationSignatureValid(std::string_view id,std::span<const CanonicalNumericAggregatePort> ports,
    std::string *message=nullptr,std::string *at=nullptr) {
    const auto reject=[&](std::string why,std::string_view port={}){if(message)*message=std::move(why);if(at)*at=port;return false;};
    const auto *definition=optimizationDefinition(id);
    const bool joinedBounds=id.ends_with(".constrained.labview");
    if(!definition||definition->ports.size()!=ports.size()+(joinedBounds?1:0))return reject("Optimization requires its complete registered connector signature.");
    std::set<std::pair<bool,std::string>> seen;
    for(const auto &port:ports){auto p=std::find_if(definition->ports.begin(),definition->ports.end(),[&](const auto &expected){return expected.portId==port.id&&(expected.direction==FunctionPortDirection::Input)==port.input;});
        if(p==definition->ports.end()||(joinedBounds && port.id=="constraint_bounds")||!seen.emplace(port.input,port.id).second)return reject("Unknown, reversed or duplicate Optimization connector.",port.id);
        const auto expected = id.ends_with(".labview") ?
            labViewOptimizationType(id,port.id,p->defaultValueType) : std::string_view(p->defaultValueType);
        auto type=binding::parseType(expected);
        if(id.ends_with(".labview") && port.id=="cg_settings" && port.input &&
           type.valid() && type.type.children.size()==2){
            auto &fields=type.type.children;
            fields[0].choiceKind=fields[1].choiceKind=binding::ChoiceKind::Enum;
            fields[0].choices={{"lv-ordinal-0","Fletcher-Reeves",0},{"lv-ordinal-1","Polak-Ribiere",1}};
            fields[1].choices={{"lv-ordinal-0","without derivatives",0},{"lv-ordinal-1","with derivatives",1}};
        }
        if(!type.valid()||!(type.type==port.type))return reject("Optimization requires its exact real rank, constraint record or strict objective type.",port.id);
        if(port.input&&p->requirement==FunctionPortRequirement::Required&&!port.connected)return reject("A required Optimization input has no source.",port.id);}
    return true;
}
}
