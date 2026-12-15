#pragma once
#include "frog_native_engine/FittingBinding.hpp"
#include "frog_native_engine/OptimizationBinding.hpp"
#include "frog_native_engine/FunctionBindingCatalog.hpp"
#include "frog_native_engine/FrogDraftData.hpp"

namespace frog::native_engine {
inline constexpr std::string_view fittingModelReferenceOperation="frog.studio.math.fitting.model_reference.owned.v1";
inline constexpr std::string_view fittingModelReferenceSchema="ref<connectivity.document.strict,cluster<in_x:f64,in_parameters:array<f64>,in_data:variant,out_value:f64,out_gradient:array<f64>,out_diagnostic:cluster<status:bool,code:i32,source:string>>>";
// Strict, compiled model sources. Keep the existing optimization identifiers
// and distinguish differential callbacks from ordinary objective functions.
inline unsigned numericalModelKind(std::string_view id) noexcept {
 if(id=="frog.studio.math.ode.function_reference.v1")return 4;
 if(id=="frog.studio.math.dae.function_reference.v1")return 5;
 if(id=="frog.studio.math.pde.function_reference.tx.v1")return 6;
 if(id=="frog.studio.math.pde.function_reference.txy.v1")return 7;
 if(id=="frog.studio.math.pde.function_reference.xy.v1")return 8;
 return optimizationReferenceKind(id);
}
inline bool nativeNumericalModelReference(std::string_view id) noexcept {
 return id==fittingModelReferenceOperation||numericalModelKind(id)!=0;
}
inline std::string_view nativeNumericalModelSchema(std::string_view id) noexcept {
 if(numericalModelKind(id)==4)return R"MODEL(ref<"connectivity.document.strict",cluster<"in_t":f64,"in_X":array<f64>,"in_data":variant,"out_dX":array<f64>,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>)MODEL";
 if(numericalModelKind(id)==5)return R"MODEL(ref<"connectivity.document.strict",cluster<"in_t":f64,"in_X":array<f64>,"in_dX":array<f64>,"in_data":variant,"out_residual":array<f64>,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>)MODEL";
 if(numericalModelKind(id)==6)return R"MODEL(ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>)MODEL";
 if(numericalModelKind(id)==7)return R"MODEL(ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_y":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>)MODEL";
 if(numericalModelKind(id)==8)return R"MODEL(ref<"connectivity.document.strict",cluster<"in_x":f64,"in_y":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>)MODEL";
 return id==fittingModelReferenceOperation?fittingModelReferenceSchema:optimizationReferenceSchema(optimizationReferenceKind(id));
}
inline std::string_view optimizationRecipeProfile(unsigned kind) noexcept {
 constexpr std::string_view profiles[]{"frog.studio.math.optimization.objective.scalar.source@1","frog.studio.math.optimization.objective.constrained.source@1","frog.studio.math.optimization.objective.vector.source@1"};
 return kind>=1&&kind<=3?profiles[kind-1]:std::string_view{};
}
inline unsigned optimizationRecipeKind(std::string_view profile) noexcept {
 for(unsigned k=1;k<=3;++k)if(profile==optimizationRecipeProfile(k))return k;return 0;
}
struct OptimizationCallableRole {std::string_view id,type;bool input;};
inline std::span<const OptimizationCallableRole> optimizationCallableRoles(unsigned kind) noexcept {
 static constexpr OptimizationCallableRole scalar[]{
  {"parameters","array<f64>",true},{"data","variant",true},{"value","f64",false},{"diagnostic","cluster<status:bool,code:i32,source:string>",false}};
 static constexpr OptimizationCallableRole constrained[]{
  {"parameters","array<f64>",true},{"data","variant",true},{"value","f64",false},{"equalities","array<f64>",false},{"inequalities","array<f64>",false},{"diagnostic","cluster<status:bool,code:i32,source:string>",false}};
 static constexpr OptimizationCallableRole vector[]{
  {"parameters","array<f64>",true},{"data","variant",true},{"value","array<f64>",false},{"equalities","array<f64>",false},{"inequalities","array<f64>",false},{"diagnostic","cluster<status:bool,code:i32,source:string>",false}};
 if(kind==1)return scalar;if(kind==2)return constrained;if(kind==3)return vector;return {};
}
inline std::string_view numericalRecipeProfile(unsigned kind) noexcept {
 if(kind==4)return "frog.studio.math.ode.function.source@1";
 if(kind==5)return "frog.studio.math.dae.function.source@1";
 if(kind==6)return "frog.studio.math.pde.function.tx.source@1";
 if(kind==7)return "frog.studio.math.pde.function.txy.source@1";
 if(kind==8)return "frog.studio.math.pde.function.xy.source@1";
 return optimizationRecipeProfile(kind);
}
inline unsigned numericalRecipeKind(std::string_view profile) noexcept {
 if(profile==numericalRecipeProfile(4))return 4;
 if(profile==numericalRecipeProfile(5))return 5;
 if(profile==numericalRecipeProfile(6))return 6;
 if(profile==numericalRecipeProfile(7))return 7;
 if(profile==numericalRecipeProfile(8))return 8;
 return optimizationRecipeKind(profile);
}
inline std::span<const OptimizationCallableRole> numericalCallableRoles(unsigned kind) noexcept {
 static constexpr OptimizationCallableRole ode[]{
  {"t","f64",true},{"X","array<f64>",true},{"data","variant",true},
  {"dX","array<f64>",false},{"diagnostic","cluster<status:bool,code:i32,source:string>",false}};
 static constexpr OptimizationCallableRole dae[]{
  {"t","f64",true},{"X","array<f64>",true},{"dX","array<f64>",true},{"data","variant",true},
  {"residual","array<f64>",false},{"diagnostic","cluster<status:bool,code:i32,source:string>",false}};
 if(kind==4)return ode;
 if(kind==5)return dae;
 static constexpr OptimizationCallableRole tx[]{{"t","f64",true},{"x","f64",true},{"data","variant",true},
     {"value","f64",false},{"diagnostic","cluster<status:bool,code:i32,source:string>",false}};
 if(kind==6)return tx;
 static constexpr OptimizationCallableRole txy[]{{"t","f64",true},{"x","f64",true},{"y","f64",true},{"data","variant",true},
     {"value","f64",false},{"diagnostic","cluster<status:bool,code:i32,source:string>",false}};
 if(kind==7)return txy;
 static constexpr OptimizationCallableRole xy[]{{"x","f64",true},{"y","f64",true},{"data","variant",true},
     {"value","f64",false},{"diagnostic","cluster<status:bool,code:i32,source:string>",false}};
 if(kind==8)return xy;
 return optimizationCallableRoles(kind);
}
// Projects the shared semantic laws for the authored variant. It does not
// specialize by layout, resolve dependencies, evaluate a model or repair data.
[[nodiscard]] const FunctionBindingDefinition *functionBindingDefinitionForNode(
    const DiagramNode &) noexcept;
[[nodiscard]] const FunctionBindingDefinition *fittingBindingDefinition(
    std::string_view catalogId,std::string_view variant = {}) noexcept;
}
