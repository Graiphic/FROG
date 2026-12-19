#include <map>
#include <set>
#include "frog_native_engine/CanonicalNumericAggregate.hpp"
#include "frog_native_engine/CanonicalScalarNative.hpp"
#include "frog_native_engine/CanonicalNumericConversionTree.hpp"
#include "frog_native_engine/CanonicalNumericScalarPalette.hpp"
#include "frog_native_engine/CanonicalNumericComplex.hpp"
#include "frog/semantics/studio_numeric_promotion.hpp"
#include "frog/semantics/numeric_aggregate_contracts.hpp"
#include <array>

namespace frog::native_engine {
namespace {
namespace numeric=frog::runtime::studio_numeric;
bool plainScalar(const binding::TypeRef &type) {
    return type.kind==binding::TypeKind::Primitive&&numeric::supportedPhysicalType(type.name)&&
        binding::fullTypeEqual(type,binding::TypeRef::primitive(type.name));
}
const binding::TypeRef *leaf(const binding::TypeRef &type) {
    if(type.choiceKind!=binding::ChoiceKind::None || !type.choices.empty() || !type.fieldNames.empty())return nullptr;
    if(type.kind==binding::TypeKind::Primitive && type.children.empty() && numeric::supportedPhysicalType(type.name))return &type;
    if(type.kind==binding::TypeKind::Array && type.rank>=1 && type.rank<=16 && type.children.size()==1 &&
        type.children[0].kind==binding::TypeKind::Primitive && leaf(type.children[0]))return &type.children[0];
    return nullptr;
}
}
bool elementwiseType(const binding::TypeRef &type) {
    const auto *item=leaf(type);
    if (!item || (item->name!="f32" && item->name!="f64")) return false;
    const auto plain=binding::TypeRef::primitive(item->name);
    return binding::fullTypeEqual(type,type.kind==binding::TypeKind::Array?binding::TypeRef::array(plain,type.rank):plain);
}
bool elementwiseType(const ElementwiseDefinition &operation, const binding::TypeRef &type) {
    if (elementwiseType(type)) return true;
    const auto scalar = tensorShapeResultType(type, 0);
    if (!scalar) return false;
    if (operation.catalog == "array.tensor.abs" || operation.catalog == "array.tensor.sign")
        return scalar->name != "bool";
    if (operation.catalog == "array.tensor.neg")
        return scalar->name == "i8" || scalar->name == "i16" || scalar->name == "i32" || scalar->name == "i64" ||
               scalar->name == "f16" || scalar->name == "bf16";
    if (operation.catalog == "array.tensor.relu")
        return scalar->name == "i8" || scalar->name == "i16" || scalar->name == "i32" || scalar->name == "i64" ||
               compactTensorFloat(scalar->name);
    if (operation.catalog == "array.tensor.prelu")
        return scalar->name == "f16" || scalar->name == "bf16" || scalar->name == "i32" ||
               scalar->name == "i64" || scalar->name == "u32" || scalar->name == "u64";
    return (!operation.parameter || operation.catalog == "array.tensor.elu" ||
            operation.catalog == "array.tensor.thresholdedrelu") && compactTensorFloat(scalar->name);
}
bool elementwiseParameter(const ElementwiseDefinition &operation, const binding::TypeRef &data,
                          const binding::TypeRef &parameter) {
    using binding::TypeRef;
    const auto scalar = tensorShapeResultType(data, 0);
    if (operation.catalog == "array.tensor.elu" && scalar && compactTensorFloat(scalar->name))
        return binding::fullTypeEqual(parameter, TypeRef::primitive("f32"));
    const auto joined = tensorBinaryResultType(data, parameter);
    return joined && binding::fullTypeEqual(*joined, data);
}
std::optional<binding::TypeRef> tensorPoolPort(const TensorPoolDefinition &def,std::string_view port,
                                             const binding::TypeRef &data,const binding::TypeRef &connectedType) {
    using binding::TypeRef;
    const auto integer=TypeRef::primitive("i64");
    if (def.lp && port=="p") {
        const auto real=binding::TypeRef::primitive("f64");
        return binding::fullTypeEqual(connectedType,real) ? real : integer;
    }
    if (!def.global) {
        if (port=="kernel_shape" || port=="strides" || port=="dilations" || port=="pads") return TypeRef::array(integer,1);
        if (port=="padding_mode" || port=="ceil_mode" || (def.indices && port=="storage_order") ||
            (!def.indices && !def.lp && port=="count_include_pad")) return integer;
    }
    if (data.kind!=binding::TypeKind::Array || data.children.size()!=1 || data.rank<3 || data.rank>16) return {};
    const auto &leaf=data.children.front().name;
    if (leaf!="f32" && leaf!="f64" && !(def.indices && (leaf=="i8" || leaf=="u8")) &&
        !compactTensorFloat(leaf)) return {};
    if (!binding::fullTypeEqual(data,TypeRef::array(TypeRef::primitive(leaf),data.rank))) return {};
    if (port=="data" || port=="result") return data;
    if (port=="indices" && def.indices) return TypeRef::array(integer,data.rank);
    return {};
}
std::optional<binding::TypeRef> tensorConvPortType(std::string_view port,const binding::TypeRef &data,bool transpose) {
    using binding::TypeRef;
    const auto i64=TypeRef::primitive("i64");
    if (port=="group" || port=="padding_mode") return i64;
    if (port=="strides" || port=="dilations" || port=="pads" || port=="kernel_shape" ||
        (transpose && (port=="output_padding" || port=="output_shape"))) return TypeRef::array(i64,1);
    if (data.kind!=binding::TypeKind::Array || data.children.size()!=1 || data.rank<3 || data.rank>16) return {};
    const auto &element=data.children.front();
    if (element.name!="f32" && element.name!="f64" && !compactTensorFloat(element.name)) return {};
    const auto leaf=TypeRef::primitive(element.name);
    const auto type=TypeRef::array(leaf,data.rank);
    if (!binding::fullTypeEqual(type,data)) return {};
    if (port=="data" || port=="weights" || port=="result") return type;
    if (port=="bias") return TypeRef::array(leaf,1);
    return {};
}
static std::optional<binding::TypeRef> tensorRankResultType(
    const binding::TypeRef &data, unsigned rank, bool allowViewLeaf) {
    if (rank > 16) return {};
    const auto &element = data.kind == binding::TypeKind::Array && data.children.size() == 1
        ? data.children.front() : data;
    if (element.kind != binding::TypeKind::Primitive) return {};
    const bool transportedLeaf = allowViewLeaf && !tensorTransportLeaf(data).empty();
    if (element.name != "bool" && !transportedLeaf &&
        !compactTensorFloat(element.name) &&
        (!leaf(data) || numeric::physicalType(element.name).bits < 8)) return {};
    const auto scalar = binding::TypeRef::primitive(element.name);
    if (data.kind == binding::TypeKind::Array && (data.rank == 0 || data.rank > 16)) return {};
    const auto expected = data.kind == binding::TypeKind::Array ? binding::TypeRef::array(scalar,data.rank) : scalar;
    if (!binding::fullTypeEqual(expected,data)) return {};
    return rank ? binding::TypeRef::array(scalar,rank) : scalar;
}
std::optional<binding::TypeRef> tensorShapeResultType(const binding::TypeRef &data, unsigned rank) {
    return tensorRankResultType(data,rank,false);
}
std::optional<binding::TypeRef> tensorViewResultType(const binding::TypeRef &data, unsigned rank) {
    return tensorRankResultType(data,rank,true);
}
std::optional<binding::TypeRef> tensorBinaryResultType(const binding::TypeRef &left, const binding::TypeRef &right) {
    const auto a = tensorShapeResultType(left,0);
    const auto b = tensorShapeResultType(right,0);
    if (!a || !b || a->name == "bool" || !binding::fullTypeEqual(*a,*b)) return {};
    return tensorShapeResultType(left,std::max(left.rank,right.rank));
}
std::string_view canonicalNumericConversionTarget(std::string_view id) noexcept {
    // Source/type validation also links without the execution service. Share
    // its immutable contract table, without introducing a Runtime link edge.
    for(const auto &conversion:frog::runtime::numeric_aggregate::conversionContracts)
        if(conversion.operationId==id)return conversion.destination;
    return {};
}
std::string_view canonicalNumericAggregateMigrationIdentity(std::string_view id) noexcept {
    if (const auto *op=tensorMath(id)) return op->operation;
    if (const auto *op=tensorView(id)) return op->operation;
    if (const auto *op=axisNormalization(id)) return op->operation;
    if (const auto *op=tensorPadBatch(id)) return op->operation;
    if (const auto *op=elementwiseDefinition(id)) return op->operation;
    if (const auto *pool=tensorPool(id)) return pool->operation;
    if (isTensorConv(id)) return tensorConvId;
    if (const auto *shape = tensorShapeIdentity(id)) return shape->operation;
    if (const auto tensor = tensorBinaryIdentity(id); !tensor.empty()) return tensor;
    auto catalog=id;if(catalog.starts_with("frog.studio."))catalog.remove_prefix(12);
    for(const auto &conversion:frog::runtime::numeric_aggregate::conversionContracts)
        if(catalog==conversion.catalogId)return conversion.operationId;
    // The actual palette Add persists its published primitive name even in a
    // Studio draft. This mapper is used only by draft adaptation; explicit
    // public Source keeps its own frog.core.add contract and never comes here.
    if(id=="numeric.add" || id=="frog.studio.numeric.add" || id=="frog.core.add")return canonicalNumericAggregateAddId;
    if(id=="numeric.absolute_value" || id=="frog.studio.numeric.absolute_value" || id=="frog.core.abs")return canonicalNumericExactAbsId;
    return {};
}
bool canonicalNumericScalarCoercionSupported(const binding::TypeRef &source,const binding::TypeRef &target) noexcept {
    try {return plainScalar(source)&&plainScalar(target)&&source!=target;}catch(...){return false;}
}
bool numericTunnelWidening(const binding::TypeRef &source,const binding::TypeRef &target) noexcept {
    if(!canonicalNumericScalarCoercionSupported(source,target))return false;
    const auto a=numeric::physicalType(source.name),b=numeric::physicalType(target.name);
    return a.kind==b.kind && a.bits<b.bits && numeric::binaryPromotionType(source.name,target.name)==target.name;
}
std::optional<CanonicalNumericCoercionRecipe> canonicalNumericTreeCoercionRecipe(
    const binding::TypeRef &source,const binding::TypeRef &target) noexcept {
    try {
        std::size_t count=0;
        const auto plain=[&](const auto &self,const binding::TypeRef &t,unsigned depth)->bool {
            if(depth>32||++count>4096||t.choiceKind!=binding::ChoiceKind::None||!t.choices.empty())return false;
            if(t.kind==binding::TypeKind::Primitive)return binding::fullTypeEqual(t,binding::TypeRef::primitive(t.name))&&
                (numeric::supportedPhysicalType(t.name)||t.name=="c32"||t.name=="c64");
            if(t.kind==binding::TypeKind::Array)return t.rank>=1&&t.rank<=16&&t.children.size()==1&&self(self,t.children.front(),depth+1);
            if(t.kind!=binding::TypeKind::Cluster||t.children.empty()||t.children.size()>64||t.fieldIds.size()!=t.children.size())return false;
            for(const auto &child:t.children)if(!self(self,child,depth+1))return false;
            return true;
        };
        if(source==target||!plain(plain,source,0))return {};
        count=0;if(!plain(plain,target,0))return {};
        const binding::TypeRef *leaf=&target;
        while(leaf->kind==binding::TypeKind::Array||leaf->kind==binding::TypeKind::Cluster)leaf=&leaf->children.front();
        std::vector<CanonicalNumericAggregatePort> ports{{"value",source,true,true},{"result",target,false,true}};
        for(const auto &conversion:runtime::numeric_aggregate::conversionContracts)
            if(conversion.destination==leaf->name&&canonicalNumericConversionTreeSignatureValid(conversion.operationId,ports))
                return CanonicalNumericCoercionRecipe{conversion.operationId,"value"};
        if(leaf->name=="c32"||leaf->name=="c64") {
            const auto *conversion=canonicalNumericComplexContract(leaf->name=="c32"?"numeric.conversion.to_csg":"numeric.conversion.to_cdb");
            if(conversion&&canonicalNumericComplexSignatureValid(conversion->operationId,ports))
                return CanonicalNumericCoercionRecipe{conversion->operationId,"value"};
        }
    }catch(...){}return {};
}
bool canonicalNumericAggregateOperationSupported(std::string_view id) noexcept {
    return tensorMath(id)||tensorView(id)||axisNormalization(id)||tensorPadBatch(id)||elementwiseDefinition(id)||tensorPool(id)||isTensorConv(id)||tensorShapeIdentity(id)||!tensorBinaryIdentity(id).empty()||id==canonicalNumericAggregateAddId||id==canonicalNumericCoercionId||
        id==canonicalNumericExactAbsId||!canonicalNumericConversionTarget(id).empty();
}
bool canonicalNumericAggregateSignatureValid(std::string_view id,std::span<const CanonicalNumericAggregatePort> ports,
    std::string *message,std::string *at) noexcept {
    const auto refuse=[&](std::string_view why,std::string_view port={}) {if(message)*message=why;if(at)*at=port;return false;};
    try {
        if (const auto *op=tensorMath(id)) {
            if (op->catalog == "array.tensor.optional-get") {
                const CanonicalNumericAggregatePort *data{}, *result{};
                for (const auto &port : ports) {
                    if (port.input && port.connected && port.id == "data" && !data) data = &port;
                    else if (!port.input && port.id == "result" && !result) result = &port;
                    else return refuse("Unexpected Optional Get Element port.", port.id);
                }
                if (!data || !result) return refuse("Optional Get Element needs a connected input and a typed result.");
                const auto *payload = optionalPayloadType(data->type);
                return (payload && binding::fullTypeEqual(*payload, result->type)) ||
                    refuse("Optional Get Element must preserve the exact payload type.", "result");
            }
            if (op->catalog == "array.tensor.optional-has") {
                const CanonicalNumericAggregatePort *data{}, *result{};
                for (const auto &port : ports) {
                    if (port.input && port.id == "data" && !data) data = &port;
                    else if (!port.input && port.id == "result" && !result) result = &port;
                    else return refuse("Unexpected Optional Has Element port.", port.id);
                }
                if (!result || !binding::fullTypeEqual(result->type, binding::TypeRef::primitive("bool")))
                    return refuse("Optional Has Element needs a scalar Boolean result.", "result");
                return !data || !data->connected || optionalPayloadType(data->type) ||
                    refuse("Optional Has Element needs a native tensor, sequence, or Optional of either.", "data");
            }
            if (const auto *spec = selectionRule::find(op->catalog)) {
                selectionRule::Types inputs;
                selectionRule::Types outputs;
                std::set<std::string> seen;
                for (const auto &p : ports) {
                    if (p.input && !p.connected) continue;
                    const auto *descriptor = spec->find(p.id);
                    if (!descriptor || descriptor->output == p.input || !seen.emplace(p.id).second)
                        return refuse("Unknown or duplicate selection terminal.", p.id);
                    if (descriptor->type != "T:any" && p.type.canonical() != descriptor->type)
                        return refuse("Invalid selection terminal type.", p.id);
                    selectionRule::Operand type{tensorTransportLeaf(p.type), static_cast<unsigned>(p.type.rank)};
                    if (p.input) inputs.emplace(p.id, std::move(type));
                    else if (p.id == "result" || descriptor->type == "T:any")
                        outputs.emplace(p.id, std::move(type));
                }
                if (selectionRule::hasIndependentResults(spec->kind) ? outputs.empty() : !outputs.contains("result"))
                    return refuse("Missing selection result.", "result");
                for (const auto &[id, output] : outputs) {
                    if (output != selectionRule::infer(*spec, inputs, id, output.rank))
                        return refuse("Incompatible selection operands or result.", id);
                }
                return true;
            }
            if (const auto *spec = geometryRule::find(op->catalog)) {
                geometryRule::Types inputs;
                std::optional<geometryRule::Operand> output;
                std::set<std::string> seen;
                for (const auto &p : ports) {
                    if (p.input && !p.connected) continue;
                    const auto *descriptor = spec->find(p.id);
                    if (!descriptor || descriptor->output == p.input || !seen.emplace(p.id).second)
                        return refuse("Unknown or duplicate geometry terminal.", p.id);
                    if (descriptor->type != "T:any" && p.type.canonical() != descriptor->type)
                        return refuse("Invalid geometry terminal type.", p.id);
                    geometryRule::Operand type{tensorTransportLeaf(p.type), static_cast<unsigned>(p.type.rank)};
                    if (p.input) inputs.emplace(p.id, std::move(type));
                    else if (p.id == "result") output = std::move(type);
                }
                if (!output || !geometryRule::validResult(*spec, inputs, *output))
                    return refuse("Incompatible geometry operands or result.", "result");
                return true;
            }
            if (const auto *spec = spectralRule::find(op->catalog)) {
                spectralRule::Types inputs;
                std::optional<spectralRule::Operand> output;
                std::set<std::string> seen;
                for (const auto &p : ports) {
                    if (p.input && !p.connected) continue;
                    const auto *descriptor = spec->find(p.id);
                    if (!descriptor || descriptor->output == p.input || !seen.emplace(p.id).second)
                        return refuse("Unknown or duplicate spectral terminal.", p.id);
                    if (descriptor->type != "T:any") {
                        if (p.type.canonical() != descriptor->type)
                            return refuse("Invalid spectral setting type.", p.id);
                    } else {
                        spectralRule::Operand type{castLeaf(p.type), static_cast<unsigned>(p.type.rank)};
                        if (p.input) inputs.emplace(p.id, std::move(type));
                        else output = std::move(type);
                    }
                }
                if (!output || output != spectralRule::infer(*spec, inputs))
                    return refuse("Incompatible spectral operands or result.", "result");
                return true;
            }
            if (const auto *spec = resamplingRule::find(op->catalog)) {
                resamplingRule::Types inputs;
                std::optional<resamplingRule::Operand> output;
                std::set<std::string> seen;
                for (const auto &p : ports) {
                    if (p.input && !p.connected) continue;
                    const auto *descriptor = spec->find(p.id);
                    if (!descriptor || descriptor->output == p.input || !seen.emplace(p.id).second)
                        return refuse("Unknown or duplicate resampling terminal.", p.id);
                    if (descriptor->type != "T:any") {
                        if (p.type.canonical() != descriptor->type)
                            return refuse("Invalid resampling setting type.", p.id);
                    } else {
                        resamplingRule::Operand type{tensorTransportLeaf(p.type), static_cast<unsigned>(p.type.rank)};
                        if (p.input) inputs.emplace(p.id, std::move(type));
                        else output = std::move(type);
                    }
                }
                if (!output || output != resamplingRule::infer(*spec, inputs))
                    return refuse("Incompatible resampling operands or result.", "result");
                return true;
            }
            if (op->catalog == attentionRule::catalog) {
                attentionRule::Types inputs, outputs;
                std::set<std::string> seen;
                for (const auto &p : ports) {
                    if (p.input && !p.connected) continue;
                    const auto *d = attentionRule::find(p.id);
                    if (!d || d->output == p.input || !seen.emplace(p.id).second)
                        return refuse("Unknown or duplicate Attention terminal.", p.id);
                    if (d->type == "T:any") {
                        (p.input ? inputs : outputs).emplace(p.id,
                            attentionRule::Operand{castLeaf(p.type), static_cast<unsigned>(p.type.rank)});
                    } else if (p.type.canonical() != d->type) return refuse("Invalid Attention setting type.", p.id);
                }
                if (!outputs.contains("result")) return refuse("Missing Attention result.", "result");
                for (const auto &[id, type] : outputs) {
                    if (attentionRule::infer(id, inputs) != type)
                        return refuse("Incompatible Attention operands or output.", id);
                }
                return true;
            }
            if (const auto* spec=quantRule::find(op->catalog)) {
                quantRule::Types inputs,outputs;
                std::set<std::string> seen;
                for(const auto &p:ports) {
                    if(p.input && !p.connected) continue;
                    const auto* d=spec->find(p.id);
                    if(!d || d->output==p.input || !seen.emplace(p.id).second) return refuse("Unknown or duplicate quantization terminal.",p.id);
                    if(d->type=="T:any") (p.input?inputs:outputs).emplace(p.id,quantRule::Operand{castLeaf(p.type),static_cast<unsigned>(p.type.rank)});
                    else if(p.type.canonical()!=d->type) return refuse("Invalid quantization setting type.",p.id);
                }
                if(!outputs.contains("result")) return refuse("Missing quantized result.","result");
                for(const auto &[id,v]:outputs) if(spec->infer(id,inputs)!=v)
                    return refuse("Incompatible quantization operands or output.",id);
                return true;
            }
            if (const auto* spec=indexedRule::find(op->catalog)) {
                std::map<std::string,const binding::TypeRef*> types;
                for (const auto& p:ports) {
                    if (p.input && !p.connected) continue;
                    if (spec->result(p.id)==p.input || !types.emplace(p.id,&p.type).second)
                        return refuse("Unexpected or duplicate tensor terminal.",p.id);
                    if (spec->operand(p.id) || spec->result(p.id)) continue;
                    const auto setting=spec->setting(p.id);
                    if (setting.empty() || p.type.canonical()!=setting) return refuse("Invalid operator parameter.",p.id);
                }
                if (!types.contains("data") || !types.contains("indices") || !types.contains("result") ||
                    (spec->scatter() && !types.contains("updates"))) return refuse("Missing indexed tensor operand.","data");
                const auto& d=*types.at("data");const auto& ix=*types.at("indices");
                for (const auto& [id,t]:types)
                    if ((spec->operand(id) || spec->result(id)) && !spec->valid(id,tensorTransportLeaf(d),d.rank,ix.rank,tensorTransportLeaf(*t),t->rank))
                        return refuse("Incompatible tensor element type or index rank.",id);
                return true;
            }
            if (const auto* spec=lossRule::find(op->catalog)) {
                std::map<std::string,const binding::TypeRef*> types;
                for (const auto& p:ports) {
                    if (p.input && !p.connected) continue;
                    if (spec->result(p.id)==p.input || !types.emplace(p.id,&p.type).second)
                        return refuse("Unexpected or duplicate tensor terminal.",p.id);
                    if (spec->operand(p.id) || spec->result(p.id)) continue;
                    const auto setting=spec->setting(p.id);
                    if (setting.empty() || p.type.canonical()!=setting) return refuse("Invalid operator parameter.",p.id);
                }
                for (const auto k:{"data","targets"})
                    if (spec->required(k) && !types.contains(k)) return refuse("Missing required input.",k);
                if (!types.contains("result")) return refuse("Missing result terminal.","result");
                const auto& data=*types.at("data");
                const auto leaf=castLeaf(data);
                for (const auto& [id,t]:types) {
                    if (!spec->operand(id) && !spec->result(id)) continue;
                    if (!spec->valid(id,leaf,data.rank,castLeaf(*t),t->rank))
                        return refuse("Incompatible loss tensor type or rank.",id);
                }
                return true;
            }
            if (const auto* spec=normalizeActivation::find(op->catalog)) {
                std::map<std::string,const binding::TypeRef*> types;
                for (const auto& p:ports) {
                    if (p.input && !p.connected) continue;
                    if (spec->result(p.id)==p.input || !types.emplace(p.id,&p.type).second)
                        return refuse("Unexpected or duplicate tensor terminal.",p.id);
                    if (spec->operand(p.id) || spec->result(p.id)) continue;
                    const auto setting=spec->setting(p.id);
                    if (setting.empty() || p.type.canonical()!=setting) return refuse("Invalid operator parameter.",p.id);
                }
                for (const auto k:{"data","other","scale","bias","num_groups"})
                    if (spec->required(k) && !types.contains(k)) return refuse("Missing required input.",k);
                if (!types.contains("result")) return refuse("Missing result terminal.","result");
                const auto& data=*types.at("data");
                const auto leaf=castLeaf(data);
                if (!spec->accepts(leaf)) return refuse("Unsupported element type.","data");
                const auto scale=types.contains("scale") ? castLeaf(*types.at("scale")) : leaf;
                for (const auto& [id,t]:types) {
                    if (!spec->operand(id) && !spec->result(id)) continue;
                    if (!spec->acceptsPort(id,leaf,scale,castLeaf(*t)) || !spec->rank(id,data.rank,t->rank))
                        return refuse("Incompatible tensor type or rank.",id);
                }
                return true;
            }
            if (const auto* spec=composedTensor::find(op->catalog)) {
                std::map<std::string,const binding::TypeRef*> types;
                for (const auto& p:ports) {
                    if (p.input && !p.connected) continue;
                    if ((p.id=="result")==p.input || !types.emplace(p.id,&p.type).second)
                        return refuse("Unexpected or duplicate tensor terminal.",p.id);
                    if (p.id=="data" || p.id=="result") continue;
                    const auto parameter=spec->parameter(p.id);
                    if (parameter.empty() || p.type.canonical()!=parameter) return refuse("Invalid operator parameter.",p.id);
                }
                if (!types.contains("data") || !types.contains("result")) return refuse("Missing data or result.","data");
                const auto& data=*types.at("data");
                if (!spec->accepts(castLeaf(data)) || !binding::fullTypeEqual(data,*types.at("result")))
                    return refuse("Expected matching floating-point tensor types.","result");
                return true;
            }
            if (const auto* spec=axisIndex::find(op->catalog)) {
                std::map<std::string,const binding::TypeRef*> types;
                for (const auto& p:ports) {
                    if (p.input && !p.connected) continue;
                    if (spec->result(p.id)==p.input || !types.emplace(p.id,&p.type).second)
                        return refuse("Unexpected or duplicate axis terminal.",p.id);
                    if (spec->result(p.id) || p.id=="data") continue;
                    if (p.id==spec->second()) {
                        if (!spec->acceptsSecond(castLeaf(p.type),p.type.rank)) return refuse("Invalid axis operand.",p.id);
                        continue;
                    }
                    const auto setting=spec->setting(p.id);
                    if (setting.empty() || !binding::fullTypeEqual(p.type,binding::TypeRef::primitive(std::string(setting))))
                        return refuse("Invalid axis parameter.",p.id);
                }
                if (!types.contains("data") || !types.contains("result") ||
                    (!spec->second().empty() && !types.contains(std::string(spec->second()))) ||
                    (spec->result("indices") && !types.contains("indices"))) return refuse("Missing axis terminal.","data");
                const auto& data=*types.at("data");
                const auto leaf=axisDataLeaf(*spec,data);
                if (!spec->accepts(leaf,data.rank)) return refuse("Unsupported data type or rank.","data");
                const auto rank=types.at("result")->rank;
                if (!spec->resultRank(data.rank,rank,types.contains("keepdims"))) return refuse("Invalid result rank.","result");
                for (const auto& [id,t]:types)
                    if (spec->result(id) && !binding::fullTypeEqual(*t,textResultType(std::string(spec->resultLeaf(id,leaf)),rank)))
                        return refuse("Incompatible result type.",id);
                return true;
            }
            if (const auto* spec=predicate::find(op->catalog)) {
                std::map<std::string,const binding::TypeRef*> types;
                for (const auto& p:ports) {
                    if (p.input && !p.connected) continue;
                    if ((p.id=="result")==p.input || !types.emplace(p.id,&p.type).second) return refuse("Unexpected terminal.",p.id);
                    if (p.id=="result" || spec->operand(p.id)) continue;
                    const auto setting=spec->setting(p.id);
                    if (setting.empty() || !binding::fullTypeEqual(p.type,binding::TypeRef::primitive(std::string(setting))))
                        return refuse("Invalid operator parameter.",p.id);
                }
                if (!types.contains("data") || !types.contains("result")) return refuse("Missing data or result.","data");
                const auto& data=*types.at("data");
                auto leaf=tensorTransportLeaf(data);
                if (spec->kind==predicate::Kind::Identity && leaf.empty()) {
                    if (const auto element=sequenceLeaf(data)) leaf=element->canonical();
                }
                if (!spec->accepts(leaf)) return refuse("Unsupported operand element type.","data");
                if (spec->kind==predicate::Kind::Identity) {
                    if (!binding::fullTypeEqual(*types.at("result"),data)) return refuse("Identity preserves its full input type.","result");
                    return true;
                }
                auto rank=data.rank;
                for (const auto id:{"other","condition"}) {
                    if (!spec->operand(id)) continue;
                    if (!types.contains(id) || tensorTransportLeaf(*types.at(id))!=(std::string_view(id)=="condition"?"bool":leaf)) return refuse("Invalid operand.",id);
                    rank=(std::max)(rank,types.at(id)->rank);
                }
                if (!binding::fullTypeEqual(*types.at("result"),textResultType(spec->booleanResult?"bool":leaf,rank))) return refuse("Incompatible result.","result");
                return true;
            }
            if (tensorCreation(op->catalog)) {
                std::map<std::string,const binding::TypeRef*> types;
                for (const auto& terminal:ports) {
                    if (terminal.input && !terminal.connected) continue;
                    if ((terminal.id=="result")==terminal.input || !types.emplace(terminal.id,&terminal.type).second)
                        return refuse("Unexpected tensor terminal.",terminal.id);
                }
                const bool fill=op->catalog=="array.tensor.constant-of-shape";
                const bool eye=op->catalog=="array.tensor.eye-like";
                const bool shape=op->catalog=="array.tensor.shape-of";
                const std::string operand=fill?"shape":"data";
                if (!types.contains(operand) || !types.contains("result")) return refuse("Missing tensor terminal.",operand);
                const auto& data=*types.at(operand);
                const auto& result=*types.at("result");
                const auto i64=binding::TypeRef::primitive("i64");
                if ((!fill && !eye ? tensorTransportLeaf(data) : castLeaf(data)).empty() || castLeaf(result).empty())
                    return refuse("Unsupported tensor type.",operand);
                if (fill && !binding::fullTypeEqual(data,binding::TypeRef::array(i64,1))) return refuse("Expected an I64 shape vector.",operand);
                if (eye && (data.rank!=2 || result.rank!=2 || !creationNumeric(data))) return refuse("Expected a numeric matrix.",operand);
                std::string leaf=fill?"f32":castLeaf(data);
                for (const auto& [id,type]:types) {
                    if (id==operand || id=="result") continue;
                    if ((eye && id=="k") || (shape && (id=="start" || id=="end"))) {
                        if (binding::fullTypeEqual(*type,i64)) continue;
                    } else if ((fill && id=="value") || (eye && id=="prototype")) {
                        if (!type->rank && creationNumeric(*type)) {leaf=castLeaf(*type); continue;}
                    }
                    return refuse("Invalid creation parameter.",id);
                }
                const auto expected=(fill||eye)?textResultType(leaf,result.rank):textResultType("i64",shape?1:0);
                if (!binding::fullTypeEqual(result,expected)) return refuse("Unexpected result type.","result");
                return true;
            }
            if (tensorSliceOrNormalize(op->catalog)) {
                std::map<std::string,const binding::TypeRef*> types;
                for (const auto& p:ports) {
                    if (p.input && !p.connected) continue;
                    if ((p.id=="result")==p.input || !types.emplace(p.id,&p.type).second) return refuse("Unexpected tensor connection.",p.id);
                }
                if (!types.contains("data") || !types.contains("result") || !sliceDataType(op->catalog,*types.at("data")))
                    return refuse("Missing or unsupported data terminal.","data");
                const bool slice=op->catalog=="array.tensor.slice";
                if (slice && (!types.contains("starts") || !types.contains("ends") || !sliceIndexType(*types.at("starts"))))
                    return refuse("Slice requires two integer index vectors.","starts");
                if (op->catalog=="array.tensor.instance-normalization" && (!types.contains("scale") || !types.contains("bias")))
                    return refuse("Normalization requires scale and bias.","scale");
                for (const auto &[name,type]:types) {
                    auto expected=sliceParamType(op->catalog,name,*types.at("data"));
                    if (slice && (name=="starts" || name=="ends" || name=="axes" || name=="steps")) expected=*types.at("starts");
                    if (!expected || !binding::fullTypeEqual(*expected,*type)) return refuse("Incompatible tensor terminal.",name);
                }
                return true;
            }
            if (tensorRearrangement(op->catalog)) {
                const binding::TypeRef *data=nullptr;
                std::map<std::string,const binding::TypeRef*> types;
                for (const auto &p:ports) {
                    if (p.input && !p.connected) continue;
                    if ((p.id=="result")==p.input || !types.emplace(p.id,&p.type).second)
                        return refuse("Unexpected geometry connection.",p.id);
                    if (p.id=="data") data=&p.type;
                }
                if (!data || !geometryDataType(op->catalog,*data) || !types.contains("result"))
                    return refuse("Geometry requires a compatible data operand and result.","data");
                const bool conv=op->catalog=="array.tensor.conv-transpose";
                const auto required=conv?"weights":op->catalog=="array.tensor.tile"?"repeats":"blocksize";
                if (!types.contains(required)) return refuse("Missing geometry operand.",required);
                for (const auto &[name,type]:types) {
                    auto expected=geometrySetting(op->catalog,name);
                    if (name=="data" || name=="result" || (conv && name=="weights")) expected=*data;
                    if (conv && name=="bias") expected=tensorConvPortType(name,*data,true);
                    if (!expected || !binding::fullTypeEqual(*expected,*type)) return refuse("Incompatible geometry operand.",name);
                }
                return true;
            }
            if (tensorCast(op->catalog)) {
                const binding::TypeRef *data=nullptr,*result=nullptr,*target=nullptr;
                const bool like=op->catalog=="array.tensor.cast-like";
                std::map<std::string,bool> seen;
                for (const auto &p:ports) {
                    if (p.input && !p.connected) continue;
                    if (!seen.emplace(p.id,true).second || castLeaf(p.type).empty()) return refuse("Invalid cast connector.",p.id);
                    if (p.input && p.id=="data") data=&p.type;
                    else if (!p.input && p.id=="result") result=&p.type;
                    else if (p.input && p.id==(like ? "like" : "prototype")) target=&p.type;
                    else if (!(p.input && ((p.id=="saturate" && p.type.canonical()=="bool") ||
                             (p.id=="round_mode" && p.type.canonical()=="string")))) return refuse("Unexpected cast setting.",p.id);
                }
                if (!data || !result || data->rank!=result->rank || (like && !target) ||
                    (target && castLeaf(*target)!=castLeaf(*result))) return refuse("Inconsistent cast source, target or result.");
                return true;
            }

            if (op->catalog == "array.tensor.image-decoder") {
                std::set<std::string> seen;
                for (const auto &p : ports) {
                    if (p.input && !p.connected) continue;
                    const auto *expected = p.input && p.id == "encoded_stream" ? "array<u8>" :
                        p.input && p.id == "pixel_format" ? "string" :
                        !p.input && p.id == "result" ? "array<u8,rank=3>" : nullptr;
                    if (!expected || p.type.canonical() != expected || !seen.insert(p.id).second)
                        return refuse("Invalid ImageDecoder port.", p.id);
                }
                if (!seen.contains("encoded_stream") || !seen.contains("result"))
                    return refuse("ImageDecoder requires a U8 stream and a rank-three result.");
                return true;
            }
            if (tensorTextOp(op->catalog)) {
                std::map<std::string,const binding::TypeRef *> in,out;
                for (const auto &p:ports) {
                    if (p.input && !p.connected) continue;
                    if (!(p.input?in:out).emplace(p.id,&p.type).second) return refuse("Duplicate text port.",p.id);
                }
                if (!in.contains("data") || !textTensor(*in.at("data")) || out.empty()) return refuse("Missing text operand or result.");
                auto rank=static_cast<unsigned>(in.at("data")->rank);
                const bool normal=op->catalog=="array.tensor.string-normalize", split=op->catalog=="array.tensor.string-split";
                if (normal && (rank<1 || rank>2)) return refuse("Expected rank one or two.");
                if (split && rank>=16) return refuse("The split result requires another dimension.");
                const bool regex=op->catalog=="array.tensor.regex-full-match";
                const bool concat=!normal && !split && !regex;
                if (regex && !in.contains("pattern")) return refuse("Expected a RE2 pattern.","pattern");
                if (concat) {
                    if (!in.contains("other") || !textTensor(*in.at("other"))) return refuse("Expected two text operands.");
                    rank=(std::max)(rank,static_cast<unsigned>(in.at("other")->rank));
                }
                for (const auto &[id,t]:in) {
                    if (id=="data" || (concat && id=="other")) continue;
                    std::string expected;
                    if ((normal && (id=="action" || id=="locale")) || (split && id=="delimiter") || (regex && id=="pattern")) expected="string";
                    else if (normal && id=="stopwords") expected="array<string>";
                    else if (normal && id=="case_sensitive") expected="bool";
                    else if (split && id=="maxsplit") expected="i64";
                    if (expected.empty() || t->canonical()!=expected) return refuse("Invalid text setting.",id);
                }
                for (const auto &[id,t]:out) {
                    bool count=split && id=="lengths";
                    const auto leaf=regex ? "bool" : count ? "i64" : "string";
                    if ((!count && id!="result") || t->canonical()!=textResultType(leaf,rank+(split && !count)).canonical())
                        return refuse("Incorrect text result type or rank.",id);
                }
                return true;
            }
            if (tensorSequenceOp(op->catalog)) {
                using T=binding::TypeRef;
                auto a=op->catalog.substr(std::string_view("array.tensor.sequence-").size());
                std::map<std::string,const T*> ins;
                const T *out{};
                for (auto &p:ports) {
                    if (!p.input) {
                        if (out || p.id!="result") return refuse("Unexpected sequence output.",p.id);
                        out=&p.type;
                    } else if (p.connected && !ins.emplace(p.id,&p.type).second) return refuse("Duplicate sequence input.",p.id);
                }
                if (!out || (a!="empty" && !ins.contains("data"))) return refuse("Missing sequence operand or result.");
                bool tensor=a=="empty" || a=="construct" || a=="split";
                auto leaf=!ins.contains("data")?std::optional(T::primitive("f32")):
                    tensor?seqTensorElement(*ins.at("data")):sequenceLeaf(*ins.at("data"));
                if (!leaf || (a=="insert" && !ins.contains("item")) || (a=="at" && !ins.contains("position"))) return refuse("Incomplete sequence signature.");
                if (a=="length") { if (out->canonical()!="i64") return refuse("Sequence length must be I64."); }
                else if (a=="at" || a=="concat") { auto dst=seqTensorElement(*out);if (!dst || dst->name!=leaf->name) return refuse("Invalid sequence tensor output."); }
                else if (out->canonical()!=sequenceType(*leaf).canonical()) return refuse("The sequence result must preserve its element type.");
                for (auto &[k,t]:ins) {
                    if (k=="data") continue;
                    if ((a=="construct" && k.starts_with("data_")) || (a=="insert" && k=="item") ||
                        ((a=="at" || a=="concat") && k=="prototype")) {
                        auto element=seqTensorElement(*t);
                        if (!element || element->name!=leaf->name || (k=="prototype" && t->canonical()!=out->canonical())) return refuse("Sequence element type mismatch.",k);
                    } else if ((a=="insert" || a=="erase" || a=="at") && k=="position") {
                        if (t->canonical()!="i32" && t->canonical()!="i64") return refuse("Position must be an integer scalar.",k);
                    } else if (a=="split" && k=="sizes") {
                        auto el=seqTensorElement(*t);if (!el || t->rank>1 || (el->name!="i32" && el->name!="i64")) return refuse("Invalid split sizes.",k);
                    } else if (((a=="split" || a=="concat") && k=="axis") || (a=="split" && k=="keepdims") || (a=="concat" && k=="new_axis")) {
                        if (t->canonical()!="i64") return refuse("Sequence attribute must be I64.",k);
                    } else return refuse("Unknown sequence operand.",k);
                }
                return true;
            }
            if (tensorMatrixProduct(op->catalog)) {
                const bool gemm=op->catalog=="array.tensor.gemm";
                const CanonicalNumericAggregatePort *a{},*b{},*c{},*y{};
                std::set<std::pair<bool,std::string>> used;
                for (const auto &p:ports) {
                    if (!used.emplace(p.input,p.id).second) return refuse("Duplicate matrix port.",p.id);
                    if (!p.input && p.id=="result") y=&p;
                    else if (p.input && p.id=="data" && p.connected) a=&p;
                    else if (p.input && p.id=="other" && p.connected) b=&p;
                    else if (p.input && gemm && p.id=="bias") {if (p.connected) c=&p;}
                    else if (p.input && gemm && (p.id=="alpha" || p.id=="beta" || p.id=="trans_a" || p.id=="trans_b")) {
                        if (p.connected && p.type.canonical()!=(p.id.starts_with("trans_")?"i64":"f64")) return refuse("Wrong matrix parameter type.",p.id);
                    } else return refuse("Unknown or missing matrix operand.",p.id);
                }
                if (!a || !b || !y || !a->type.rank || !b->type.rank ||
                    (gemm && b->type.rank!=2)) return refuse("Matrix operand rank is invalid.");
                auto leaf=tensorShapeResultType(a->type,0);
                if (!leaf || !tensorMathLeaf(op->catalog,leaf->name)) return refuse("Unsupported matrix element type.");
                const auto check=[&](const CanonicalNumericAggregatePort &p,unsigned rank) {
                    auto t=tensorShapeResultType(a->type,rank);return t && binding::fullTypeEqual(*t,p.type);
                };
                if (!check(*b,b->type.rank) || (c && (c->type.rank>y->type.rank || !check(*c,c->type.rank))) ||
                    !check(*y,tensorProductRank(a->type.rank,b->type.rank))) return refuse("Inconsistent matrix signature.");
                return true;
            }
            const bool binary=op->catalog.ends_with(".pow") || op->catalog.ends_with(".div");
            const bool clip=op->catalog.ends_with(".clip"),selu=op->catalog.ends_with(".selu");
            const CanonicalNumericAggregatePort *data{},*out{},*other{};
            std::vector<const CanonicalNumericAggregatePort*> operands,bounds;
            std::set<std::pair<bool,std::string>> seen;
            for (const auto &p:ports) {
                if (!seen.emplace(p.input,p.id).second) return refuse("Duplicate tensor math connector.",p.id);
                if (!p.input) {
                    if (p.id!="result") return refuse("Unknown tensor math result.",p.id);
                    out=&p;continue;
                }
                const bool dataPort=p.id=="data" || (op->variadic && p.id.starts_with("data_"));
                if (dataPort || (p.id=="other" && binary)) {
                    if (!p.connected) return refuse("Missing tensor math operand.",p.id);
                    if (p.id=="data") data=&p;
                    else if (p.id=="other") other=&p;
                    operands.push_back(&p);
                } else if (op->reduction && (p.id=="axes" || p.id=="keepdims" || p.id=="noop_with_empty_axes")) {
                    if (p.connected && p.type.canonical()!=(p.id=="axes"?"array<i64>":"i64")) return refuse("Invalid reduction parameter.",p.id);
                } else if (clip && (p.id=="min" || p.id=="max")) {
                    if (p.connected) bounds.push_back(&p);
                } else if (selu && (p.id=="alpha" || p.id=="gamma")) {
                    if (p.connected && p.type.canonical()!="f64") return refuse("SELU coefficients must be F64.",p.id);
                } else return refuse("Unknown tensor math operand.",p.id);
            }
            if (!data || !out || (binary && !other)) return refuse("Missing tensor math operand or result.");
            const auto leaf=tensorShapeResultType(data->type,0);
            if (!leaf || !tensorMathLeaf(op->catalog,leaf->name)) return refuse("Unsupported tensor math data type.");
            unsigned rank=0;
            for (const auto *p:operands) {
                auto cell=tensorShapeResultType(p->type,0);
                if (!cell || (p==other && op->catalog.ends_with(".pow") ? !tensorMathLeaf("array.tensor.div",cell->name) :
                              !binding::fullTypeEqual(*leaf,*cell))) return refuse("Incompatible operand element type.",p->id);
                rank=(std::max)(rank,static_cast<unsigned>(p->type.rank));
            }
            for (const auto *p:bounds) if (!binding::fullTypeEqual(*leaf,p->type)) return refuse("Clip bounds must match the data element.",p->id);
            if (op->reduction ? out->type.rank>rank : out->type.rank!=rank) return refuse("Invalid tensor math result rank.");
            const auto expected=tensorShapeResultType(data->type,out->type.rank);
            if (!expected || !binding::fullTypeEqual(*expected,out->type)) return refuse("Invalid tensor math result type.");
            return true;
        }
        if (const auto *op=tensorView(id)) {
            const CanonicalNumericAggregatePort *data{},*index{};
            std::vector<const CanonicalNumericAggregatePort*> outputs,additional;
            bool shape=false;
            std::set<std::pair<bool,std::string>> seen;
            for (const auto &p:ports) {
                if (!seen.emplace(p.input,p.id).second) return refuse("Repeated tensor transformation connector.",p.id);
                if (p.input && !p.connected) {
                    const bool optional=(p.id=="axis" && (op->catalog=="array.tensor.flatten" || op->catalog=="array.tensor.gather" || op->catalog=="array.tensor.concat" || op->catalog=="array.tensor.split")) ||
                        (p.id=="axes" && op->catalog=="array.tensor.squeeze") || (p.id=="perm" && op->catalog=="array.tensor.transpose") ||
                        ((p.id=="sizes" || p.id=="parts" || p.id=="smaller_last") && op->catalog=="array.tensor.split");
                    if (optional) continue;
                    return refuse("Undriven tensor transformation input.",p.id);
                }
                if (p.input && p.id=="data") data=&p;
                else if (p.input && p.id.starts_with("data_") && op->catalog=="array.tensor.concat") additional.push_back(&p);
                else if (!p.input && (p.id=="result" || (op->catalog=="array.tensor.split" && p.id.starts_with("result_")))) outputs.push_back(&p);
                else if (p.input && p.id=="indices" && op->catalog=="array.tensor.gather") index=&p;
                else if (p.input && p.type.canonical()=="array<i64>" &&
                    ((p.id=="shape" && op->catalog=="array.tensor.expand") || (p.id=="perm" && op->catalog=="array.tensor.transpose") ||
                     (p.id=="axes" && op->catalog=="array.tensor.squeeze") || (p.id=="sizes" && op->catalog=="array.tensor.split"))) shape |= p.id=="shape";
                else if (p.input && p.type.canonical()=="i64" && ((p.id=="axis" && (op->catalog=="array.tensor.flatten" ||
                         op->catalog=="array.tensor.gather" || op->catalog=="array.tensor.concat" || op->catalog=="array.tensor.split")) ||
                         ((p.id=="parts" || p.id=="smaller_last") && op->catalog=="array.tensor.split"))) {}
                else return refuse("Unexpected tensor transformation connector.",p.id);
            }
            if (!data || outputs.empty() || (op->catalog=="array.tensor.expand" && !shape) || (op->catalog=="array.tensor.gather" && !index))
                return refuse("Missing tensor transformation data, parameter or result.");
            for (const auto *p:additional) if (!binding::fullTypeEqual(p->type,data->type)) return refuse("Concat input types or ranks differ.",p->id);
            if (index) {
                const auto t=tensorShapeResultType(index->type,0);
                if (!t || (t->name!="i32" && t->name!="i64") || !data->type.rank) return refuse("Gather requires a ranked tensor and integer indices.");
            }
            for (const auto *p:outputs) {
                const auto rank=p->type.rank;
                const auto expected = op->catalog == "array.tensor.transpose" && !tensorTransportLeaf(data->type).empty()
                    ? std::optional{data->type} : tensorViewResultType(data->type, rank);
                if (!expected || !binding::fullTypeEqual(*expected,p->type)) return refuse("Transformation must preserve the element type.",p->id);
                if ((op->catalog=="array.tensor.flatten" && rank!=2) ||
                    ((op->catalog=="array.tensor.transpose" || op->catalog=="array.tensor.concat" || op->catalog=="array.tensor.split") && rank!=data->type.rank) ||
                    (op->catalog=="array.tensor.squeeze" && rank>data->type.rank) || (op->catalog=="array.tensor.expand" && rank<data->type.rank) ||
                    (index && rank!=data->type.rank-1+index->type.rank)) return refuse("Inconsistent tensor result rank.",p->id);
            }
            return true;
        }
        if (axisNormalization(id)) {
            const CanonicalNumericAggregatePort *data=nullptr,*result=nullptr;
            bool axis=false,flatten=false;
            for (const auto &p:ports) {
                if (p.id=="data" && p.input && p.connected && !data) data=&p;
                else if (p.id=="result" && !p.input && !result) result=&p;
                else if (p.id=="axis" && p.input && p.type.canonical()=="i64" && !axis) axis=true;
                else if (p.id=="flatten_tail" && p.input && p.type.canonical()=="i64" && !flatten) flatten=true;
                else return refuse("Unexpected or duplicate normalization connector.",p.id);
            }
            if (!data || !result || !data->type.rank || !binding::fullTypeEqual(data->type,result->type))
                return refuse("Normalization requires matching floating array connectors.");
            const auto leaf = tensorShapeResultType(data->type,0);
            const bool compact = leaf && compactTensorFloat(leaf->name);
            if (!compact && !elementwiseType(data->type))
                return refuse("Unsupported normalization element type.","data");
            return true;
        }
        if (const auto *op=tensorPadBatch(id)) {
            const auto port=[&](std::string_view k) -> const CanonicalNumericAggregatePort* {
                for (const auto &p:ports) if (p.id==k) return &p;
                return nullptr;
            };
            const auto *x=port("data"),*y=port("result");
            if (!x || !y || !binding::fullTypeEqual(x->type,y->type)) return refuse("Input and result types must agree.");
            const auto padLeaf = op->pad ? tensorTransportLeaf(x->type) : std::string{};
            if (op->pad ? padLeaf.empty() || !binding::fullTypeEqual(x->type, textResultType(padLeaf, x->type.rank))
                        : !tensorShapeResultType(x->type, x->type.rank))
                return refuse("Invalid dense input tensor.");
            if (op->pad && !port("pads")) return refuse("Pad requires its pads input.");
            const auto batchFloatArray = [](const binding::TypeRef &type) {
                if (!type.rank) return false;
                if (elementwiseType(type)) return true;
                const auto element = tensorShapeResultType(type, 0);
                return element && (element->name == "f16" || element->name == "bf16");
            };
            if (!op->pad) {
                if (!batchFloatArray(x->type)) return refuse("Batch normalization requires a floating array.");
                for (auto k:{"scale","bias","mean","variance"}) if (!port(k)) return refuse("Missing batch normalization input.",k);
                if (!binding::fullTypeEqual(port("scale")->type,port("bias")->type) || !binding::fullTypeEqual(port("mean")->type,port("variance")->type))
                    return refuse("Scale/bias and mean/variance require matched type pairs.");
            }
            for (auto p=ports.begin();p!=ports.end();++p) {
                const auto k=p->id;
                if (std::any_of(ports.begin(),p,[&](const auto &s){return s.id==k;})) return refuse("Duplicate tensor connector.",k);
                const bool output=k=="result" || k=="running_mean" || k=="running_variance" || k=="saved_mean" || k=="saved_variance";
                if (p->input==output || (p->input && padBatchRequired(*op,k) && !p->connected)) return refuse("Invalid tensor connector direction.",k);
                if (k=="data" || k=="result") continue;
                const auto type=p->type.canonical();
                if (op->pad) {
                    if (k=="pads" && type=="array<i64>") continue;
                    if (k=="axes" && (type=="array<i32>" || type=="array<i64>")) continue;
                    if (k=="mode" && type=="i64") continue;
                    if (k=="fill" && p->type.rank <= 1 &&
                        binding::fullTypeEqual(textResultType(padLeaf, p->type.rank), p->type)) continue;
                } else {
                    if ((k=="epsilon" || k=="momentum") && type=="f64") continue;
                    if ((k=="training" || k=="spatial") && type=="i64") continue;
                    if (padBatchRequired(*op,k) && batchFloatArray(p->type)) continue;
                    if (output && binding::fullTypeEqual(port(k=="running_mean" || k=="saved_mean"?"mean":"variance")->type,p->type)) continue;
                }
                return refuse("Unexpected connector or type.",k);
            }
            return true;
        }
        if (const auto *op=elementwiseDefinition(id)) {
            const CanonicalNumericAggregatePort *data=nullptr,*param=nullptr,*out=nullptr;
            for (const auto &p:ports) {
                if (p.input && p.connected && p.id=="data" && !data) data=&p;
                else if (p.input && p.connected && p.id=="slope" && op->parameter && !param) param=&p;
                else if (!p.input && p.id=="result" && !out) out=&p;
                else return refuse("Unexpected or duplicate elementwise port.",p.id);
            }
            if (!data || !out || op->parameter!=bool(param) || !elementwiseType(*op,data->type) || !binding::fullTypeEqual(data->type,out->type))
                return refuse("Elementwise data and result must agree.");
            if (!param) return true;
            return elementwiseParameter(*op,data->type,param->type) || refuse("Invalid elementwise parameter.");
        }
        if (const auto *pool=tensorPool(id)) {
            const auto data=std::find_if(ports.begin(),ports.end(),[](const auto &p){return p.id=="data" && p.input && p.connected;});
            if (data==ports.end()) return refuse("Missing pooling input.","data");
            bool kernel=pool->global, result=false;
            for (auto it=ports.begin(); it!=ports.end(); ++it) {
                if (std::any_of(ports.begin(),it,[&](const auto &p){return p.id==it->id;})) return refuse("Duplicate pooling connector.",it->id);
                const auto type=tensorPoolPort(*pool,it->id,data->type,it->type);
                if (!type || it->input==(it->id=="result" || it->id=="indices") || !binding::fullTypeEqual(*type,it->type))
                    return refuse("Invalid pooling connector.",it->id);
                if (it->id=="kernel_shape") kernel=it->connected;
                if (it->id=="result") result=true;
            }
            return (kernel && result) || refuse("Pooling requires a kernel and result.");
        }
        if (isTensorConv(id)) {
            const auto data=std::find_if(ports.begin(),ports.end(),[](const auto &p){return p.id=="data" && p.input && p.connected;});
            if (data==ports.end()) return refuse("Missing convolution data.","data");
            bool weights=false, result=false;
            for (auto it=ports.begin(); it!=ports.end(); ++it) {
                if (std::any_of(ports.begin(),it,[&](const auto &p){return p.id==it->id;})) return refuse("Duplicate convolution connector.",it->id);
                const auto type=tensorConvPortType(it->id,data->type);
                if (!type || it->input==(it->id=="result") || !binding::fullTypeEqual(*type,it->type))
                    return refuse("Incompatible convolution connector.",it->id);
                if (it->id=="weights") weights=it->connected;
                if (it->id=="result") result=true;
            }
            return (weights && result) || refuse("Convolution requires weights and a result.");
        }
        if (const auto *shape = tensorShapeIdentity(id)) {
            const CanonicalNumericAggregatePort *data{}, *parameter{}, *result{};
            if (ports.size()!=3) return refuse("Tensor shape requires three connectors.");
            for (const auto &p : ports) {
                if (p.input && p.connected && p.id=="data" && !data) data=&p;
                else if (p.input && p.connected && p.id==shape->parameter && !parameter) parameter=&p;
                else if (!p.input && p.id=="result" && !result) result=&p;
                else return refuse("Unexpected or undriven tensor shape connector.",p.id);
            }
            if (!data || !parameter || !result) return refuse("Missing tensor shape connector.");
            if (!binding::fullTypeEqual(parameter->type,binding::TypeRef::array(binding::TypeRef::primitive("i64"),1)))
                return refuse("Shape and axes require a vector of I64.",shape->parameter);
            const unsigned rank = result->type.kind==binding::TypeKind::Array ? result->type.rank : 0U;
            const auto target=tensorViewResultType(data->type,rank);
            if (!target || !binding::fullTypeEqual(*target,result->type) ||
                (shape->parameter=="axes" && data->type.kind==binding::TypeKind::Array && data->type.rank>rank))
                return refuse("Invalid leaf or rank on tensor shape result.","result");
            return true;
        }
        if (!tensorBinaryIdentity(id).empty()) {
            const CanonicalNumericAggregatePort *a = nullptr, *b = nullptr, *output = nullptr;
            if (ports.size() != 3) return refuse("Tensor arithmetic requires a, b and result.");
            for (const auto &p : ports) {
                if (p.input && p.connected && p.id == "a" && !a) a = &p;
                else if (p.input && p.connected && p.id == "b" && !b) b = &p;
                else if (!p.input && p.id == "result" && !output) output = &p;
                else return refuse("Unexpected or undriven Tensor arithmetic connector.", p.id);
            }
            if (!a || !b || !output) return refuse("Tensor arithmetic lost a required connector.");
            const auto result = tensorBinaryResultType(a->type,b->type);
            if (!result || !binding::fullTypeEqual(*result,output->type))
                return refuse("Tensor arithmetic requires matching supported numeric leaves and the maximum operand rank.", "result");
            return true;
        }
        if(id==canonicalNumericAggregateAddId&&std::any_of(ports.begin(),ports.end(),[](const auto &p){return p.input&&(p.type.name=="c32"||p.type.name=="c64");}))
            return canonicalNumericScalarPaletteSignatureValid(id,ports,message,at);
        const auto target=canonicalNumericConversionTarget(id);
        if(!target.empty())return canonicalNumericConversionTreeSignatureValid(id,ports,message,at);
        if(id==canonicalNumericCoercionId||id==canonicalNumericExactAbsId||!target.empty()) {
            const std::string_view inputId=target.empty()?"in":"value";
            if(ports.size()!=2||ports[0].id!=inputId||!ports[0].input||!ports[0].connected||
                ports[1].id!="result"||ports[1].input||!plainScalar(ports[0].type)||!plainScalar(ports[1].type))
                return refuse("Scalar numeric adaptation requires exactly driven plain numeric in and result connectors.");
            if(id==canonicalNumericExactAbsId&&(!binding::fullTypeEqual(ports[0].type,ports[1].type)||
                (ports[0].type.name!="i8"&&ports[0].type.name!="i16"&&ports[0].type.name!="f32")))
                return refuse("Exact-width Abs requires identical plain i8, i16 or f32 connectors.");
            if(!target.empty() && ports[1].type.name!=target)
                return refuse("An authored numeric conversion must retain its exact destination representation.","result");
            return true;
        }
        if(!canonicalNumericAggregateOperationSupported(id) || ports.size()<3 || ports.size()>17)return refuse("Owned Add requires two through sixteen actual operands and one result.");
        const CanonicalNumericAggregatePort *output=nullptr;std::array<const CanonicalNumericAggregatePort *,16> inputs{};
        std::size_t count=0,rank=0;
        for(const auto &port:ports) {
            if(!leaf(port.type))return refuse("Owned Add admits plain finite numeric primitives or Arrays, with complete nominal schemas prevalidated.",port.id);
            if(!port.input){if(port.id!="result" || output)return refuse("Owned Add has exactly one result connector.",port.id);output=&port;continue;}
            const auto ordinal=canonicalNumericAddInputOrdinal(port.id);
            if(!ordinal || inputs[*ordinal] || !port.connected)return refuse("Owned Add requires unique driven canonical a,b,input_3..16 connectors.",port.id);
            inputs[*ordinal]=&port;++count;
            if(port.type.kind==binding::TypeKind::Array) {if(rank && rank!=port.type.rank)return refuse("Incompatible aggregate shapes or Cluster fields",port.id);rank=port.type.rank;}
        }
        if(!output || count<2 || !inputs[0] || !inputs[1])return refuse("Owned Add requires its actual a,b operands and result.");
        std::string_view result;
        for(const auto *port:inputs)if(port)result=result.empty()?leaf(port->type)->name:numeric::binaryPromotionType(result,leaf(port->type)->name);
        if(!numeric::supportedPhysicalType(result))return refuse("The complete Add type fold requires an unsupported value carrier.");
        auto expected=binding::TypeRef::primitive(result);if(rank)expected=binding::TypeRef::array(std::move(expected),rank);
        if(output->type!=expected)return refuse("Owned Add result must equal the complete ordered promotion of the actual operands.",output->id);
        return true;
    }catch(...){return refuse("Owned Add signature validation failed without admitting a partial schema.");}
}
bool canonicalNumericAggregateShouldUse(std::span<const CanonicalNumericAggregatePort> ports) noexcept {
    if(std::any_of(ports.begin(),ports.end(),[](const auto &p){return p.type.kind==binding::TypeKind::Cluster||(p.type.kind==binding::TypeKind::Array&&!p.type.children.empty()&&p.type.children.front().kind!=binding::TypeKind::Primitive);}))
        return canonicalNumericScalarPaletteSignatureValid(canonicalNumericAggregateAddId,ports);
    if(!canonicalNumericAggregateSignatureValid(canonicalNumericAggregateAddId,ports))return false;
    std::string_view exact;
    for(const auto &p:ports)if(p.input) {
        if(p.type.kind==binding::TypeKind::Array)return true;
        if(p.type.name!="i32" && p.type.name!="u32" && p.type.name!="i64" && p.type.name!="u64" && p.type.name!="f64")return true;
        if(!exact.empty() && exact!=p.type.name)return true;exact=p.type.name;
    }
    return false;
}
}
