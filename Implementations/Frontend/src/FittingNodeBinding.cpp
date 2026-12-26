#include "frog_native_engine/CanonicalNumericAggregate.hpp"
#include "frog_native_engine/FittingNodeBinding.hpp"
#include "frog_native_engine/HardwareEnumBinding.hpp"
#include "frog_native_engine/CanonicalDifferentialNative.hpp"
#include "frog_native_engine/FunctionPortIdentities.hpp"
#include "frog_native_engine/CalculusNodeBinding.hpp"
#include "frog_native_engine/StatisticsNodeBinding.hpp"
#include "frog_native_engine/InterpolationNodeBinding.hpp"
#include "frog_native_engine/GeometryNodeBinding.hpp"
#include <map>
#include <array>
#include <mutex>

namespace frog::native_engine {
const FunctionBindingDefinition *fittingBindingDefinition(std::string_view id,std::string_view variant) noexcept {
    const auto operation=fittingOperationId(id,variant);
    if(operation.empty())return nullptr;
    static const auto definitions=[] {
        std::map<std::string,FunctionBindingDefinition,std::less<>> result;
        for(const auto &function:fittingFunctions()) {
            const auto *base=findFunctionBindingDefinition(function.catalogId);
            if(!base)continue;
            for(const auto &choice:fittingVariants(function.catalogId)) {
                auto definition=*base;
                definition.implementationId=std::string(choice.operationId);
                definition.ports.clear();
                for(const bool input:{true,false}) {
                    const auto ids=input?fittingInputPortIds(choice.operationId):fittingOutputPortIds(choice.operationId);
                    for(const auto port:ids) {
                        const auto resolved=resolveFittingPort(choice.operationId,port);
                        if(!resolved.resolution.accepted() || !resolved.resolution.type.known())continue;
                        const auto &type=resolved.resolution.type;
                        FunctionPortBinding portBinding;
                        portBinding.portId=port;portBinding.displayName=fittingPortDisplayName(choice.operationId,port);
                        portBinding.direction=input?FunctionPortDirection::Input:FunctionPortDirection::Output;
                        portBinding.typeExpression=type.canonical();portBinding.defaultValueType=type.canonical();
                        portBinding.requirement=input&&fittingInputRequired(choice.operationId,port)
                            ?FunctionPortRequirement::Required:FunctionPortRequirement::Optional;
                        portBinding.connectionPolicy=type.numeric()?FunctionPortConnectionPolicy::NumericImplicit:
                            type.kind==binding::TypeKind::Array && type.children.size()==1 && type.children[0].numeric()
                            ?FunctionPortConnectionPolicy::NumericArrayImplicit:FunctionPortConnectionPolicy::Exact;
                        definition.ports.push_back(std::move(portBinding));
                    }
                }
                definition.minimumInputCount=definition.maximumInputCount=fittingInputPortIds(choice.operationId).size();
                result.emplace(choice.operationId,std::move(definition));
            }
        }
        return result;
    }();
    const auto found=definitions.find(operation);return found==definitions.end()?nullptr:&found->second;
}
#include "HardwareEnumBinding.inc"

const FunctionBindingDefinition *functionBindingDefinitionForNode(const DiagramNode &node) noexcept {
    if (hardware_enum::marked(node.type)) return hardware_enum::definition(node);
    static constexpr std::array<std::string_view,9> tileIds{
        "array.tensor.concat","array.tensor.split","array.tensor.min","array.tensor.max","array.tensor.sum","array.tensor.mean","array.tensor.sequence-construct","array.tensor.ml-feature-vectorizer","array.tensor.einsum"};
    const auto *math=tensorMath(node.type);
    const auto *view=tensorView(node.type);
    const std::string_view catalog=math?math->catalog:(view?view->catalog:std::string_view{});
    const auto tile=std::find(tileIds.begin(),tileIds.end(),catalog);
    if (tile!=tileIds.end()) {
        struct CachedDefinition {
            std::once_flag initialized;
            FunctionBindingDefinition definition;
        };
        using ArityDefinitions = std::array<CachedDefinition, frog::semantics::onnx_arity::maximumTensorArity>;
        static std::array<ArityDefinitions, tileIds.size()> definitions{};
        const auto kind = static_cast<std::size_t>(tile - tileIds.begin());
        const auto count = arrayPaletteCount(catalog, node.arrayFunctionTerminals);
        auto &cached = definitions[kind][count - 1];
        std::call_once(cached.initialized, [&] {
            const auto *base = findFunctionBindingDefinition(catalog);
            if (!base) return;
            const bool output = catalog == "array.tensor.split";
            const auto *slot = findFunctionBindingPort(*base, output ? "result" : "data");
            if (!slot) return;
            auto &definition = cached.definition;
            definition = *base;
            for (unsigned index = 1; index < count; ++index) {
                auto next = *slot;
                next.portId = tensorArrayPortId(slot->portId, index);
                next.displayName += " " + std::to_string(index + 1);
                definition.ports.push_back(std::move(next));
            }
            if (!output) {
                definition.minimumInputCount += count - 1;
                definition.maximumInputCount += count - 1;
            }
        });
        return &cached.definition;
    }

    if(node.kind=="calculus_function_reference")if(const auto d=calculusFunctionReferenceDimensions(node.type);d) {
        static const auto definitions=[] {
            std::array<FunctionBindingDefinition,3> out;
            for(unsigned d=1;d<=3;++d){auto &definition=out[d-1];definition.implementationId=calculusFunctionReferenceOperation(d);
                FunctionPortBinding p;p.portId="reference";p.displayName="Integrand Reference";p.direction=FunctionPortDirection::Output;
                p.typeExpression=calculusFunctionReferenceSchema(d);p.defaultValueType=p.typeExpression;p.connectionPolicy=FunctionPortConnectionPolicy::Exact;
                definition.ports.push_back(std::move(p));}
            return out;
        }();return &definitions[d-1];
    }

    if(node.kind=="fitting_model_reference"&&numericalReferenceKind(node.type)) {
        static const auto definitions=[] {std::array<FunctionBindingDefinition,14> out;
            for(unsigned k=1;k<=14;++k){auto &d=out[k-1];d.implementationId=numericalReferenceOperation(k);
                FunctionPortBinding p;p.portId="reference";p.displayName=k>=4 && k<=8?"Differential Function Reference":k>=4?"Function Reference":"Objective Reference";p.direction=FunctionPortDirection::Output;
                p.typeExpression=numericalReferenceSchema(k);p.defaultValueType=p.typeExpression;p.connectionPolicy=FunctionPortConnectionPolicy::Exact;d.ports.push_back(std::move(p));}
            return out;}();return &definitions[numericalReferenceKind(node.type)-1];
    }
    if(node.kind=="fitting_model_reference"&&node.type==fittingModelReferenceOperation) {
        static const auto model=[] {
            FunctionBindingDefinition result;
            result.implementationId=fittingModelReferenceOperation;
            FunctionPortBinding port;port.portId="reference";port.displayName="Model Reference";
            port.direction=FunctionPortDirection::Output;port.typeExpression=fittingModelReferenceSchema;
            port.defaultValueType=fittingModelReferenceSchema;port.connectionPolicy=FunctionPortConnectionPolicy::Exact;
            result.ports.push_back(std::move(port));return result;
        }();return &model;
    }
    if(isGeometryFunction(node.type))return geometryBindingDefinition(node.type,node.geometryVariant);
    if(isInterpolationFunction(node.type))return interpolationBindingDefinition(node.type,node.interpolationVariant);
    if(isStatisticsFunction(node.type))return statisticsBindingDefinition(node);
    if(isCalculusFunction(node.type))return calculusBindingDefinition(node.type,node.calculusVariant);
    if(isFittingFunction(node.type))return fittingBindingDefinition(node.type,node.fittingVariant);
    if(node.labViewOde && isLabViewOde(node.type)) {
        static const auto definitions=[] {
            std::map<std::string,FunctionBindingDefinition,std::less<>> result;
            for(std::string_view id:{"math.ode.solve","math.ode.solve.reference","math.dae.radau_iia5","math.dae.radau_iia5.reference"}){
                if(const auto *base=canonicalDifferentialDefinition(id)){
                    auto &d=result.emplace(std::string(id),*base).first->second;
                    for(auto &port:d.ports){
                        auto t=importedDifferentialFieldType(d.definitionId+".labview",port.portId,port.defaultValueType);
                        if(t!=port.defaultValueType){port.typeExpression=t;port.defaultValueType=t;}
                    }
                }
            }
            return result;
        }();
        const auto *base=canonicalDifferentialDefinition(node.type);
        if(!base)return nullptr;
        const auto found=definitions.find(base->catalogId);
        return found==definitions.end()?base:&found->second;
    }
    if(node.labViewOptimization && labViewOptimizationFunction(node.type)){
        static const auto definitions=[]{
            std::map<std::string_view, FunctionBindingDefinition, std::less<>> result;
            for(std::string_view id:{"math.optimization.brent","math.optimization.cg_nd","math.optimization.chebyshev","math.optimization.constrained","math.optimization.global","math.optimization.golden","math.optimization.lp","math.optimization.minima_1d","math.optimization.minima_nd","math.optimization.qp.as","math.optimization.qp.ip","math.optimization.simplex_nd","math.optimization.unconstrained.conjugate_gradient.formula","math.optimization.unconstrained.conjugate_gradient.reference","math.optimization.unconstrained.quasi_newton.formula","math.optimization.unconstrained.quasi_newton.reference","math.optimization.unconstrained.simplex.formula","math.optimization.unconstrained.simplex.reference"}){
                if(const auto *base=optimizationDefinition(id)){
                    auto &d=result.emplace(id,*base).first->second;
                    if(id=="math.optimization.constrained")
                        std::erase_if(d.ports,[](const auto &p){return p.portId=="constraint_bounds";});
                    for(auto &p:d.ports){
                        auto type=labViewOptimizationType(id,p.portId, p.defaultValueType);
                        if(type!=p.defaultValueType){
                            p.typeExpression=type;
                            p.defaultValueType=type;
                        }
                    }
                }
            }
            return result;
        }();
        const auto *base=optimizationDefinition(node.type);
        if(!base)return nullptr;
        auto found=definitions.find(base->catalogId);
        return found==definitions.end()?nullptr:&found->second;
    }
    const auto *entry=findFunctionCatalogEntryByDiagramNodeType(node.type);
    if (entry && entry->catalogId=="numeric.fixed_point.from_number" && node.valueType=="fxp") {
        static const auto exact=[]() -> std::optional<FunctionBindingDefinition> {
            const auto *base=findFunctionBindingDefinition("numeric.fixed_point.from_number");
            if (!base) return {};
            auto result=*base;
            for (auto &port:result.ports)
                if (port.portId=="value" && port.direction==FunctionPortDirection::Input &&
                    port.typeExpression=="f64" && port.connectionPolicy==FunctionPortConnectionPolicy::Exact) {
                    port.typeExpression=port.defaultValueType="fxp";
                    return result;
                }
            return {};
        }();
        return exact ? &*exact : nullptr;
    }
    return entry?findFunctionBindingDefinition(entry->catalogId):nullptr;
}
}
