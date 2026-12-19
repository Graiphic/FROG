#include "FunctionPolymorphism.hpp"
#include "frog_native_engine/FunctionPolymorphicResolution.hpp"
#include "frog_native_engine/IndexArrayBinding.hpp"
#include "frog_native_engine/ArrayEditSemantics.hpp"
#include "frog_native_engine/BuildArrayBinding.hpp"
#include "frog_native_engine/ReshapeArraySemantics.hpp"
#include "frog_native_engine/ArrayPaletteSemantics.hpp"
#include "frog_native_engine/StringPaletteSemantics.hpp"
#include "frog_native_engine/BinarySerializationBinding.hpp"
#include "frog_native_engine/ComparisonBinding.hpp"
#include "frog_native_engine/ErrorPaletteBinding.hpp"
#include "frog_native_engine/ClusterFunctionBinding.hpp"
#include "frog_native_engine/CanonicalNumericAggregate.hpp"
#include "frog/semantics/studio_numeric_promotion.hpp"
#include <bit>
#include <algorithm>
#include <array>
#include <map>

namespace frog::native_engine::binding {
namespace {
BindingResult known(TypeRef type) {
    return {{type.known() ? ResolutionStatus::Compatible : ResolutionStatus::Unresolved,
        std::move(type), {}, {}}, true, {}};
}
BindingResult invalid(std::string message) {
    return {{ResolutionStatus::Incompatible, {}, "binding.polymorphic_operands", std::move(message)}, false, {}};
}
BindingResult unresolved() {
    return {{ResolutionStatus::Unresolved, {}, "binding.type_unresolved",
        "Connect a type-defining input to specialize this function."}, false, {}};
}
bool named(std::string_view value, std::initializer_list<std::string_view> names) {
    return std::find(names.begin(), names.end(), value) != names.end();
}
TypeResolution commonType(const TypeRef &a,const TypeRef &b,bool lift=false) {
    return commonPolymorphicType(a,b,lift);
}

TypeRef dropDimension(const TypeRef &array) {
    return array.rank > 1 ? TypeRef::array(array.children.front(), array.rank - 1) : array.children.front();
}
bool realNumber(const TypeRef &type) {
    return type.numeric() && !type.name.starts_with("c");
}
using LeafMap = std::function<TypeRef(const TypeRef &)>;
TypeRef mapLeaves(const TypeRef &type,const LeafMap &leaf) {
    return mapPolymorphicLeaves(type,leaf);
}
#include "ArrayAuthoringDefaults.inc"
}

BindingResult positionalClusterOutput(const DiagramNode &node,std::vector<TypeRef> fields,bool defaultNames) {
    const auto count=fields.size();
    std::vector<std::string> ids;
    std::vector<std::string> names;
    if(node.clusterFieldIdPaths.size()!=node.clusterFieldNames.size())
        return invalid("The output Cluster requires a name for each configured field identity.");
    for(std::size_t row=0;row<std::min(count,node.clusterFieldIdPaths.size());++row) {
        const auto &path=node.clusterFieldIdPaths[row];
        if(path.size()!=1 || path.front().empty() || std::find(ids.begin(),ids.end(),path.front())!=ids.end())
            return invalid("Output Cluster field identities must be unique direct fields.");
        ids.push_back(path.front());
        names.push_back(node.clusterFieldNames[row]);
    }
    // Preserve configured fields when the user changes Cluster Size.
    for(std::size_t suffix=ids.size()+1;ids.size()<count;++suffix) {
        auto id="element"+std::to_string(suffix);
        if(std::find(ids.begin(),ids.end(),id)==ids.end()) {
            ids.push_back(id);
            names.push_back(std::move(id));
        }
    }
    auto cluster=TypeRef::cluster(std::move(ids),std::move(fields));
    if(defaultNames || !node.clusterFieldNames.empty())cluster.fieldNames=std::move(names);
    return known(std::move(cluster));
}

static BindingResult resolvePolymorphicFunctionImpl(const DiagramNode &node,
    const FunctionBindingDefinition &definition, std::string_view port,
    const FunctionInputResolver &input, std::span<const std::string> wiredInputs,
    std::optional<std::string_view> formatLiteral) {
    if (const auto *op=tensorMath(definition.catalogId)) {
        const auto connected=[&](std::string_view k){return std::find(wiredInputs.begin(),wiredInputs.end(),k)!=wiredInputs.end();};
        if (op->catalog == "array.tensor.optional-get") {
            if (!connected("data")) return unresolved();
            auto source = input("data");
            if (!source.resolution.accepted() || port == "data") return source;
            if (port != "result") return unresolved();
            if (const auto *payload = optionalPayloadType(source.resolution.type)) return known(*payload);
            return invalid("Optional Get Element requires a supported tensor, sequence, or Optional of either.");
        }
        if (op->catalog == "array.tensor.optional-has") {
            if (port == "result") return known(TypeRef::primitive("bool"));
            if (port != "data" || !connected("data")) return unresolved();
            auto source = input("data");
            if (!source.resolution.accepted() || optionalPayloadType(source.resolution.type)) return source;
            return invalid("Optional Has Element requires a supported tensor, sequence, or Optional of either.");
        }
        if (tensorSequenceOp(op->catalog)) {
            auto action=op->catalog.substr(std::string_view("array.tensor.sequence-").size());
            if (port=="axis" || port=="keepdims" || port=="new_axis") return known(TypeRef::primitive("i64"));
            if (port!="result") return connected(port)?input(port):unresolved();
            if (action=="empty" && !connected("data")) return known(sequenceType(TypeRef::primitive("f32")));
            if (!connected("data")) return unresolved();
            auto src=input("data");
            if (!src.resolution.accepted()) return src;
            bool tensor=action=="empty" || action=="construct" || action=="split";
            // An absent Optional uses a typed empty sequence as its payload.
            auto leaf=tensor?seqTensorElement(src.resolution.type):sequenceLeaf(src.resolution.type);
            if (!leaf) return invalid("Expected a sequence or tensor with a supported element type.");
            if (action=="length") return known(TypeRef::primitive("i64"));
            if (action!="at" && action!="concat") return known(sequenceType(*leaf));
            if (connected("prototype")) {
                auto p=input("prototype");
                if (!p.resolution.accepted()) return p;
                auto pl=seqTensorElement(p.resolution.type);
                if (!pl || pl->name!=leaf->name) return invalid("The result prototype must have the sequence element type.");
                return p;
            }
            return node.reshapeArrayDimensions?known(TypeRef::array(*leaf,node.reshapeArrayDimensions)):known(*leaf);
        }

        if (op->catalog == "array.tensor.image-decoder") {
            if (port == "encoded_stream") return known(textResultType("u8", 1));
            if (port == "pixel_format") return known(TypeRef::primitive("string"));
            if (port == "result") return known(textResultType("u8", 3));
            return unresolved();
        }
        if (tensorTextOp(op->catalog)) {
            if (port=="case_sensitive") return known(TypeRef::primitive("bool"));
            if (port=="locale" || port=="delimiter" || port=="action" || port=="pattern") return known(TypeRef::primitive("string"));
            if (port=="maxsplit") return known(TypeRef::primitive("i64"));
            if (port=="stopwords") return known(textResultType("string",1));
            if (port=="data" || port=="other") return connected(port)?input(port):unresolved();
            if (!connected("data")) return unresolved();
            const auto first=input("data");
            if (!first.resolution.accepted()) return first;
            if (!textTensor(first.resolution.type)) return invalid("Expected a UTF-8 string tensor.");
            unsigned rank=first.resolution.type.rank;
            if (op->catalog=="array.tensor.string-normalize" && (rank==0 || rank>2))
                return invalid("String normalization requires a vector or one-row matrix.");
            if (op->catalog=="array.tensor.string-concat") {
                if (!connected("other")) return unresolved();
                auto second=input("other");
                if (!second.resolution.accepted()) return second;
                if (!textTensor(second.resolution.type)) return invalid("Both text operands must be string tensors.");
                rank=(std::max)(rank,static_cast<unsigned>(second.resolution.type.rank));
            }
            if (op->catalog=="array.tensor.string-split") {
                if (rank==16) return invalid("Split requires an additional tensor dimension.");
                if (port=="lengths") return known(textResultType("i64",rank));
                ++rank;
            }
            const auto leaf=op->catalog=="array.tensor.regex-full-match" ? "bool" : "string";
            return port=="result"?known(textResultType(leaf,rank)):unresolved();
        }
        if (tensorCast(op->catalog)) {
            if (port=="saturate") return known(TypeRef::primitive("bool"));
            if (port=="round_mode") return known(TypeRef::primitive("string"));
            if (port=="data" || port=="prototype" || port=="like")
                return connected(port) ? input(port) : unresolved();
            if (port!="result" || !connected("data")) return unresolved();
            const auto data=input("data");
            if (!data.resolution.accepted()) return data;
            if (castLeaf(data.resolution.type).empty()) return invalid("Unsupported Cast source element type.");
            const bool like=op->catalog=="array.tensor.cast-like";
            const std::string prototype=like ? "like" : "prototype";
            std::string target=node.valueType.empty() ? "f32" : node.valueType;
            if (connected(prototype)) {
                const auto sample=input(prototype);
                if (!sample.resolution.accepted()) return sample;
                target=castLeaf(sample.resolution.type);
            } else if (like) return unresolved();
            if (target.empty() || castLeaf(TypeRef::primitive(target)).empty())
                return invalid("Unsupported Cast destination element type.");
            return known(textResultType(target,data.resolution.type.rank));
        }
        if (tensorRearrangement(op->catalog)) {
            if (auto setting=geometrySetting(op->catalog,port)) return known(*setting);
            if (port=="data") return connected(port)?input(port):unresolved();
            if (!connected("data")) return unresolved();
            const auto data=input("data");
            if (!data.resolution.accepted()) return data;
            if (!geometryDataType(op->catalog,data.resolution.type)) return invalid("Invalid geometry data type or rank.");
            if (port=="result") return data;
            if (op->catalog=="array.tensor.conv-transpose") {
                if (port=="weights") return data;
                if (port=="bias") return known(*tensorConvPortType(port,data.resolution.type,true));
            }
            return unresolved();
        }
        if (tensorSliceOrNormalize(op->catalog)) {
            if (port=="data") return connected(port)?input(port):unresolved();
            if (op->catalog=="array.tensor.slice" && (port=="starts" || port=="ends" || port=="axes" || port=="steps")) {
                if (connected(port)) return input(port);
                if (connected("starts")) return input("starts");
                return known(binding::TypeRef::array(binding::TypeRef::primitive("i64"),1));
            }
            if (!connected("data")) return unresolved();
            const auto data=input("data");
            if (!data.resolution.accepted()) return data;
            if (!sliceDataType(op->catalog,data.resolution.type)) return invalid("Unsupported tensor data type or rank.");
            const auto type=sliceParamType(op->catalog,port,data.resolution.type);
            if (type) return known(*type);
            return unresolved();
        }
        if (tensorCreation(op->catalog)) {
            const bool fill=op->catalog=="array.tensor.constant-of-shape";
            const bool eye=op->catalog=="array.tensor.eye-like";
            const auto i64=TypeRef::primitive("i64");
            if (port=="shape") return known(TypeRef::array(i64,1));
            if (port=="k" || port=="start" || port=="end") return known(i64);
            if (port=="data" || port=="value" || port=="prototype") return connected(port)?input(port):unresolved();
            if (port!="result") return unresolved();
            const auto operand=fill?"shape":"data";
            if (!connected(operand)) return unresolved();
            const auto source=input(operand);
            if (!source.resolution.accepted()) return source;
            if (op->catalog=="array.tensor.shape-of") return known(TypeRef::array(i64,1));
            if (op->catalog=="array.tensor.size-of") return known(i64);
            if (eye && source.resolution.type.rank!=2) return invalid("EyeLike needs a matrix.");
            if (fill && !fullTypeEqual(source.resolution.type,TypeRef::array(i64,1))) return invalid("Expected an I64 shape vector.");
            std::string leaf=fill?"f32":castLeaf(source.resolution.type);
            const auto sample=fill?"value":"prototype";
            if (connected(sample)) {
                const auto type=input(sample);
                if (!type.resolution.accepted()) return type;
                if (type.resolution.type.rank!=0 || !creationNumeric(type.resolution.type)) return invalid("Expected a numeric or Boolean scalar.");
                leaf=castLeaf(type.resolution.type);
            }
            if (leaf.empty() || leaf=="string") return invalid("Unsupported matrix element type.");
            return known(textResultType(leaf,fill?node.reshapeArrayDimensions:2));
        }
        if (const auto* spec=predicate::find(op->catalog)) {
            if (const auto type=spec->setting(port); !type.empty()) return known(TypeRef::primitive(std::string(type)));
            if (spec->operand(port)) return connected(port)?input(port):unresolved();
            if (port!="result" || !connected("data")) return unresolved();
            const auto data=input("data");
            if (!data.resolution.accepted()) return data;
            const auto& type=data.resolution.type;
            auto leaf=tensorTransportLeaf(type);
            if (spec->kind==predicate::Kind::Identity && leaf.empty()) {
                if (const auto element=sequenceLeaf(type)) leaf=element->canonical();
            }
            if (!spec->accepts(leaf)) return invalid("Unsupported element type for this operation.");
            if (spec->kind==predicate::Kind::Identity) return known(type);
            auto rank=type.rank;
            for (const auto id:{"other","condition"}) {
                if (!spec->operand(id)) continue;
                if (!connected(id)) return unresolved();
                const auto source=input(id);
                if (!source.resolution.accepted()) return source;
                if (tensorTransportLeaf(source.resolution.type)!=(std::string_view(id)=="condition"?"bool":leaf))
                    return invalid("Incompatible operand element type.");
                rank=(std::max)(rank,source.resolution.type.rank);
            }
            return known(textResultType(spec->booleanResult?"bool":leaf,rank));
        }
        if (const auto* spec=axisIndex::find(op->catalog)) {
            if (const auto t=spec->setting(port);!t.empty()) return known(TypeRef::primitive(std::string(t)));
            if (port=="data" || port==spec->second()) {
                if (connected(port)) return input(port);
                if (port==spec->second() && !spec->scan()) return known(TypeRef::array(TypeRef::primitive("i64"),1));
                return unresolved();
            }
            if (!spec->result(port) || !connected("data")) return unresolved();
            const auto data=input("data");
            if (!data.resolution.accepted()) return data;
            const auto& t=data.resolution.type;
            const auto leaf=axisDataLeaf(*spec,t);
            if (!spec->accepts(leaf,t.rank)) return invalid("Unsupported source for this axis operation.");
            const auto keep=connected("keepdims");
            const auto rank=spec->extreme() && keep?node.reshapeArrayDimensions:t.rank;
            if (!spec->resultRank(t.rank,rank,keep)) return invalid("Invalid rank for the selected axis reduction.");
            return known(textResultType(std::string(spec->resultLeaf(port,leaf)),rank));
        }
        if (const auto* spec=composedTensor::find(op->catalog)) {
            const auto parameter=spec->parameter(port);
            if (parameter=="array<i64>") return known(TypeRef::array(TypeRef::primitive("i64"),1));
            if (!parameter.empty()) return known(TypeRef::primitive(std::string(parameter)));
            if ((port!="data" && port!="result") || !connected("data")) return unresolved();
            const auto data=input("data");
            if (data.resolution.accepted() && !spec->accepts(castLeaf(data.resolution.type)))
                return invalid("Expected a floating-point tensor.");
            return data;
        }
        if (const auto* spec=normalizeActivation::find(op->catalog)) {
            const auto param=spec->setting(port);
            if (!param.empty()) return known(TypeRef::primitive(std::string(param)));
            if (spec->operand(port) && connected(port)) return input(port);
            if (!spec->result(port) || !connected("data")) return unresolved();
            const auto data=input("data");
            if (!data.resolution.accepted()) return data;
            const auto rank=data.resolution.type.rank;
            if (!spec->accepts(castLeaf(data.resolution.type)) || !spec->rank("data",rank,rank))
                return invalid("Unsupported floating-point tensor type or rank.");
            if (spec->statistics(port)) {
                if (connected("stash_type") && !formatLiteral)
                    return invalid("Wire a constant stash type when using LayerNormalization statistics.");
                const auto code=formatLiteral.value_or("1");
                if (code!="1" && code!="16") return invalid("LayerNormalization statistics require FLOAT or BFLOAT16 stash.");
                return known(textResultType(std::string(spec->stash(code=="16" ? 16 : 1)),rank));
            }
            if (spec->kind==normalizeActivation::Kind::RMSNormalization) {
                if (!connected("scale")) return unresolved();
                auto scale=input("scale");
                if (!scale.resolution.accepted()) return scale;
                const auto leaf=castLeaf(scale.resolution.type);
                if (!spec->accepts(leaf) || !spec->rank("scale",rank,scale.resolution.type.rank))
                    return invalid("RMSNormalization scale requires a compatible floating-point rank.");
                return known(textResultType(leaf,rank));
            }
            return data;
        }
        if (const auto* spec=lossRule::find(op->catalog)) {
            const auto param=spec->setting(port);
            if (!param.empty()) return known(TypeRef::primitive(std::string(param)));
            if (spec->operand(port)) return connected(port)?input(port):unresolved();
            if (!spec->result(port) || !connected("data")) return unresolved();
            const auto source=input("data");
            if (!source.resolution.accepted()) return source;
            const auto& t=source.resolution.type;
            const auto leaf=castLeaf(t);
            if (!spec->valid("data",leaf,t.rank,leaf,t.rank)) return invalid("Expected floating-point class scores of rank two or higher.");
            if (port=="log_prob") return source;
            if (connected("reduction") && !formatLiteral) return invalid("Choose the result rank with a constant reduction mode.");
            const auto reduction=formatLiteral.value_or("mean");
            if (reduction!="none" && reduction!="mean" && reduction!="sum") return invalid("Unknown loss reduction.");
            return known(textResultType(leaf,reduction=="none" ? t.rank-1 : 0));
        }
        if (const auto* spec=indexedRule::find(op->catalog)) {
            const auto param=spec->setting(port);
            if (!param.empty()) return known(TypeRef::primitive(std::string(param)));
            if (spec->operand(port)) return connected(port)?input(port):unresolved();
            if (port!="result" || !connected("data") || !connected("indices")) return unresolved();
            const auto data=input("data"),indices=input("indices");
            if (!data.resolution.accepted()) return data;
            if (!indices.resolution.accepted()) return indices;
            const auto& d=data.resolution.type;const auto& ix=indices.resolution.type;
            auto leaf=tensorTransportLeaf(d);
            if (!spec->valid("data",leaf,d.rank,ix.rank,leaf,d.rank) ||
                !spec->valid("indices",leaf,d.rank,ix.rank,tensorTransportLeaf(ix),ix.rank))
                return invalid("Expected typed data and compatible integer indices.");
            unsigned rank=spec->scatter()?d.rank:spec->tuples()?node.reshapeArrayDimensions:ix.rank;
            if (!spec->valid("result",leaf,d.rank,ix.rank,leaf,rank))
                return invalid("GatherND requires a compatible result rank for its index tuples.");
            return known(textResultType(leaf,rank));
        }
        if (const auto *spec = selectionRule::find(op->catalog)) {
            const auto *portSpec = spec->find(port);
            if (!portSpec) return unresolved();
            if (portSpec->type != "T:any") return known(parseType(portSpec->type).type);
            if (!portSpec->output) {
                if (!connected(port)) return unresolved();
                auto source = input(port);
                if (!source.resolution.accepted()) return source;
                const auto &type = source.resolution.type;
                if (!selectionRule::accepts(spec->kind, port, {tensorTransportLeaf(type), static_cast<unsigned>(type.rank)}))
                    return invalid("Incompatible selection input type or rank.");
                return source;
            }
            selectionRule::Types args;
            for (const auto &slot : spec->ports) {
                if (slot.output) continue;
                if (!connected(slot.id)) {
                    if (slot.required) return unresolved();
                    continue;
                }
                const auto source = input(slot.id);
                if (!source.resolution.accepted()) return source;
                const auto &type = source.resolution.type;
                if (slot.type != "T:any" && type.canonical() != slot.type)
                    return invalid("Incompatible selection setting type.");
                args.emplace(slot.id, selectionRule::Operand{tensorTransportLeaf(type), static_cast<unsigned>(type.rank)});
            }
            if (spec->kind == selectionRule::Kind::mlFeatureVectorizer) {
                const auto count = arrayPaletteCount(node.type, node.arrayFunctionTerminals);
                for (unsigned index = 1; index < count; ++index) {
                    const auto id = selectionRule::featureInputId(index);
                    if (!connected(id)) return unresolved();
                    const auto source = input(id);
                    if (!source.resolution.accepted()) return source;
                    const auto &type = source.resolution.type;
                    args.emplace(id, selectionRule::Operand{tensorTransportLeaf(type), static_cast<unsigned>(type.rank)});
                }
            }
            const auto result = selectionRule::infer(*spec, args, port, node.reshapeArrayDimensions);
            if (!result) return invalid("Incompatible selection operands or rank.");
            return known(textResultType(result->leaf, result->rank));
        }
        if (const auto *spec = geometryRule::find(op->catalog)) {
            const auto *portSpec = spec->find(port);
            if (!portSpec) return unresolved();
            
            if (portSpec->type == "array<i64>") return known(textResultType("i64", 1));
            if (portSpec->type == "array<f32>") return known(textResultType("f32", 1));
            if (portSpec->type != "T:any") return known(TypeRef::primitive(std::string(portSpec->type)));
            if (!portSpec->output) {
                if (!connected(port)) return unresolved();
                auto source = input(port);
                if (!source.resolution.accepted()) return source;
                const auto &type = source.resolution.type;
                if (!geometryRule::accepts(spec->kind, port, {tensorTransportLeaf(type), static_cast<unsigned>(type.rank)}))
                    return invalid("Incompatible geometry input type or rank.");
                return source;
            }
            geometryRule::Types args;
            for (const auto &slot : spec->ports) {
                if (slot.output) continue;
                if (!connected(slot.id)) {
                    if (slot.required) return unresolved();
                    continue;
                }
                const auto source = input(slot.id);
                if (!source.resolution.accepted()) return source;
                const auto &type = source.resolution.type;
                if (slot.type != "T:any" && type.canonical() != slot.type)
                    return invalid("Incompatible geometry setting type.");
                args.emplace(slot.id, geometryRule::Operand{tensorTransportLeaf(type), static_cast<unsigned>(type.rank)});
            }
            if (spec->kind == geometryRule::Kind::einsum) {
                for (const auto &id : wiredInputs) {
                    const auto ordinal = geometryRule::einsumOperand(id);
                    if (!ordinal || *ordinal == 1) continue;
                    const auto source = input(id);
                    if (!source.resolution.accepted()) return source;
                    const auto &type = source.resolution.type;
                    args.emplace(id, geometryRule::Operand{tensorTransportLeaf(type), static_cast<unsigned>(type.rank)});
                }
            }
            const auto result = geometryRule::infer(*spec, args);
            if (!result) return invalid("Incompatible geometry operands or rank.");
            auto rank = result->rank;
            if (spec->kind == geometryRule::Kind::einsum) rank = node.reshapeArrayDimensions;
            if (spec->kind == geometryRule::Kind::affineGrid || spec->kind == geometryRule::Kind::col2im) {
                rank = node.reshapeArrayDimensions >= 3 ? node.reshapeArrayDimensions : 4;
                if (!geometryRule::validResult(*spec, args, {result->leaf, rank}))
                    return invalid("Invalid declared result rank for tensor geometry.");
            }
            return known(textResultType(result->leaf, rank));
        }
        if (const auto *spec = spectralRule::find(op->catalog)) {
            const auto *descriptor = spec->find(port);
            if (!descriptor) return unresolved();
            if (descriptor->type != "T:any") return known(TypeRef::primitive(std::string(descriptor->type)));
            if (!descriptor->output) {
                if (!connected(port)) return unresolved();
                auto source = input(port);
                if (!source.resolution.accepted()) return source;
                const auto &type = source.resolution.type;
                if (!spectralRule::accepts(spec->kind, port, {castLeaf(type), static_cast<unsigned>(type.rank)}))
                    return invalid("Incompatible spectral input type or rank.");
                return source;
            }
            spectralRule::Types args;
            for (const auto &slot : spec->ports) {
                if (slot.output || slot.type != "T:any") continue;
                if (!connected(slot.id)) {
                    if (slot.required) return unresolved();
                    continue;
                }
                const auto source = input(slot.id);
                if (!source.resolution.accepted()) return source;
                const auto &type = source.resolution.type;
                args.emplace(slot.id, spectralRule::Operand{castLeaf(type), static_cast<unsigned>(type.rank)});
            }
            const auto result = spectralRule::infer(*spec, args);
            if (!result) return invalid("Incompatible spectral operands or rank.");
            return known(textResultType(result->leaf, result->rank));
        }
        if (const auto *spec = resamplingRule::find(op->catalog)) {
            const auto *p = spec->find(port);
            if (!p) return unresolved();
            if (p->type == "array<i64>") return known(textResultType("i64", 1));
            if (p->type == "array<f32>") return known(textResultType("f32", 1));
            if (p->type != "T:any") return known(TypeRef::primitive(std::string(p->type)));
            if (!p->output) {
                if (!connected(port)) return unresolved();
                const auto resolved = input(port);
                if (p->id == "roi" && resolved.resolution.accepted()) {
                    const auto &type = resolved.resolution.type;
                    if (!resamplingRule::validRoi(castLeaf(type), static_cast<unsigned>(type.rank)))
                        return invalid("Resize ROI requires a rank-one FLOAT16, FLOAT, or DOUBLE tensor.");
                }
                return resolved;
            }
            resamplingRule::Types args;
            for (const auto &slot : spec->ports) {
                if (slot.output || slot.type != "T:any") continue;
                if (!connected(slot.id)) {
                    if (slot.required) return unresolved();
                    continue;
                }
                const auto source = input(slot.id);
                if (!source.resolution.accepted()) return source;
                const auto &type = source.resolution.type;
                args.emplace(slot.id, resamplingRule::Operand{tensorTransportLeaf(type), static_cast<unsigned>(type.rank)});
            }
            const auto type = resamplingRule::infer(*spec, args);
            if (!type) return invalid("Incompatible resampling tensor types or ranks.");
            return known(textResultType(type->leaf, type->rank));
        }
        if (op->catalog == attentionRule::catalog) {
            const auto *p = attentionRule::find(port);
            if (!p) return unresolved();
            if (p->type == "array<i64>") return known(textResultType("i64", 1));
            if (p->type != "T:any") return known(TypeRef::primitive(std::string(p->type)));
            if (!p->output) return connected(port) ? input(port) : unresolved();
            attentionRule::Types args;
            for (const auto &slot : attentionRule::ports) {
                if (slot.output || slot.type != "T:any") continue;
                if (!connected(slot.id)) {
                    if (slot.required) return unresolved();
                    continue;
                }
                const auto source = input(slot.id);
                if (!source.resolution.accepted()) return source;
                const auto &type = source.resolution.type;
                args.emplace(slot.id, attentionRule::Operand{castLeaf(type), static_cast<unsigned>(type.rank)});
            }
            const auto type = attentionRule::infer(port, args);
            if (!type) return invalid("Incompatible Attention tensor types or ranks.");
            return known(textResultType(type->leaf, type->rank));
        }
        if (const auto *spec=quantRule::find(op->catalog)) {
            const auto *p=spec->find(port);
            if(!p) return unresolved();
            if(p->type=="array<i64>") return known(textResultType("i64",1));
            if(p->type!="T:any") return known(TypeRef::primitive(std::string(p->type)));
            if(!p->output) return connected(port)?input(port):unresolved();
            quantRule::Types args;
            for(const auto &slot:spec->ports) {
                if(slot.output || slot.type!="T:any") continue;
                if(!connected(slot.id)) {
                    if(slot.required) return unresolved();
                    continue;
                }
                auto source=input(slot.id);
                if(!source.resolution.accepted()) return source;
                const auto &t=source.resolution.type;
                args.emplace(slot.id,quantRule::Operand{castLeaf(t),static_cast<unsigned>(t.rank)});
            }
            auto type=spec->infer(port,args);
            if(!type) return invalid("Incompatible quantization types or ranks.");
            return known(textResultType(type->leaf,type->rank));
        }
        if (tensorMatrixProduct(op->catalog)) {
            if (port=="alpha" || port=="beta") return known(TypeRef::primitive("f64"));
            if (port=="trans_a" || port=="trans_b") return known(TypeRef::primitive("i64"));
            if (port=="data" || port=="other" || port=="bias") return connected(port)?input(port):unresolved();
            if (port!="result" || !connected("data") || !connected("other")) return unresolved();
            auto left=input("data"),right=input("other");
            if (!left.resolution.accepted()) return left;
            if (!right.resolution.accepted()) return right;
            const auto &a=left.resolution.type;const auto &b=right.resolution.type;
            auto leaf=tensorShapeResultType(a,0),rhs=tensorShapeResultType(b,0);
            if (!a.rank || !b.rank || !leaf || !rhs || !fullTypeEqual(*leaf,*rhs) || !tensorMathLeaf(op->catalog,leaf->name) ||
                (op->catalog=="array.tensor.gemm" && b.rank!=2)) return invalid("Matrix ranks or element types are incompatible.");
            const auto out=tensorShapeResultType(a,tensorProductRank(a.rank,b.rank));
            return out?known(*out):invalid("Invalid matrix result rank.");
        }
        if (port=="axes") return known(TypeRef::array(TypeRef::primitive("i64"),1));
        if (port=="keepdims" || port=="noop_with_empty_axes") return known(TypeRef::primitive("i64"));
        if (port=="alpha" || port=="gamma") return known(TypeRef::primitive("f64"));
        if (!connected("data")) return unresolved();
        auto data=input("data");
        if (!data.resolution.accepted()) return data;
        auto leaf=tensorShapeResultType(data.resolution.type,0);
        if (!leaf || !tensorMathLeaf(op->catalog,leaf->name)) return invalid("Unsupported tensor math data type.");
        if (port=="data") return data;
        if (port=="min" || port=="max") return known(*leaf);
        if (port=="other" || port.starts_with("data_")) return connected(port)?input(port):unresolved();
        if (port!="result") return unresolved();
        auto rank=static_cast<unsigned>(data.resolution.type.rank);
        if (op->reduction && connected("keepdims")) rank=node.reshapeArrayDimensions;
        else for (const auto &k:wiredInputs) {
            if (k!="other" && !k.starts_with("data_")) continue;
            const auto rhs=input(k);
            if (!rhs.resolution.accepted()) return rhs;
            rank=(std::max)(rank,static_cast<unsigned>(rhs.resolution.type.rank));
        }
        auto type=tensorShapeResultType(data.resolution.type,rank);
        return type?known(*type):invalid("Unsupported tensor result rank.");
    }
    if (const auto *v=tensorView(definition.catalogId)) {
        const auto connected=[&](std::string_view k){return std::find(wiredInputs.begin(),wiredInputs.end(),k)!=wiredInputs.end();};
        if (port=="axis" || port=="parts" || port=="smaller_last") return known(TypeRef::primitive("i64"));
        if (port=="shape" || port=="axes" || port=="perm" || port=="sizes") return known(TypeRef::array(TypeRef::primitive("i64"),1));
        if (port=="indices") return connected(port)?input(port):unresolved();
        if (!connected("data")) return unresolved();
        auto data=input("data");
        if (!data.resolution.accepted()) return data;
        if (port=="data" || port.starts_with("data_")) return data;
        if (port!="result" && !port.starts_with("result_")) return unresolved();
        const auto rank=data.resolution.type.rank;
        if (v->catalog=="array.tensor.transpose") {
            if (tensorTransportLeaf(data.resolution.type).empty()) return invalid("Unsupported tensor element type.");
            return data;
        }
        unsigned resultRank=rank;
        if (v->catalog=="array.tensor.flatten") resultRank=2;
        else if (v->catalog=="array.tensor.gather") {
            if (!connected("indices") || !rank) return unresolved();
            const auto idx=input("indices");if (!idx.resolution.accepted()) return idx;
            resultRank=rank-1+idx.resolution.type.rank;
        } else if (v->catalog=="array.tensor.squeeze" || v->catalog=="array.tensor.expand") resultRank=node.reshapeArrayDimensions;
        const auto type=tensorViewResultType(data.resolution.type,resultRank);
        if (!type) return invalid("Unsupported tensor leaf or result rank.");
        return known(*type);
    }
    if (axisNormalization(definition.catalogId)) {
        if (port=="axis" || port=="flatten_tail") return known(TypeRef::primitive("i64"));
        if ((port=="data" || port=="result") && std::find(wiredInputs.begin(),wiredInputs.end(),"data")!=wiredInputs.end())
            return input("data");
        return unresolved();
    }
    if (const auto *op=tensorPadBatch(definition.catalogId)) {
        const auto wired=[&](std::string_view k){return std::find(wiredInputs.begin(),wiredInputs.end(),k)!=wiredInputs.end();};
        if (port=="mode" || port=="training" || port=="spatial") return known(TypeRef::primitive("i64"));
        if (port=="epsilon" || port=="momentum") return known(TypeRef::primitive("f64"));
        if (port=="pads") return known(TypeRef::array(TypeRef::primitive("i64"),1));
        if (wired(port)) return input(port);
        if (!wired("data")) return unresolved();
        auto x=input("data");
        if (!x.resolution.accepted()) return x;
        if (port=="fill") {
            const auto leaf = tensorTransportLeaf(x.resolution.type);
            return leaf.empty() ? unresolved() : known(textResultType(leaf, 0));
        }
        if (port=="axes") return known(TypeRef::array(TypeRef::primitive("i64"),1));
        if (port=="result") {
            for (const auto k:{"pads","scale","bias","mean","variance"}) {
                if (!padBatchRequired(*op,k)) continue;
                if (!wired(k)) {x.complete=false;continue;}
                auto v=input(k);if (!v.resolution.accepted()) return v;x.complete &= v.complete;
            }
            return x;
        }
        const auto key=(port=="running_mean" || port=="saved_mean")?"mean":(port=="running_variance" || port=="saved_variance")?"variance":"";
        if (*key && wired(key)) return input(key);
        return unresolved();
    }
    if (const auto *op=elementwiseDefinition(definition.catalogId)) {
        const auto connected=[&](std::string_view id){return std::find(wiredInputs.begin(),wiredInputs.end(),id)!=wiredInputs.end();};
        if (port=="slope" && op->parameter && connected("slope")) return input("slope");
        if (!connected("data") || (port!="data" && port!="result")) return unresolved();
        auto x=input("data");
        if (!x.resolution.accepted()) return x;
        if (!elementwiseType(*op,x.resolution.type)) return invalid("Expected a supported dense floating-point value.");
        if (port=="result" && op->parameter) {
            if (!connected("slope")) { x.complete=false; return x; }
            const auto slope=input("slope");
            if (!slope.resolution.accepted()) return slope;
            if (!elementwiseParameter(*op,x.resolution.type,slope.resolution.type))
                return invalid("Invalid parameter type or rank for the elementwise data.");
            x.complete &= slope.complete;
        }
        return x;
    }
    if (const auto *pool=tensorPool(definition.catalogId)) {
        const auto connected=[&](std::string_view id){return std::find(wiredInputs.begin(),wiredInputs.end(),id)!=wiredInputs.end();};
        if (pool->lp && port=="p" && connected(port)) {
            auto operand=input(port);
            if (!operand.resolution.accepted()) return operand;
            const auto type=tensorPoolPort(*pool,port,TypeRef{},operand.resolution.type);
            return type && fullTypeEqual(*type,operand.resolution.type)
                ? operand : invalid("Lp pooling needs an I64 or F64 order.");
        }
        if (auto fixed=tensorPoolPort(*pool,port,TypeRef{})) return known(*fixed);
        if (!connected("data")) return unresolved();
        auto sample=input("data");
        if (!sample.resolution.accepted()) return sample;
        const auto expected=tensorPoolPort(*pool,port,sample.resolution.type);
        if (!expected) return invalid("Unsupported pooling connector, element type or rank.");
        auto answer=known(*expected);
        if (port=="result" || port=="indices") {
            answer.complete=pool->global || connected("kernel_shape");
            for (const auto &id:wiredInputs) {
                auto operand=input(id);
                if (!operand.resolution.accepted()) return operand;
                const auto type=tensorPoolPort(*pool,id,sample.resolution.type,operand.resolution.type);
                if (!type || !fullTypeEqual(*type,operand.resolution.type)) return invalid("Invalid pooling geometry type.");
                answer.complete &= operand.complete;
            }
        }
        return answer;
    }
    if (isTensorConv(definition.catalogId)) {
        const auto connected=[&](std::string_view id){return std::find(wiredInputs.begin(),wiredInputs.end(),id)!=wiredInputs.end();};
        if (auto fixed=tensorConvPortType(port,TypeRef{})) return known(*fixed);
        if (!connected("data") && !connected("weights")) return unresolved();
        auto sample=input(connected("data")?"data":"weights");
        if (!sample.resolution.accepted()) return sample;
        const auto expected=tensorConvPortType(port,sample.resolution.type);
        if (!expected) return invalid("Convolution requires supported dense floating-point tensors with matching rank.");
        auto answer=known(*expected);
        if (port!="result") return answer;
        answer.complete=connected("data") && connected("weights");
        for (const auto &id:wiredInputs) {
            auto operand=input(id);
            if (!operand.resolution.accepted()) return operand;
            const auto type=tensorConvPortType(id,sample.resolution.type);
            if (!type || !fullTypeEqual(*type,operand.resolution.type)) return invalid("Incompatible convolution input.");
            answer.complete &= operand.complete;
        }
        return answer;
    }
    if (const auto *shape = tensorShapeIdentity(definition.catalogId)) {
        const auto connected = [&](std::string_view id) {
            return std::find(wiredInputs.begin(),wiredInputs.end(),id) != wiredInputs.end();
        };
        const auto vector = TypeRef::array(TypeRef::primitive("i64"),1);
        if (port == shape->parameter) return known(vector);
        if (!connected("data")) return unresolved();
        auto data = input("data");
        if (!data.resolution.accepted()) return data;
        const auto type = tensorViewResultType(data.resolution.type,node.reshapeArrayDimensions);
        if (!type) return invalid("Unsupported tensor leaf or result rank.");
        if (port=="data") return data;
        if (port!="result") return unresolved();
        auto result = known(*type);
        result.complete=false;
        if (connected(shape->parameter)) {
            const auto param=input(shape->parameter);
            if (!param.resolution.accepted()) return param;
            if (!fullTypeEqual(param.resolution.type,vector)) return invalid("Shape and axes require a vector of I64.");
            result.complete=data.complete && param.complete;
        }
        return result;
    }
    if (!tensorBinaryIdentity(definition.catalogId).empty()) {
        const auto wired = [&](std::string_view id) {
            return std::find(wiredInputs.begin(),wiredInputs.end(),id) != wiredInputs.end();
        };
        const bool hasA = wired("a"), hasB = wired("b");
        if (!hasA && !hasB) return unresolved();
        const auto a = hasA ? input("a") : input("b");
        const auto b = hasB ? input("b") : a;
        if (!a.resolution.accepted()) return a;
        if (!b.resolution.accepted()) return b;
        const auto type = tensorBinaryResultType(a.resolution.type,b.resolution.type);
        if (!type) return invalid("Tensor arithmetic requires two plain numeric operands of the same supported type.");
        if (port == "a" && hasA) return a;
        if (port == "b" && hasB) return b;
        if (port != "result") return unresolved();
        auto value = known(*type);
        value.complete = hasA && hasB && a.complete && b.complete;
        return value;
    }
    if (hasSharedPolymorphicResolution(definition.catalogId))
        return resolveSharedPolymorphicFunction({node.comparisonAggregates},definition,port,input,wiredInputs);
    std::string_view id = definition.catalogId;
    // These are the same NI primitives exposed from two different palettes.
    if(id=="path.to_string") id="string.conversion.path_to_string";
    if(id=="path.from_string") id="string.conversion.string_to_path";
    if(id=="path.empty_string_or_path") id="string.empty_string_or_path";
    if(id=="string.conversion.spreadsheet_string_to_array") id="array.conversion.spreadsheet_string_to_array";
    if(id=="string.conversion.array_to_spreadsheet_string") id="array.conversion.array_to_spreadsheet_string";
    const auto wired = [&](std::string_view name) {
        return std::find(wiredInputs.begin(), wiredInputs.end(), name) != wiredInputs.end();
    };
    if(id=="variant.get_attribute") {
        if(!wired("name")&&wired("default_value"))
            return invalid("Wire name when requesting a typed default from Get Variant Attribute.");
        if(port=="found")return known(wired("name")?TypeRef::primitive("bool"):TypeRef::array(TypeRef::primitive("string")));
        if(port=="value")return !wired("name")?known(TypeRef::array(TypeRef::primitive("variant"))):
            wired("default_value")?input("default_value"):known(TypeRef::primitive("variant"));
        if(port=="default_value")return wired("default_value")?input(port):known(TypeRef::primitive("variant"));
        if(const auto *declared=findFunctionBindingPort(definition,port)) {
            if(declared->direction==FunctionPortDirection::Input&&wired(port))return input(port);
            const auto type=parseType(declared->defaultValueType);
            if(type.valid())return known(type.type);
        }
        return invalid("Unknown Get Variant Attribute connector.");
    }
    // Validate all connected inputs, including auxiliary indices, even when an
    // output's type depends on only one of them. Missing required values are a
    // readiness concern, not a reason to invent a different output type.
    const auto arrayPort = parseArrayEditPort(port);
    const bool arrayNavigationPort = arrayEditKind(id) != ArrayEditKind::None && arrayPort &&
        (arrayPort->kind == ArrayEditPortKind::Array || arrayPort->kind == ArrayEditPortKind::Index ||
         arrayPort->kind == ArrayEditPortKind::Length);
    for (const auto &name : wiredInputs) {
        if (arrayNavigationPort && name != "array" && name != port) continue;
        // Bundle's schema rail and output are independent of replacement
        // validity. Each replacement is validated at its own input below.
        if (isClusterBundleFunction(id) && name != "cluster" && name != port) continue;
        auto value = input(name);
        if (value.resolution.status == ResolutionStatus::Incompatible) return value;
    }
    const auto *declared = findFunctionBindingPort(definition, port);
    if (!declared && functionBindingInputPortOrdinal(definition, port)) {
        for (const auto &candidate : definition.ports)
            if (candidate.direction == FunctionPortDirection::Input) { declared = &candidate; break; }
    }
    if (!declared) return invalid("Unknown function port.");
    if (id == "numeric.conversion.coerce_to_type") {
        if (!wired("type")) return port == "data_in" && wired(port) ? input(port) : unresolved();
        auto model = input("type");
        if (!model.resolution.accepted()) return model;
        const auto &receiver = model.resolution.type;
        if ((!runtime::studio_numeric::supportedPhysicalType(receiver.name) && receiver.name != "f80") ||
            !fullTypeEqual(receiver, TypeRef::primitive(receiver.name)))
            return invalid("Coerce To Type requires a plain integer or floating-point type model.");
        if (port == "type") return model;
        if (!wired("data_in")) { model.complete = false; return model; }
        const auto value = input("data_in");
        if (!value.resolution.accepted()) return value;
        if (!fullTypeEqual(value.resolution.type, receiver) &&
            (receiver.name == "f80" || value.resolution.type.name == "f80" ||
             !canonicalNumericScalarCoercionSupported(value.resolution.type, receiver)))
            return invalid("Coerce To Type requires a numeric value convertible to its type model.");
        model.complete = model.complete && value.complete;
        if (port == "data_in")
            model.resolution = connect(value.resolution.type, receiver, ConnectionPolicy::NumericImplicit);
        return model;
    }
    if (isQuotientRemainderNodeType(id) && !node.valueType.empty()) {
        if (!isQuotientRemainderRepresentation(node.valueType))
            return invalid("The fixed Quotient & Remainder representation must be I32 or U32.");
        const auto receiver=TypeRef::primitive(node.valueType);
        auto value=known(receiver);
        for (const auto name:{"x","y"}) {
            if (!wired(name)) { value.complete=false; continue; }
            const auto actual=input(name);
            if (!actual.resolution.accepted()) return actual;
            if (fullTypeEqual(actual.resolution.type,receiver)) {
                value.complete=value.complete&&actual.complete;
                continue;
            }
            if (!canonicalNumericScalarCoercionSupported(actual.resolution.type,receiver))
                return invalid("Fixed Quotient & Remainder requires scalar numeric operands.");
            if (port==name) value.resolution=connect(actual.resolution.type,receiver,ConnectionPolicy::NumericImplicit);
            value.complete=value.complete&&actual.complete;
        }
        return value;
    }
    if ((id.starts_with("numeric.") || id=="boolean.number_to_array" || id=="boolean.to_integer") &&
        wiredInputs.empty() && !isBooleanArrayToNumber(id)) {
        // Match the palette's declared authoring type across Numeric/Boolean
        // aliases, including Boolean To Integer and Number To Boolean Array.
        // Keep arrays, complex numbers and fixed conversion ports as declared.
        // Never use this hint to replace evidence from a connected operand.
        auto hint = known(parseType(declared->defaultValueType).type);
        hint.complete = std::none_of(definition.ports.begin(), definition.ports.end(), [](const auto &p) {
            return p.direction == FunctionPortDirection::Input && p.requirement == FunctionPortRequirement::Required;
        });
        return hint;
    }
    const auto result = [&](const BindingResult &source, TypeRef type) {
        auto value = known(std::move(type));
        value.complete = source.complete;
        return value;
    };
#include "ArrayPalettePolymorphism.inc"
#include "ClusterFunctionPolymorphism.inc"
#include "BinarySerializationPolymorphism.inc"
#include "StringPalettePolymorphism.inc"
#include "ErrorPalettePolymorphism.inc"
#include "NumericPalettePolymorphism.inc"
    if (id == "timestamp.to_timestamp") {
        auto value = input("number");
        if (!value.resolution.accepted()) return value;
        const auto converted = mapLeaves(value.resolution.type, [](const TypeRef &leaf) {
            return realNumber(leaf) ? TypeRef::primitive("timestamp") : TypeRef{};
        });
        if (!converted.known()) return invalid("To Timestamp requires real numeric leaves.");
        return declared->direction == FunctionPortDirection::Input ? value : result(value, converted);
    }
    if (id == "timestamp.get_date_time_string" || id == "timestamp.to_date_time" ||
        id == "timestamp.format_date_time") {
        auto time = input("time_stamp");
        if (time.resolution.accepted() &&
            time.resolution.type != TypeRef::primitive("timestamp") &&
            !realNumber(time.resolution.type))
            return invalid("Date/time functions require a scalar Timestamp or real number.");
        if (time.resolution.status == ResolutionStatus::Incompatible) return time;
        return declared->direction == FunctionPortDirection::Input
            ? input(port) : known(parseType(declared->defaultValueType).type);
    }
    if(id=="path.get_system_directory") {
        if(declared->direction==FunctionPortDirection::Output) return known(TypeRef::primitive("path"));
        auto value=input(port);
        return port=="directory_type" && value.resolution.accepted()?result(value,TypeRef::primitive("i32")):value;
    }
    if(id=="path.compose" || id=="path.replace_file_extension") {
        const auto source=id=="path.compose"?"name_or_relative_path":"value";
        if((declared->direction==FunctionPortDirection::Input && port!=source) || port=="previous_extension")
            return declared->direction==FunctionPortDirection::Input?input(port):known(TypeRef::primitive("string"));
        auto value=input(source);
        if(!value.resolution.accepted()) return value;
        if(value.resolution.type.kind!=TypeKind::Primitive || !named(value.resolution.type.name,{"path","string"}))
            return invalid("This Path overload requires a scalar Path or String, not an array or cluster.");
        return declared->direction==FunctionPortDirection::Input || id=="path.replace_file_extension"?
            value:result(value,TypeRef::primitive("path"));
    }
    if (id == "array.reshape") {
        const unsigned count = reshapeArrayDimensionCount(node);
        const auto dimension = reshapeArrayDimensionIndex(port);
        if (port != "array" && port != "result" && (!dimension || *dimension >= count))
            return invalid("Reshape Array terminal does not exist for this output rank.");
        for (const auto &name : wiredInputs) {
            if (name == "array") continue;
            const auto index = reshapeArrayDimensionIndex(name);
            if (!index || *index >= count) return invalid("A Reshape Array wire references a removed size terminal.");
        }
        auto array = input("array");
        bool sizesComplete = true, requestedComplete = false;
        for (unsigned d=0; d<count; ++d) {
            auto size = input(reshapeArrayDimensionId(d));
            if (size.resolution.status == ResolutionStatus::Incompatible) return size;
            if (size.resolution.accepted() && !realNumber(size.resolution.type))
                return invalid("Reshape Array sizes require real numeric scalars, converted to I32.");
            const bool complete = wired(reshapeArrayDimensionId(d)) && size.complete && size.resolution.accepted();
            sizesComplete = sizesComplete && complete;
            if (dimension && *dimension == d) requestedComplete = complete;
        }
        if (dimension) {
            auto value = known(TypeRef::primitive("i32")); value.complete = requestedComplete; return value;
        }
        if (!array.resolution.accepted() || port == "array") return array;
        const auto &type = array.resolution.type;
        if (type.kind != TypeKind::Array || type.children.size() != 1)
            return invalid("Reshape Array requires an array input.");
        auto value = result(array, TypeRef::array(type.children.front(), count));
        value.complete = value.complete && sizesComplete;
        return value;
    }
    if (const auto kind = arrayEditKind(id); kind != ArrayEditKind::None) {
        const auto requested = parseArrayEditPort(port);
        const unsigned groups = arrayEditGroupCount(node);
        if (!requested || !arrayEditPortAllowed(kind, *requested, 16, groups))
            return invalid("Array operation terminal does not exist for this group count.");
        auto array = input("array");
        const auto &data = kind == ArrayEditKind::Subset ? indexArrayDataType(array.resolution.type) : array.resolution.type;
        if (array.resolution.accepted() && (data.kind != TypeKind::Array || data.children.size() != 1))
            return invalid("This operation requires an array input.");
        const auto rank = data.kind == TypeKind::Array ? static_cast<unsigned>(data.rank) : 16U;
        std::vector<unsigned> masks(groups, 0U);
        for (const auto &name : wiredInputs) {
            const auto p = parseArrayEditPort(name);
            if (!p || p->output() || !arrayEditPortAllowed(kind, *p, rank, groups))
                return invalid("An array operation wire references a removed dimension or group.");
            if (p->kind == ArrayEditPortKind::Index) masks[p->group] |= 1U << p->dimension;
        }
        if (!arrayEditPortAllowed(kind, *requested, rank, groups))
            return invalid("Array operation terminal does not exist for this rank.");
        if (kind == ArrayEditKind::Delete && std::popcount(masks[0]) > 1)
            return invalid("Delete From Array can select only one dimension at a time.");
        // A bad replacement must not poison the source/index terminals: users
        // can change the selected slice while its old value wire is broken.
        if (requested->kind == ArrayEditPortKind::Index || requested->kind == ArrayEditPortKind::Length)
            return known(TypeRef::primitive("i32"));
        if (requested->kind == ArrayEditPortKind::Array) return array;
        if (!array.resolution.accepted()) {
            if (requested->kind == ArrayEditPortKind::Index || requested->kind == ArrayEditPortKind::Length)
                return known(TypeRef::primitive("i32"));
            return array;
        }
        const auto reducedType = [&](unsigned remaining) {
            return remaining ? TypeRef::array(data.children.front(), remaining) : data.children.front();
        };
        bool complete = array.complete;
        unsigned mask = 0U;
        TypeRef requestedValue;
        for (unsigned group = 0; group < groups; ++group) {
            if (masks[group]) mask = masks[group];
            const auto selected = mask ? static_cast<unsigned>(std::popcount(mask)) : 1U;
            const auto sliceRank = rank - (kind == ArrayEditKind::Replace ? selected : 1U);
            const auto expected = reducedType(kind == ArrayEditKind::Replace && !sliceRank ? rank : sliceRank);
            if (kind != ArrayEditKind::Replace && kind != ArrayEditKind::Insert) break;
            const auto name = arrayEditValueId(group);
            auto valueType = expected;
            complete = complete && wired(name);
            if (wired(name)) {
                auto value = input(name);
                if (!value.resolution.accepted()) return value;
                const auto &replacement = value.resolution.type;
                const auto replacementRank = replacement.kind == TypeKind::Array ? replacement.rank : 0U;
                const auto expectedRank = expected.kind == TypeKind::Array ? expected.rank : 0U;
                // An unwired origin selects dimension zero at index zero.
                // Partial origins retain exactly the unindexed dimensions;
                // a full origin accepts either one element or a full-rank block.
                const bool acceptedRank = kind == ArrayEditKind::Insert
                    ? replacementRank == rank - 1U || replacementRank == rank
                    : replacementRank == expectedRank || (selected == rank && replacementRank == 0);
                if (!acceptedRank)
                    return invalid("Replacement/insertion rank does not match the selected slice or full array block.");
                const auto &leaf = replacementRank ? replacement.children.front() : replacement;
                const auto compatible = connect(leaf, data.children.front(), ConnectionPolicy::NumericImplicit);
                if (!compatible.accepted()) return {compatible, false, {}};
                // The source Array owns the element schema. Keep the admitted
                // slice/block rank, but expose its receiver representation so
                // Source/FIR can derive the existing NumericImplicit conversion.
                valueType = replacement;
                if (replacementRank) valueType.children.front() = data.children.front();
                else valueType = data.children.front();
                complete = complete && value.complete;
            }
            if (group == requested->group) requestedValue = std::move(valueType);
        }
        switch (requested->kind) {
        case ArrayEditPortKind::Index: case ArrayEditPortKind::Length: return known(TypeRef::primitive("i32"));
        case ArrayEditPortKind::Array: return array;
        case ArrayEditPortKind::Value: return known(std::move(requestedValue));
        case ArrayEditPortKind::Deleted: return result(array, wired("length") ? data : reducedType(rank - 1));
        case ArrayEditPortKind::Result: {
            auto output = array; output.complete = complete; return output;
        }
        }
    }
    if (id == "string.concatenate") {
        for (const auto &name : wiredInputs) {
            auto value = input(name);
            if (!value.resolution.accepted()) return value;
            const auto &t = value.resolution.type;
            if (t != TypeRef::primitive("string") &&
                !(t.kind == TypeKind::Array && t.rank == 1 && t.children.front() == TypeRef::primitive("string")))
                return invalid("Concatenate Strings accepts a String or one-dimensional String array.");
        }
        return declared->direction == FunctionPortDirection::Input ? input(port) : known(TypeRef::primitive("string"));
    }
    if (named(id, {"boolean.to_integer", "numeric.conversion.boolean_to_integer"})) {
        auto value = input("value");
        if (!value.resolution.accepted()) return value;
        const auto output = isErrorCluster(value.resolution.type) ? TypeRef::primitive("i16") :
            mapLeaves(value.resolution.type, [](const TypeRef &t) {
                return t == TypeRef::primitive("bool") ? TypeRef::primitive("i16") : TypeRef{};
            });
        if (!output.known()) return invalid("Boolean To Integer requires Boolean leaves.");
        return declared->direction == FunctionPortDirection::Input ? value : result(value, output);
    }
    if (isBooleanArrayToNumber(id)) {
        auto value = input("value");
        if (value.resolution.accepted() && value.resolution.type != TypeRef::array(TypeRef::primitive("bool")))
            return invalid("Boolean Array To Number requires a one-dimensional Boolean array.");
        auto output = parseType(node.valueType).type;
        if (!output.integer() && output.name != "fxp") output = TypeRef::primitive("u32");
        auto resolved = known(declared->direction == FunctionPortDirection::Input
            ? TypeRef::array(TypeRef::primitive("bool")) : output);
        resolved.complete=value.complete && value.resolution.accepted();
        return resolved;
    }
    if (named(id, {"boolean.number_to_array", "numeric.conversion.number_to_boolean_array"})) {
        return declared->direction == FunctionPortDirection::Input ? input(port) :
            known(parseType(findFunctionBindingPort(definition, "result")->defaultValueType).type);
    }
    if (id.starts_with("numeric.") && !id.starts_with("numeric.conversion."))
        return resolveSharedPolymorphicFunction({},definition,port,input,wiredInputs);
    if (id.starts_with("numeric.conversion.") || id.starts_with("string.conversion.")) {
        if (named(id, {"string.conversion.scan_from_string", "string.conversion.scan_value", "string.conversion.unflatten_from_json", "string.conversion.spreadsheet_string_to_array"})) {
            const bool json = id.ends_with("unflatten_from_json"), spreadsheet = id.ends_with("spreadsheet_string_to_array");
            auto targetType = input(json ? "type" : spreadsheet ? "array_type" : "default_value");
            if (!targetType.resolution.accepted())
                return declared->direction == FunctionPortDirection::Input ? input(port) : targetType;
            const auto &t = targetType.resolution.type;
            if (spreadsheet && (t.kind != TypeKind::Array || !(t.children.front().numeric() || t.children.front().name == "string")))
                return invalid("Spreadsheet type must be a numeric or String array.");
            if (json && !mapLeaves(t, [](const TypeRef &leaf) -> TypeRef {
                    return named(leaf.name,{"bool","string"}) || (realNumber(leaf) && leaf.name != "fxp") ? leaf : TypeRef{};
                }).known()) return invalid("Unsupported JSON target schema.");
            if (!json && !spreadsheet && (t.kind == TypeKind::Array || t.kind == TypeKind::Cluster ||
                !(t.numeric() || t.kind == TypeKind::Enum || named(t.name,{"bool","string","path","timestamp"}))))
                return invalid("Scanning requires a supported scalar default type.");
            return declared->direction == FunctionPortDirection::Input ? input(port) : targetType;
        }
        auto value = input("value");
        if (!value.resolution.accepted()) return value;
        const auto *output = findFunctionBindingPort(definition, "result");
        if (!output) return invalid("Conversion has no result contract.");
        const auto target = parseType(output->defaultValueType).type;
        if (id == "numeric.conversion.to_cxt") {
            if (!fullTypeEqual(value.resolution.type, TypeRef::primitive("c64")))
                return invalid("To CXT requires an exact CDB scalar input.");
            return declared->direction == FunctionPortDirection::Input ? value : result(value, target);
        }
        if (id == "numeric.conversion.to_ext") {
            if (!fullTypeEqual(value.resolution.type, TypeRef::primitive("f64")))
                return invalid("To EXT requires an exact DBL scalar input.");
            return declared->direction == FunctionPortDirection::Input ? value : result(value, target);
        }
        if (id.ends_with("format_into_string") || id == "string.conversion.format_value") {
            const auto &t = value.resolution.type;
            const bool valid = t.numeric() || (id.ends_with("format_into_string") &&
                (t.kind == TypeKind::Enum || named(t.name, {"bool", "string", "path", "timestamp"})));
            if (!valid) return invalid("This formatting operation requires supported scalar values, not arrays or clusters.");
            return declared->direction == FunctionPortDirection::Input ? value : result(value, TypeRef::primitive("string"));
        }
        if (named(id, {"string.conversion.array_to_spreadsheet_string", "string.conversion.flatten_to_json"})) {
            const bool spreadsheet = id == "string.conversion.array_to_spreadsheet_string";
            if (spreadsheet && value.resolution.type.kind != TypeKind::Array)
                return invalid("Spreadsheet formatting requires an array.");
            const auto allowed = mapLeaves(value.resolution.type, [&](const TypeRef &t) -> TypeRef {
                if (t.name == "string" || (t.numeric() && !t.name.starts_with("c") && t.name != "fxp") ||
                    (!spreadsheet && t.name == "bool")) return t;
                return {};
            });
            if (!allowed.known() || (spreadsheet && value.resolution.type.children.front().kind == TypeKind::Cluster))
                return invalid("The input contains a type not supported by this text serialization.");
            return declared->direction == FunctionPortDirection::Input ? value : result(value, TypeRef::primitive("string"));
        }
        const bool toNumeric = id.starts_with("numeric.conversion.to_");
        const bool numberToString = id.find("number_to_") != std::string::npos && id.ends_with("_string");
        const bool stringToNumber = id.ends_with("_string_to_number");
        const auto converted = mapLeaves(value.resolution.type, [&](const TypeRef &leaf) -> TypeRef {
            if (toNumeric && (leaf.numeric() || leaf.kind == TypeKind::Enum ||
                    (named(id, {"numeric.conversion.to_dbl", "numeric.conversion.to_i64", "numeric.conversion.to_u32",
                        "numeric.conversion.to_u64"}) && leaf.name == "timestamp"))) {
                if (id == "numeric.conversion.to_fxp" && leaf.name.starts_with("c")) return {};
                return TypeRef(target);
            }
            if (numberToString && leaf.numeric()) return TypeRef::primitive("string");
            if (stringToNumber && leaf.name == "string") return TypeRef(target);
            if (id == "string.conversion.path_to_string" && leaf.name == "path") return TypeRef(target);
            if (id == "string.conversion.string_to_path" && leaf.name == "string") return TypeRef(target);
            return {};
        });
        if (!converted.known()) return invalid("This conversion does not accept the connected element type.");
        return declared->direction == FunctionPortDirection::Input ? input(port) : result(value, converted);
    }
    if (id == "array.initialize") {
        auto element = input("element");
        if (!element.resolution.accepted())
            return declared->direction == FunctionPortDirection::Input ? input(port) : element;
        if (element.resolution.type.kind == TypeKind::Array)
            return invalid("Initialize Array requires a scalar or cluster element, not a direct array element.");
        if (declared->direction == FunctionPortDirection::Input) return input(port);
        return result(element, TypeRef::array(element.resolution.type));
    }
    if (id == "array.build") {
        const auto count=buildArrayInputCount(node);
        const auto requested=buildArrayInputIndex(port);
        if(port!="result" && (!requested || *requested>=count))
            return invalid("Build Array terminal does not exist for this input count.");
        std::vector<bool> connected(count,false);
        for(const auto &name:wiredInputs) {
            const auto index=buildArrayInputIndex(name);
            if(!index || *index>=count) return invalid("A Build Array wire references a removed input.");
            connected[*index]=true;
        }
        std::vector<int> ranks(count,-1);
        std::vector<BindingResult> values(count);
        TypeResolution common;
        bool hasType=false, complete=true;
        for(unsigned i=0;i<count;++i) {
            complete=complete && connected[i];
            if(!connected[i]) continue;
            values[i]=input(buildArrayInputId(i));
            const auto &value=values[i];
            if(value.resolution.status==ResolutionStatus::Incompatible) return value;
            complete=complete && value.complete;
            if(!value.resolution.accepted()) { complete=false; continue; }
            const auto &t=value.resolution.type;
            ranks[i]=t.kind==TypeKind::Array ? static_cast<int>(t.rank):0;
            const auto &leaf=ranks[i] ? t.children.front():t;
            common=hasType ? commonType(common.type,leaf):TypeResolution{ResolutionStatus::Compatible,leaf,{},{}};
            if(!common.accepted()) return {common,false,{}};
            hasType=true;
        }
        if(!hasType) {
            // Authoring default only: an untouched Build Array proposes DBL
            // constants/controls. Never use this hint as connected type evidence
            // or hide a wired source whose type has not been resolved yet.
            if(!wiredInputs.empty()) return unresolved();
            auto hint=known(requested ? TypeRef::primitive("f64") :
                TypeRef::array(TypeRef::primitive("f64"),1));
            hint.complete=false;
            return hint;
        }
        const auto mode=buildArrayMode(node.buildArrayConcatenate,ranks);
        if(mode.invalidRanks) return invalid("Build Array operands may differ by at most one dimension.");
        if(mode.outputRank>16) return invalid("The resulting array exceeds the supported rank of 16. Concatenate equal-rank arrays to retain their rank.");
        if(requested) {
            // Unwired concatenate slots propose an element/slice; wired slots
            // retain their own rank while sharing the promoted element schema.
            const unsigned rank=ranks[*requested]>=0 ? static_cast<unsigned>(ranks[*requested]):
                mode.concatenate ? mode.outputRank-1:mode.maximumRank;
            auto requestedInput=known(rank ? TypeRef::array(common.type,rank):common.type);
            requestedInput.complete=connected[*requested] && values[*requested].complete;
            return requestedInput;
        }
        common.type=TypeRef::array(std::move(common.type),mode.outputRank);
        return {common,complete,{}};
    }
    if (id == "array.interleave_1d") {
        auto a = input("array_a"), b = input("array_b");
        if (a.resolution.status == ResolutionStatus::Incompatible) return a;
        if (b.resolution.status == ResolutionStatus::Incompatible) return b;
        if (!a.resolution.accepted() && !b.resolution.accepted()) return unresolved();
        const auto &left = a.resolution.accepted() ? a.resolution.type : b.resolution.type;
        const auto &right = b.resolution.accepted() ? b.resolution.type : left;
        const bool arrays = left.kind == TypeKind::Array && right.kind == TypeKind::Array;
        if (id == "array.interleave_1d" && (!arrays || left.rank != 1 || right.rank != 1))
            return invalid("Interleave 1D Arrays requires one-dimensional arrays.");
        const auto leftRank = left.kind == TypeKind::Array ? left.rank : 0U;
        const auto rightRank = right.kind == TypeKind::Array ? right.rank : 0U;
        if ((std::max)(leftRank, rightRank) - (std::min)(leftRank, rightRank) > 1U)
            return invalid("Build Array operands may differ by at most one dimension.");
        auto common = commonType(leftRank ? left.children.front() : left,
            rightRank ? right.children.front() : right);
        if (!common.accepted()) return {common, false, {}};
        const auto rank = id == "array.interleave_1d" ? 1U :
            leftRank == rightRank ? leftRank + 1U : (std::max)(leftRank, rightRank);
        if (rank > 16U) return invalid("The resulting array exceeds the supported rank of 16.");
        if (declared->direction == FunctionPortDirection::Input) return input(port);
        common.type = TypeRef::array(std::move(common.type), rank);
        return {common, a.complete && b.complete, {}};
    }
    if (id.starts_with("array.") && !id.starts_with("array.conversion.")) {
        auto array = input("array");
        if (!array.resolution.accepted())
            return declared->direction == FunctionPortDirection::Input ? input(port) : array;
        TypeRef type = array.resolution.type;
        // The documented waveform overload acts on Y. Array Subset keeps the
        // waveform envelope; Index/Size/Max & Min expose its data instead.
        if (type.kind == TypeKind::Cluster && named(id,
                {"array.index", "array.size", "array.max_min", "array.subset"})) {
            const auto field = std::find(type.fieldIds.begin(), type.fieldIds.end(), "Y");
            if (field != type.fieldIds.end() &&
                std::count_if(type.children.begin(), type.children.end(), [](const auto &child) {
                    return child.kind == TypeKind::Array;
                }) == 1)
            {
                auto data = type.children[static_cast<std::size_t>(field - type.fieldIds.begin())];
                type = std::move(data);
            }
        }
        if (type.kind != TypeKind::Array || type.children.size() != 1)
            return invalid("This array operation requires an array input.");
        if ((id.ends_with("_1d") || id == "array.decimate_1d") && type.rank != 1)
            return invalid("This operation requires a one-dimensional array.");
        if (id == "array.transpose_2d" && type.rank != 2)
            return invalid("Transpose 2D Array requires two dimensions.");
        if (named(id, {"array.interpolate_1d", "array.threshold_1d"})) {
            const auto &element = type.children.front();
            const bool point = element.kind == TypeKind::Cluster && element.children.size() == 2 &&
                std::all_of(element.children.begin(), element.children.end(), realNumber);
            if (!realNumber(element) && !point)
                return invalid("Interpolation requires real numbers or two-real-number point clusters.");
            return declared->direction == FunctionPortDirection::Input ? input(port) :
                result(array, TypeRef::primitive("f64"));
        }
        if (named(id, {"array.replace_subset", "array.insert", "array.search_1d"})) {
            const auto otherName = id == "array.search_1d" ? "value" : "subset";
            if (wired(otherName)) {
                auto other = input(otherName);
                if (!other.resolution.accepted()) return other;
                const auto &replacement = other.resolution.type;
                const auto expected = id == "array.search_1d" ? type.children.front()
                    : replacement.kind == TypeKind::Array && replacement.rank == type.rank ? type : dropDimension(type);
                const auto compatible = commonType(expected, replacement);
                if (!compatible.accepted()) return {compatible, false, {}};
            }
        }
        if (id == "array.index") {
            const auto requested = parseIndexArrayPort(port);
            const auto validPort = [&](const IndexArrayPort &p) {
                return p.output < indexArrayOutputCount(node) &&
                    (p.isOutput || p.dimension < type.rank);
            };
            if (port != "array" && (!requested || !validPort(*requested)))
                return invalid("Index Array terminal does not exist for this rank/output count.");
            std::vector<unsigned> indexed(indexArrayOutputCount(node), 0U);
            for (const auto &name : wiredInputs) {
                if (name == "array") continue;
                const auto index = parseIndexArrayPort(name);
                if (!index || index->isOutput || !validPort(*index))
                    return invalid("An Index Array wire references a removed dimension or output group.");
                indexed[index->output] |= 1U << index->dimension;
            }
            if (declared->direction == FunctionPortDirection::Input) {
                if(port=="array")return array;
                const auto value=input(port);
                if(value.resolution.accepted()&&!realNumber(value.resolution.type))
                    return invalid("Array indices require real numeric scalars.");
                auto expected=known(TypeRef::primitive("i32"));
                expected.complete=!wired(port)||value.complete;
                return expected;
            }
            // An entirely unwired group follows the previous slice; the first
            // group indexes dimension zero by default (also for a 1D array).
            unsigned mask = 1U;
            for (unsigned group = 0; group <= requested->output; ++group)
                if (indexed[group]) mask = indexed[group];
            unsigned removed = 0;
            for (; mask; mask >>= 1) removed += mask & 1U;
            return result(array, removed >= type.rank ? type.children.front() :
                TypeRef::array(type.children.front(), type.rank - removed));
        }
        if (declared->direction == FunctionPortDirection::Input) return input(port);
        if (id == "array.size" || (id == "array.max_min" && port.ends_with("_index")))
            return result(array, type.rank == 1 ? TypeRef::primitive("i32") : TypeRef::array(TypeRef::primitive("i32")));
        if (id == "array.max_min") return result(array, type.children.front());
        if (id == "array.search_1d") return result(array, TypeRef::primitive("i32"));
        return array;
    }
    return invalid("The declared polymorphic resolver has no implementation for " + definition.catalogId + ".");
}

BindingResult resolvePolymorphicFunction(const DiagramNode &node,
    const FunctionBindingDefinition &definition, std::string_view port,
    const FunctionInputResolver &input, std::span<const std::string> wiredInputs,
    std::optional<std::string_view> formatLiteral) {
    const auto hint = arrayAuthoringDefault(definition, wiredInputs);
    if (!hint) return resolvePolymorphicFunctionImpl(node, definition, port, input, wiredInputs, formatLiteral);
    bool usedHint = false;
    const FunctionInputResolver hintedInput = [&](std::string_view name) {
        auto value = input(name);
        if (name == hint->source && value.resolution.status == ResolutionStatus::Unresolved) {
            usedHint = true;
            value = known(hint->type);
            value.complete = false;
        }
        return value;
    };
    auto value = resolvePolymorphicFunctionImpl(node, definition, port, hintedInput, wiredInputs, formatLiteral);
    if (usedHint) {
        // A useful type in the editor is not evidence that a required runtime
        // value exists. Keep the suggested source SGL even for DBL algorithms.
        if (port == hint->source && value.resolution.accepted()) value = known(hint->type);
    }
    // Some conversions have a fixed output type and need not query their
    // source to determine it. That source is still missing at runtime.
    value.complete = false;
    return value;
}
}
