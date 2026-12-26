#include "frog_native_engine/CanonicalComposedMathNative.hpp"
#include "frog_native_engine/FunctionBindingCatalog.hpp"
#include "frog_native_engine/GatingFunctionIdentity.hpp"
#include "frog_native_engine/HyperbolicFunctionIdentity.hpp"
#include "frog_native_engine/TrigonometricReal64.hpp"
#include "frog_native_engine/TrigonometricBinding.hpp"
#include "frog_native_engine/GatingBinding.hpp"
#include "frog_native_engine/HyperbolicBinding.hpp"
#include "frog_native_engine/ErrorFunctionsBinding.hpp"
#include "frog_native_engine/ExponentialIntegralsBinding.hpp"
#include "frog_native_engine/EllipticBinding.hpp"
#include "frog_native_engine/EllipticParabolicBinding.hpp"
#include "frog_native_engine/HypergeometricBinding.hpp"
#include "frog_native_engine/ErrorFunctionsFunctionIdentity.hpp"
#include "frog_native_engine/ExponentialIntegralsFunctionIdentity.hpp"
#include "frog_native_engine/EllipticFunctionIdentity.hpp"
#include "frog_native_engine/EllipticParabolicFunctionIdentity.hpp"
#include "frog_native_engine/HypergeometricFunctionIdentity.hpp"
#include <algorithm>
#include <set>
#include "frog_native_engine/GammaBinding.hpp"
#include "frog_native_engine/GammaFunctionIdentity.hpp"

namespace frog::native_engine {
namespace {
bool isImportedComplex(std::string_view id) noexcept {
    return id=="math.special.riemann_zeta"||
        id=="math.labview.hankel_cyl"||id=="math.labview.hankel_sph"||
        id=="math.labview.kelvin_be"||id=="math.labview.kelvin_ke";
}
const FunctionBindingDefinition *fixedMathDefinition(std::string_view id) noexcept {
    constexpr std::string_view prefix="frog.studio.";
    if(id.starts_with(prefix))id.remove_prefix(prefix.size());
    if(id=="math.labview.airy_ai_bi"||id=="math.labview.fresnel"||
       id=="math.labview.jacobi_elliptic"||id=="math.labview.binomial"||
       id=="math.labview.gamma_p"||id=="math.labview.gamma_q"||id=="math.labview.parabolic_cylinder")
        return findFunctionBindingDefinition(id);
    if(isImportedComplex(id))return findFunctionBindingDefinition(id);
    if(!id.starts_with("math.gating.") && id!="math.discrete.gcd" &&
       id!="math.discrete.lcm" && id!="math.discrete.check_prime" &&
       id!="math.discrete.factorial" && id!="math.discrete.permute" &&
       id!="math.discrete.binomial")return nullptr;
    const auto *binding=findFunctionBindingDefinition(id);
    if(!binding || (id.starts_with("math.gating.") && !canonicalGatingIdentity(binding->definitionId)))return nullptr;
    return binding;
}
std::string_view catalog(std::string_view id) noexcept {
    if(const auto *binding=fixedMathDefinition(id))return binding->catalogId;
    for(const auto &entry:trigonometricReal64Contracts)
        if(id==entry.catalogId||id==entry.operationId)return entry.catalogId;
    for(const auto &entry:hyperbolicReal64Contracts)
        if(id==entry.catalogId||id==entry.operationId)return entry.catalogId;
    constexpr std::string_view prefix="frog.studio.";
    for(const auto operation:gammaOperationIds)
        if(id==operation||id==operation.substr(prefix.size()))return operation.substr(prefix.size());
    for(const auto operation:errorFunctionsOperationIds)
        if(id==operation||id==operation.substr(prefix.size()))return operation.substr(prefix.size());
    for(const auto operation:exponentialIntegralsOperationIds)
        if(id==operation||id==operation.substr(prefix.size()))return operation.substr(prefix.size());
    for(const auto operation:ellipticOperationIds)
        if(id==operation||id==operation.substr(prefix.size()))return operation.substr(prefix.size());
    for(const auto operation:ellipticParabolicOperationIds)
        if(id==operation||id==operation.substr(prefix.size()))return operation.substr(prefix.size());
    for(const auto operation:hypergeometricOperationIds)
        if(id==operation||id==operation.substr(prefix.size()))return operation.substr(prefix.size());
    return {};
}
}
std::string_view canonicalComposedMathMigrationIdentity(std::string_view id) noexcept {
    if(const auto *binding=fixedMathDefinition(id))return binding->definitionId;
    for(const auto &entry:trigonometricReal64Contracts)
        if(id==entry.catalogId||id==entry.operationId)return entry.operationId;
    for(const auto &entry:hyperbolicReal64Contracts)
        if(id==entry.catalogId||id==entry.operationId)return entry.operationId;
    constexpr std::string_view prefix="frog.studio.";
    for(const auto operation:gammaOperationIds)
        if(id==operation||id==operation.substr(prefix.size()))return operation;
    for(const auto operation:errorFunctionsOperationIds)
        if(id==operation||id==operation.substr(prefix.size()))return operation;
    for(const auto operation:exponentialIntegralsOperationIds)
        if(id==operation||id==operation.substr(prefix.size()))return operation;
    for(const auto operation:ellipticOperationIds)
        if(id==operation||id==operation.substr(prefix.size()))return operation;
    for(const auto operation:ellipticParabolicOperationIds)
        if(id==operation||id==operation.substr(prefix.size()))return operation;
    for(const auto operation:hypergeometricOperationIds)
        if(id==operation||id==operation.substr(prefix.size()))return operation;
    return {};
}
bool canonicalComposedMathSignatureValid(std::string_view id,
    std::span<const CanonicalComposedMathPort> actual,std::string *message,std::string *port) {
    if(message)message->clear();if(port)port->clear();
    const auto reject=[&](std::string reason,std::string_view connector={}) {
        if(message)*message=std::move(reason);if(port)*port=connector;return false;
    };
    const auto identity=catalog(id);
    const auto *definition=identity.empty()?nullptr:findFunctionBindingDefinition(identity);
    if(!definition)return reject("No fixed scalar math contract identifies this operation.");
    if(actual.size()!=definition->ports.size())return reject("Composed math requires all declared fixed connectors.");
    std::set<std::pair<bool,std::string>> seen;
    const bool complexScalar=isImportedComplex(identity);
    const bool discrete=identity.starts_with("math.discrete.")||identity=="math.labview.binomial";
    const bool gating=identity.starts_with("math.gating.");
    const bool trig=isTrigonometricFunction(identity);
    const bool hyperbolic=isHyperbolicFunction(identity);
    const bool elliptic = isEllipticFunction(identity);
    const bool parabolic = isEllipticParabolicFunction(identity);
    const bool hypergeometric = isHypergeometricFunction(identity);
    const auto connectedInputs = [&]<class Evidence>(bool needed) {
        std::vector<Evidence> inputs;
        if (needed) for (const auto &p : actual)
            if (p.input && p.connected) inputs.push_back({p.id, p.type});
        return inputs;
    };
    const auto gatingOperands = connectedInputs.template operator()<GatingTypeEvidence>(gating);
    const auto parabolicOperands = connectedInputs.template operator()<EllipticParabolicTypeEvidence>(parabolic);
    const auto ellipticOperands = connectedInputs.template operator()<EllipticTypeEvidence>(elliptic);
    const auto hypergeometricOperands = connectedInputs.template operator()<HypergeometricTypeEvidence>(hypergeometric);
    const bool integrals=isExponentialIntegralsFunction(identity);
    std::vector<ExponentialIntegralsTypeEvidence> integralOperands;
    if(integrals)for(const auto &value:actual)if(value.input&&value.connected)integralOperands.push_back({value.id,value.type});
    const bool errorFunctions=isErrorFunctionsFunction(identity);
    std::vector<ErrorFunctionsTypeEvidence> errorOperands;
    if(errorFunctions)for(const auto &value:actual)if(value.input&&value.connected)errorOperands.push_back({value.id,value.type});
    const bool gamma=isGammaFunction(identity);
    std::vector<GammaTypeEvidence> gammaOperands;
    if(gamma)for(const auto &value:actual)if(value.input&&value.connected)gammaOperands.push_back({value.id,value.type});
    std::vector<HyperbolicTypeEvidence> hyperbolicOperands;
    if(hyperbolic)for(const auto &value:actual)if(value.input)hyperbolicOperands.push_back({value.id,value.type});
    std::vector<TrigonometricTypeEvidence> operands;
    if(trig)for(const auto &value:actual)if(value.input)operands.push_back({value.id,value.type});
    for(const auto &value:actual) {
        if(!seen.emplace(value.input,value.id).second)return reject("Duplicate composed math connector.",value.id);
        const auto expected=std::find_if(definition->ports.begin(),definition->ports.end(),[&](const auto &candidate) {
            return candidate.portId==value.id&&(candidate.direction==FunctionPortDirection::Input)==value.input;
        });
        if(expected==definition->ports.end())return reject("A connector is absent from the existing math contract.",value.id);
        if(expected->cardinality!=FunctionPortCardinality::Single || (!complexScalar && !discrete && !gamma && !integrals && expected->defaultValueType!="f64"))
            return reject("The math connector no longer describes the expected scalar profile.",value.id);
        const auto declared=binding::TypeRef::primitive(expected->defaultValueType);
        if (gating) {
            const auto signature=resolveGatingPort(identity,value.id,gatingOperands);
            const auto &name=value.type.name;
            const bool scalar=name=="f32"||name=="f64"||name=="i8"||name=="u8"||name=="i16"||
                name=="u16"||name=="i32"||name=="u32"||name=="i64"||name=="u64";
            if(!scalar || !binding::fullTypeEqual(value.type,binding::TypeRef::primitive(name)) ||
               !signature.complete || !signature.resolution.accepted() ||
               !binding::fullTypeEqual(value.type,signature.resolution.type))
                return reject("Expected a complete real scalar Gating signature.",value.id);
        } else if (parabolic) {
            // The composed provider exposes only real scalars. A promotion on
            // an incoming wire has its own conversion before this operation.
            const auto signature = resolveEllipticParabolicPort(identity, value.id, parabolicOperands);
            if (!signature.complete || !signature.resolution.accepted() ||
                !binding::fullTypeEqual(value.type, declared) ||
                !binding::fullTypeEqual(value.type, signature.resolution.type))
                return reject("Expected a complete real scalar Elliptic & Parabolic signature.", value.id);
        } else if (elliptic || hypergeometric) {
            const auto matches = [&](const auto &signature) {
                return signature.complete && signature.resolution.accepted() &&
                       binding::fullTypeEqual(value.type, signature.resolution.type);
            };
            const bool accepted = elliptic ? matches(resolveEllipticPort(identity, value.id, ellipticOperands))
                                           : matches(resolveHypergeometricPort(identity, value.id, hypergeometricOperands));
            if (!accepted) return reject("The connector disagrees with its resolved numeric signature.", value.id);
        } else if(integrals) {
            const auto signature=resolveExponentialIntegralsPort(identity,value.id,integralOperands);
            if(!signature.complete || !signature.resolution.accepted() ||
               !binding::fullTypeEqual(value.type,signature.resolution.type))
                return reject("The connector disagrees with the resolved Exponential Integrals signature.",value.id);
        } else if(errorFunctions) {
            const auto signature=resolveErrorFunctionsPort(identity,value.id,errorOperands);
            if(!signature.complete || !signature.resolution.accepted() ||
               (!value.input&&!binding::fullTypeEqual(value.type,signature.resolution.type)))
                return reject("The connector disagrees with the resolved Error Functions signature.",value.id);
        } else if(gamma) {
            const auto signature=resolveGammaPort(identity,value.id,gammaOperands);
            if(!signature.complete || !signature.resolution.accepted() ||
               (!value.input&&!binding::fullTypeEqual(value.type,signature.resolution.type)))
                return reject("The connector disagrees with the resolved Gamma/Beta signature.",value.id);
        } else if(trig) {
            const auto signature=resolveTrigonometricPort(identity,value.id,operands);
            if(!signature.complete || !signature.resolution.accepted() ||
               !binding::fullTypeEqual(value.type,signature.resolution.type))
                return reject("The connector disagrees with the resolved trigonometric signature.",value.id);
        } else if(hyperbolic) {
            const auto signature=resolveHyperbolicPort(identity,value.id,hyperbolicOperands);
            if(!signature.complete || !signature.resolution.accepted() ||
               !binding::fullTypeEqual(value.type,signature.resolution.type))
                return reject("The connector disagrees with the resolved hyperbolic signature.",value.id);
        } else if(!binding::fullTypeEqual(value.type,declared))
            return reject("The connector requires its declared primitive math type.",value.id);
        if(value.input&&!value.connected&&!(gamma&&gammaOptionalInputDefault(identity,value.id))&&
           !(elliptic&&ellipticOptionalInputDefault(identity,value.id)))return reject("Each math input requires its actual source; no unwired default is synthesized.",value.id);
    }
    return true;
}
}
