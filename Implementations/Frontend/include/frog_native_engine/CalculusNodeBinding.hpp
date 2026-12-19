#pragma once
#include <array>
#include "frog_native_engine/ApplicationControlTypes.hpp"
#include "frog_native_engine/CalculusBinding.hpp"
#include "frog_native_engine/FunctionBindingCatalog.hpp"

namespace frog::native_engine {
// Projects the selected public semantic variant without editing a document.
[[nodiscard]] const FunctionBindingDefinition *calculusBindingDefinition(
    std::string_view catalogId,std::string_view variant = {}) noexcept;

inline constexpr std::array<std::string_view,3> calculusReferenceSchemas{
    "ref<connectivity.document.strict,cluster<in_x:array<f64>,in_data:variant,out_value:array<f64>,out_diagnostic:cluster<status:bool,code:i32,source:string>>>",
    "ref<connectivity.document.strict,cluster<in_x:array<f64>,in_y:array<f64>,in_data:variant,out_value:array<f64>,out_diagnostic:cluster<status:bool,code:i32,source:string>>>",
    "ref<connectivity.document.strict,cluster<in_x:array<f64>,in_y:array<f64>,in_z:array<f64>,in_data:variant,out_value:array<f64>,out_diagnostic:cluster<status:bool,code:i32,source:string>>>"};

// Strict callback references transport only a typed NULL without a program.
// A live callable still needs the validated native artifact and authority.
[[nodiscard]] inline bool isCalculusCallbackType(const binding::TypeRef &type) {
    if(type.kind!=binding::TypeKind::Reference || type.name!="connectivity.document.strict" ||
       type.children.size()!=1) return false;
    static const std::array signatures{
        binding::parseType(calculusReferenceSchemas[0]).type,
        binding::parseType(calculusReferenceSchemas[1]).type,
        binding::parseType(calculusReferenceSchemas[2]).type,
        binding::parseType(R"FROG(ref<connectivity.document.strict,cluster<in_t:f64,in_x:f64,in_data:variant,out_value:f64,out_diagnostic:cluster<status:bool,code:i32,source:string>>>)FROG").type,
        binding::parseType(R"FROG(ref<connectivity.document.strict,cluster<in_t:f64,in_x:f64,in_y:f64,in_data:variant,out_value:f64,out_diagnostic:cluster<status:bool,code:i32,source:string>>>)FROG").type,
        binding::parseType(R"FROG(ref<connectivity.document.strict,cluster<in_x:f64,in_y:f64,in_data:variant,out_value:f64,out_diagnostic:cluster<status:bool,code:i32,source:string>>>)FROG").type,
        binding::parseType(R"FROG(ref<connectivity.document.strict,cluster<in_x:f64,in_data:variant,out_value:f64>>)FROG").type,
        binding::parseType(R"FROG(ref<connectivity.document.strict,cluster<in_x:array<f64>,in_data:variant,out_value:array<f64>>>)FROG").type,
        binding::parseType(R"FROG(ref<connectivity.document.strict,cluster<in_parameters:array<f64>,in_x:array<f64>,in_data:variant,in_selector:cluster<model_function:bool,gradient:bool>,out_value:array<f64>,out_gradient:array<f64,rank=2>,out_diagnostic:cluster<status:bool,code:i32,source:string>>>)FROG").type,
        binding::parseType(R"FROG(ref<connectivity.document.strict,cluster<in_parameters:array<f64>,in_data:variant,in_selector:cluster<objective_function:bool,gradient:bool>,out_value:f64,out_gradient:array<f64>,out_diagnostic:cluster<status:bool,code:i32,source:string>>>)FROG").type,
        binding::parseType(R"FROG(ref<connectivity.document.strict,cluster<in_parameters:array<f64>,in_data:variant,in_selector:cluster<objective_function:bool,equality_constraint:bool,inequality_constraint:bool>,out_value:array<f64>,out_equalities:array<f64>,out_inequalities:array<f64>,out_diagnostic:cluster<status:bool,code:i32,source:string>>>)FROG").type,
        binding::parseType(R"FROG(ref<connectivity.document.strict,cluster<in_parameters:array<f64>,in_data:variant,in_selector:cluster<objective_function:bool,equality_constraint:bool,inequality_constraint:bool>,out_value:f64,out_equalities:array<f64>,out_inequalities:array<f64>,out_diagnostic:cluster<status:bool,code:i32,source:string>>>)FROG").type,
        binding::parseType(R"FROG(ref<connectivity.document.strict,cluster<in_t:f64,in_X:array<f64>,in_dX:array<f64>,in_data:variant,out_residual:array<f64>,out_diagnostic:cluster<status:bool,code:i32,source:string>>>)FROG").type,
        binding::parseType(R"FROG(ref<connectivity.document.strict,cluster<in_t:f64,in_X:array<f64>,in_data:variant,out_dX:array<f64>,out_diagnostic:cluster<status:bool,code:i32,source:string>>>)FROG").type};
    for(const auto &candidate : signatures) if(binding::fullTypeEqual(type,candidate)) return true;
    return false;
}
[[nodiscard]] inline bool isSceneReferenceType(const binding::TypeRef &type) {
    return type==binding::TypeRef::reference("graphics.scene3d");
}
[[nodiscard]] inline bool isNullSceneReference(const ApplicationControlNode &node,const binding::TypeRef &type) {
    return isSceneReferenceType(type) && node.expectedClass==type.name && !node.valueType.known() &&
        node.kind==ApplicationControlKind::Reference && node.target.kind==ApplicationControlTargetKind::Unbound &&
        node.target.ownerDocumentId.empty() && node.target.widgetId.empty() && node.properties.empty() &&
        node.parameters.empty() && node.methodId.empty();
}
[[nodiscard]] inline bool isNullCalculusCallback(const ApplicationControlNode &node,const binding::TypeRef &type) {
    return node.kind==ApplicationControlKind::Reference && node.target.kind==ApplicationControlTargetKind::Unbound &&
        node.target.ownerDocumentId.empty() && node.target.widgetId.empty() && node.expectedClass==type.name &&
        node.properties.empty() && node.parameters.empty() && node.methodId.empty() && isCalculusCallbackType(type) &&
        binding::fullTypeEqual(node.valueType,type.children.front());
}

[[nodiscard]] inline constexpr unsigned calculusCallbackDimensions(std::string_view variant) noexcept {
    if (variant.starts_with("labview_")) variant.remove_prefix(8);
    if (variant=="function_1d") return 1;
    if (variant=="function_2d") return 2;
    if (variant=="function_3d") return 3;
    return 0;
}

// Explicit paired-point callback profiles. Dimensions outside 1..3 return an
// empty identity/schema; an unrelated strict document reference is not a cast.
[[nodiscard]] std::string_view calculusFunctionReferenceOperation(unsigned dimensions) noexcept;
[[nodiscard]] std::string_view calculusFunctionReferenceSchema(unsigned dimensions) noexcept;
[[nodiscard]] unsigned calculusFunctionReferenceDimensions(std::string_view operation) noexcept;
} // namespace frog::native_engine
