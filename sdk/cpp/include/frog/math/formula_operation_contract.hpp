#pragma once
// SPDX-License-Identifier: Apache-2.0
#include <string_view>
#include <optional>
#include <iterator>
namespace frog::math::formula {
inline constexpr std::string_view profile="frog.studio.formula.evaluation@1";
enum class Operation {
    EvalString, SingleScalar, SingleArray, MultiScalar, MultiArray, ParsedString,
    Node, ParsedNode, YOptimal, YParameters, Surface, SurfaceParameters,
    XYZ, XYZParameters, XY, XYOptimal, XYParameters, Polar, PolarOptimal,
    CurveLength, Differentiation, Integration, Limit,
    SubstituteVariables,
    ParseTable, EvalTable,
    ParseNodeTable, EvalNodeTable,
    PartialDerivatives,
    NewtonRaphson, Ridders,
    AllZeros,
    ZerosExtrema,
    SystemRoot,
    SystemRoots,
    ExtremaXY,
    NewtonVI, RiddersVI, RootsVI, SystemRootVI, SystemRootsVI
};

namespace operation_contract_detail {
constexpr std::string_view names[]={"eval_string","single_scalar","single_array","multi_scalar","multi_array","parsed_string","node","parsed_node","y_optimal","y_parameters","surface","surface_parameters","xyz","xyz_parameters","xy","xy_optimal","xy_parameters","polar","polar_optimal","curve_length","differentiation","integration","limit","substitute_variables","parse_table","eval_table","parse_node_table","eval_node_table","partial_derivatives","newton_raphson","ridders","all_zeros","zeros_extrema","system_root","system_roots","extrema_xy","newton_vi","ridders_vi","roots_vi","system_root_vi","system_roots_vi"};
constexpr std::string_view ids[]={"frog.studio.math.formula.eval_string","frog.studio.math.formula.single_scalar","frog.studio.math.formula.single_array","frog.studio.math.formula.multi_scalar","frog.studio.math.formula.multi_array","frog.studio.math.formula.parsed_string","frog.studio.math.formula.node","frog.studio.math.formula.parsed_node","frog.studio.math.formula.y_optimal","frog.studio.math.formula.y_parameters","frog.studio.math.formula.surface","frog.studio.math.formula.surface_parameters","frog.studio.math.formula.xyz","frog.studio.math.formula.xyz_parameters","frog.studio.math.formula.xy","frog.studio.math.formula.xy_optimal","frog.studio.math.formula.xy_parameters","frog.studio.math.formula.polar","frog.studio.math.formula.polar_optimal","frog.studio.math.formula.curve_length","frog.studio.math.formula.differentiation","frog.studio.math.formula.integration","frog.studio.math.formula.limit","frog.studio.math.formula.substitute_variables","frog.studio.math.formula.parse_table","frog.studio.math.formula.eval_table","frog.studio.math.formula.parse_node_table","frog.studio.math.formula.eval_node_table","frog.studio.math.formula.partial_derivatives","frog.studio.math.formula.newton_raphson","frog.studio.math.formula.ridders","frog.studio.math.formula.all_zeros","frog.studio.math.formula.zeros_extrema","frog.studio.math.formula.system_root","frog.studio.math.formula.system_roots","frog.studio.math.formula.extrema_xy","frog.studio.math.formula.newton_vi","frog.studio.math.formula.ridders_vi","frog.studio.math.formula.roots_vi","frog.studio.math.formula.system_root_vi","frog.studio.math.formula.system_roots_vi"};
}
inline std::optional<Operation> parseOperationId(std::string_view id)noexcept{for(std::size_t i=0;i<std::size(operation_contract_detail::ids);++i)if(id==operation_contract_detail::ids[i])return static_cast<Operation>(i);return{};}
inline std::string_view operationId(Operation op)noexcept{const auto i=static_cast<unsigned>(op);return i<std::size(operation_contract_detail::ids)?operation_contract_detail::ids[i]:std::string_view{};}
inline std::optional<Operation> operation(std::string_view id)noexcept{if(const auto o=parseOperationId(id))return o;if(id.starts_with("math.formula."))id.remove_prefix(13);for(std::size_t i=0;i<std::size(operation_contract_detail::names);++i)if(id==operation_contract_detail::names[i])return static_cast<Operation>(i);return{};}
inline std::string_view operationName(Operation op)noexcept{const auto i=static_cast<unsigned>(op);return i<std::size(operation_contract_detail::names)?operation_contract_detail::names[i]:std::string_view{};}
}
