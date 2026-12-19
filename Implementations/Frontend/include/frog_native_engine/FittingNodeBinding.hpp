#pragma once
#include "frog_native_engine/FittingBinding.hpp"
#include "frog_native_engine/OptimizationBinding.hpp"
#include "frog_native_engine/FunctionBindingCatalog.hpp"
#include "frog_native_engine/FrogDraftData.hpp"

namespace frog::native_engine {
inline constexpr std::string_view fittingModelReferenceOperation="frog.studio.math.fitting.model_reference.owned.v1";
inline constexpr std::string_view fittingModelReferenceSchema="ref<connectivity.document.strict,cluster<in_x:f64,in_parameters:array<f64>,in_data:variant,out_value:f64,out_gradient:array<f64>,out_diagnostic:cluster<status:bool,code:i32,source:string>>>";
inline unsigned numericalReferenceKindForFunction(std::string_view id) noexcept {
 if(id.starts_with("frog.studio."))id.remove_prefix(12);
 if(id=="math.ode.solve.reference")return 4;
 if(id=="math.dae.radau_iia5.reference")return 5;
 if(id=="math.pde.define_equation.heat1d.reference")return 6;
 if(id=="math.pde.define_boundary.heat1d.reference")return 6;
 if(id=="math.pde.define_initial.heat1d.reference")return 6;
 if(id=="math.pde.define_equation.wave1d.reference")return 6;
 if(id=="math.pde.define_boundary.wave1d.reference")return 6;
 if(id=="math.pde.define_initial.wave1d.reference")return 6;
 if(id=="math.pde.define_equation.heat2d.reference")return 7;
 if(id=="math.pde.define_boundary.heat2d.reference")return 7;
 if(id=="math.pde.define_initial.heat2d.reference")return 7;
 if(id=="math.pde.define_equation.wave2d.reference")return 7;
 if(id=="math.pde.define_boundary.wave2d.reference")return 7;
 if(id=="math.pde.define_initial.wave2d.reference")return 7;
 if(id=="math.pde.define_equation.helmholtz2d.reference")return 8;
 if(id=="math.pde.define_boundary.helmholtz2d.rectangle.reference")return 8;
 if(id=="math.formula.newton_vi")return 9;
 if(id=="math.formula.ridders_vi")return 9;
 if(id=="math.formula.roots_vi")return 9;
 if(id=="math.formula.system_root_vi")return 10;
 if(id=="math.formula.system_roots_vi")return 10;
 return optimizationReferenceKindForFunction(id);
}
inline std::string_view numericalReferenceOperation(unsigned kind) noexcept {
 if(kind==12)return "frog.studio.math.optimization.labview_local_reference.v1";
 if(kind==13)return "frog.studio.math.optimization.labview_constrained_reference.v1";
 if(kind==14)return "frog.studio.math.optimization.labview_global_reference.v1";
 if(kind==11)return "frog.studio.math.fitting.vector_model_reference.v1";
 if(kind==4)return "frog.studio.math.ode.function_reference.v1";
 if(kind==5)return "frog.studio.math.dae.function_reference.v1";
 if(kind==6)return "frog.studio.math.pde.function_reference.tx.v1";
 if(kind==7)return "frog.studio.math.pde.function_reference.txy.v1";
 if(kind==8)return "frog.studio.math.pde.function_reference.xy.v1";
 if(kind==9)return "frog.studio.math.formula.function_reference.scalar.v1";
 if(kind==10)return "frog.studio.math.formula.function_reference.system.v1";
 return optimizationReferenceOperation(kind);
}
inline unsigned numericalReferenceKind(std::string_view id) noexcept {
 for(unsigned k=4;k<=14;++k)if(id==numericalReferenceOperation(k))return k;
 return optimizationReferenceKind(id);
}
inline std::string_view numericalReferenceSchema(unsigned kind) noexcept {
 if(kind==12)return "ref<connectivity.document.strict,cluster<in_parameters:array<f64>,in_data:variant,in_selector:cluster<objective_function:bool,gradient:bool>,out_value:f64,out_gradient:array<f64>,out_diagnostic:cluster<status:bool,code:i32,source:string>>>";
 if(kind==13)return "ref<connectivity.document.strict,cluster<in_parameters:array<f64>,in_data:variant,in_selector:cluster<objective_function:bool,equality_constraint:bool,inequality_constraint:bool>,out_value:f64,out_equalities:array<f64>,out_inequalities:array<f64>,out_diagnostic:cluster<status:bool,code:i32,source:string>>>";
 if(kind==14)return "ref<connectivity.document.strict,cluster<in_parameters:array<f64>,in_data:variant,in_selector:cluster<objective_function:bool,equality_constraint:bool,inequality_constraint:bool>,out_value:array<f64>,out_equalities:array<f64>,out_inequalities:array<f64>,out_diagnostic:cluster<status:bool,code:i32,source:string>>>";
 if(kind==11)return "ref<connectivity.document.strict,cluster<in_parameters:array<f64>,in_x:array<f64>,in_data:variant,in_selector:cluster<model_function:bool,gradient:bool>,out_value:array<f64>,out_gradient:array<f64,rank=2>,out_diagnostic:cluster<status:bool,code:i32,source:string>>>";
 if(kind==4)return "ref<connectivity.document.strict,cluster<in_t:f64,in_X:array<f64>,in_data:variant,out_dX:array<f64>,out_diagnostic:cluster<status:bool,code:i32,source:string>>>";
 if(kind==5)return "ref<connectivity.document.strict,cluster<in_t:f64,in_X:array<f64>,in_dX:array<f64>,in_data:variant,out_residual:array<f64>,out_diagnostic:cluster<status:bool,code:i32,source:string>>>";
 if(kind==6)return "ref<connectivity.document.strict,cluster<in_t:f64,in_x:f64,in_data:variant,out_value:f64,out_diagnostic:cluster<status:bool,code:i32,source:string>>>";
 if(kind==7)return "ref<connectivity.document.strict,cluster<in_t:f64,in_x:f64,in_y:f64,in_data:variant,out_value:f64,out_diagnostic:cluster<status:bool,code:i32,source:string>>>";
 if(kind==8)return "ref<connectivity.document.strict,cluster<in_x:f64,in_y:f64,in_data:variant,out_value:f64,out_diagnostic:cluster<status:bool,code:i32,source:string>>>";
 if(kind==9)return "ref<connectivity.document.strict,cluster<in_x:f64,in_data:variant,out_value:f64>>";
 if(kind==10)return "ref<connectivity.document.strict,cluster<in_x:array<f64>,in_data:variant,out_value:array<f64>>>";
 return optimizationReferenceSchema(kind);
}
inline unsigned numericalModelKind(std::string_view id) noexcept { return numericalReferenceKind(id); }
inline bool nativeNumericalModelReference(std::string_view id) noexcept {
 return id==fittingModelReferenceOperation||numericalReferenceKind(id)!=0;
}
inline std::string_view nativeNumericalModelSchema(std::string_view id) noexcept {
 return id==fittingModelReferenceOperation?fittingModelReferenceSchema:numericalReferenceSchema(numericalReferenceKind(id));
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
 if(kind==12)return "frog.studio.math.optimization.labview_local.source@1";
 if(kind==13)return "frog.studio.math.optimization.labview_constrained.source@1";
 if(kind==14)return "frog.studio.math.optimization.labview_global.source@1";
 if(kind==11)return "frog.studio.math.fitting.vector_model.source@1";
 if(kind==4)return "frog.studio.math.ode.function.source@1";
 if(kind==5)return "frog.studio.math.dae.function.source@1";
 if(kind==6)return "frog.studio.math.pde.function.tx.source@1";
 if(kind==7)return "frog.studio.math.pde.function.txy.source@1";
 if(kind==8)return "frog.studio.math.pde.function.xy.source@1";
 if(kind==9)return "frog.studio.math.formula.scalar.source@1";
 if(kind==10)return "frog.studio.math.formula.system.source@1";
 return optimizationRecipeProfile(kind);
}
inline unsigned numericalRecipeKind(std::string_view profile) noexcept {
 for(unsigned k=4;k<=14;++k)if(profile==numericalRecipeProfile(k))return k;
 return optimizationRecipeKind(profile);
}
inline std::span<const OptimizationCallableRole> numericalCallableRoles(unsigned kind) noexcept {
 static constexpr OptimizationCallableRole nilocal[]{{"parameters","array<f64>",true},{"data","variant",true},{"selector","cluster<objective_function:bool,gradient:bool>",true},{"value","f64",false},{"gradient","array<f64>",false},{"diagnostic","cluster<status:bool,code:i32,source:string>",false}};
 if(kind==12)return nilocal;
 static constexpr OptimizationCallableRole niconstrained[]{{"parameters","array<f64>",true},{"data","variant",true},{"selector","cluster<objective_function:bool,equality_constraint:bool,inequality_constraint:bool>",true},{"value","f64",false},{"equalities","array<f64>",false},{"inequalities","array<f64>",false},{"diagnostic","cluster<status:bool,code:i32,source:string>",false}};
 if(kind==13)return niconstrained;
 static constexpr OptimizationCallableRole niglobal[]{{"parameters","array<f64>",true},{"data","variant",true},{"selector","cluster<objective_function:bool,equality_constraint:bool,inequality_constraint:bool>",true},{"value","array<f64>",false},{"equalities","array<f64>",false},{"inequalities","array<f64>",false},{"diagnostic","cluster<status:bool,code:i32,source:string>",false}};
 if(kind==14)return niglobal;
 static constexpr OptimizationCallableRole vectorFit[]{{"parameters","array<f64>",true},{"x","array<f64>",true},{"data","variant",true},{"selector","cluster<model_function:bool,gradient:bool>",true},{"value","array<f64>",false},{"gradient","array<f64,rank=2>",false},{"diagnostic","cluster<status:bool,code:i32,source:string>",false}};
 if(kind==11)return vectorFit;
 static constexpr OptimizationCallableRole ode[]{{"t","f64",true},{"X","array<f64>",true},{"data","variant",true},{"dX","array<f64>",false},{"diagnostic","cluster<status:bool,code:i32,source:string>",false}};
 if(kind==4)return ode;
 static constexpr OptimizationCallableRole dae[]{{"t","f64",true},{"X","array<f64>",true},{"dX","array<f64>",true},{"data","variant",true},{"residual","array<f64>",false},{"diagnostic","cluster<status:bool,code:i32,source:string>",false}};
 if(kind==5)return dae;
 static constexpr OptimizationCallableRole tx[]{{"t","f64",true},{"x","f64",true},{"data","variant",true},{"value","f64",false},{"diagnostic","cluster<status:bool,code:i32,source:string>",false}};
 if(kind==6)return tx;
 static constexpr OptimizationCallableRole txy[]{{"t","f64",true},{"x","f64",true},{"y","f64",true},{"data","variant",true},{"value","f64",false},{"diagnostic","cluster<status:bool,code:i32,source:string>",false}};
 if(kind==7)return txy;
 static constexpr OptimizationCallableRole xy[]{{"x","f64",true},{"y","f64",true},{"data","variant",true},{"value","f64",false},{"diagnostic","cluster<status:bool,code:i32,source:string>",false}};
 if(kind==8)return xy;
 static constexpr OptimizationCallableRole scalar[]{{"x","f64",true},{"data","variant",true},{"value","f64",false}};
 static constexpr OptimizationCallableRole system[]{{"x","array<f64>",true},{"data","variant",true},{"value","array<f64>",false}};
 if(kind==9)return scalar;
 if(kind==10)return system;
 return optimizationCallableRoles(kind);
}
// Projects the shared semantic laws for the authored variant. It does not
// specialize by layout, resolve dependencies, evaluate a model or repair data.
[[nodiscard]] const FunctionBindingDefinition *functionBindingDefinitionForNode(
    const DiagramNode &) noexcept;
[[nodiscard]] const FunctionBindingDefinition *fittingBindingDefinition(
    std::string_view catalogId,std::string_view variant = {}) noexcept;
}
