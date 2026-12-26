#include "frog_native_engine/StructureBindingDefinition.hpp"
#include "frog_native_engine/CanonicalNumericAggregate.hpp"
#include "CaseBindingDefinition.generated.hpp"
namespace frog::native_engine::binding {
const StructureBindingDefinition &caseBindingDefinition() {
    static const StructureBindingDefinition definition{
        generated::caseId, generated::caseVersion, generated::outerPort,
        generated::innerPort, parseTypeExpr(generated::selectorExpression).expression,
        generated::everyRegion, generated::allowDefault, generated::resolverId, generated::loweringId};
    return definition;
}
std::optional<TypeRef> caseFloatReceiver(const TypeRef &source, std::string_view selectorType) {
    if(source.kind!=TypeKind::Primitive || (source.name!="f32" && source.name!="f64")) return std::nullopt;
    // The Boolean template specializes exactly as it does for a new I32 wire.
    // Never reinterpret a String, Enum or Error domain as its representation.
    const auto target=selectorType.empty() || selectorType=="bool"
        ? TypeRef::primitive("i32") : parseType(selectorType).type;
    if(!target.integer() || !canonicalNumericScalarCoercionSupported(source,target)) return std::nullopt;
    return target;
}
TypeResolution resolveCaseInput(const TypeRef &source, std::string_view selectorType) {
    if(const auto receiver=caseFloatReceiver(source,selectorType))
        return connect(source,*receiver,ConnectionPolicy::NumericImplicit);
    return constrain(source,caseBindingDefinition().selectorConstraint);
}
const StructureBindingDefinition *findStructureBindingDefinition(std::string_view id) {
    const auto &definition = caseBindingDefinition();
    return id == definition.id ? &definition : nullptr;
}
}
