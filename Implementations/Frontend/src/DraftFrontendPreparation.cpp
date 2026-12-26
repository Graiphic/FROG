#include "frog_native_engine/DraftTypedConnections.hpp"
#include "frog_native_engine/DraftClassProjection.hpp"
#include "FrogDraftJson.hpp"
#include "FrogDocumentArrayStorage.hpp"
#include "frog_native_engine/DraftFrontendPreparation.hpp"
#include "frog_native_engine/FrogDocumentFormat.hpp"
#include "frog_native_engine/DraftInterfaceInspection.hpp"
#include "frog_native_engine/DraftSemanticPreparation.hpp"
#include "frog_native_engine/NativeCallScalarContract.hpp"
#include "frog_native_engine/DraftRequiredInputs.hpp"
#include "frog_native_engine/DraftConditionalDisableSpecialization.hpp"
#include "frog_native_engine/DisabledStructureData.hpp"
#include "frog_native_engine/SequenceFramePassageProjection.hpp"
#include "frog_native_engine/BindingType.hpp"
#include "frog_native_engine/Sha256.hpp"
#include <charconv>
#include "CanonicalComposedDraftMigration.hpp"
#include "CanonicalJsonSupport.hpp"
#include <algorithm>
#include <set>
#include <iterator>
#include <unordered_map>

namespace frog::native_engine {
namespace {
using Json=source::JsonValue;
struct NativeCallReadRefusal {
    std::string path;
    std::string message;
};
std::optional<NativeCallReadRefusal> nativeCallReadRefusal(const Json &draft) {
    const auto *revision=draft.member("draft_revision");
    if(!revision || revision->type!=Json::Type::Number || (revision->string!="7" && revision->string!="11" &&
        revision->string!=std::to_string(kFrogClusterPresentationDraftRevision) &&
        revision->string!=std::to_string(kFrogExtendedAuthoringDraftRevision))) return {};
    const auto *diagram=draft.member("diagram");
    std::string diagramPath="/diagram";
    if(!diagram) {
        diagram=draft.member("blockDiagram");
        diagramPath="/blockDiagram";
    }
    if(!diagram) return {};

    std::vector<std::pair<const Json *,std::string>> pending{{diagram,std::move(diagramPath)}};
    while(!pending.empty()) {
        auto [scope,path]=std::move(pending.back());
        pending.pop_back();
        const auto *nodes=scope->member("nodes");
        if(!nodes || nodes->type!=Json::Type::Array) continue;
        for(std::size_t i=0;i<nodes->array.size();++i) {
            const auto &node=nodes->array[i];
            const auto *type=node.member("type");
            const auto *configuration=node.member("studio_native_call");
            if(type && type->type==Json::Type::String && type->string==kNativeCallDiagramNodeType && configuration) {
                std::string reason;
                if(!nativeCallScalarConfigurationPreflight(*configuration,&reason))
                    return NativeCallReadRefusal{path+"/nodes/"+std::to_string(i)+"/studio_native_call",std::move(reason)};
            }
            const auto *regions=node.member("regions");
            if(!regions || regions->type!=Json::Type::Array) continue;
            for(std::size_t j=0;j<regions->array.size();++j)
                if(const auto *nested=regions->array[j].member("diagram"))
                    pending.emplace_back(nested,path+"/nodes/"+std::to_string(i)+"/regions/"+std::to_string(j)+"/diagram");
        }
    }
    return {};
}
// One immutable source tree can have hundreds of FIR mappings. Build its
// attribution index once instead of rescanning every JSON value per identity.
// Duplicate IDs stay ambiguous, including duplicates in retained metadata.
class IdentityPathIndex {
public:
    explicit IdentityPathIndex(const Json &root) {
        std::vector<std::pair<const Json*,std::string>> pending{{&root,{}}};
        while(!pending.empty()) {
            auto [node,path]=std::move(pending.back());pending.pop_back();
            if(node->type==Json::Type::Object) {
                if(const auto *id=node->member("id");id&&id->type==Json::Type::String) {
                    auto [found,inserted]=paths_.try_emplace(id->string,path);
                    if(!inserted)found->second.clear();
                }
                for(const auto &[key,value]:node->object)
                    pending.emplace_back(&value,canonical_json::pointer(path,key));
            } else if(node->type==Json::Type::Array)
                for(std::size_t i=0;i<node->array.size();++i)
                    pending.emplace_back(&node->array[i],canonical_json::pointer(path,std::to_string(i)));
        }
    }
    std::string_view find(std::string_view id) const {
        const auto found=paths_.find(std::string(id));
        return found==paths_.end()?std::string_view{}:std::string_view{found->second};
    }
private:
    std::unordered_map<std::string,std::string> paths_;
};
std::string identityPath(const Json &root,std::string_view id) {
    return std::string(IdentityPathIndex(root).find(id));
}
std::string authoredPath(std::string_view path,const Json &projected,const Json &original) {
    if(path.empty()||!path.starts_with('/'))return std::string(path);
    std::vector<std::pair<const Json*,std::string>> work{{&projected,{}}};
    std::string mapped;std::size_t prefix=0;
    while(!work.empty()) {
        auto [node,at]=std::move(work.back());work.pop_back();
        if(node->type==Json::Type::Object) {
            if((path==at||path.starts_with(at+"/"))&&at.size()>prefix)
                if(const auto *id=node->member("id");id&&id->type==Json::Type::String)
                    if(const auto origin=identityPath(original,id->string);!origin.empty()) {
                        mapped=origin+std::string(path.substr(at.size()));prefix=at.size();
                    }
            for(const auto &[key,child]:node->object)if(const auto next=canonical_json::pointer(at,key);path==next||path.starts_with(next+"/"))
                work.emplace_back(&child,next);
        } else if(node->type==Json::Type::Array)for(std::size_t i=0;i<node->array.size();++i) {
            const auto next=canonical_json::pointer(at,std::to_string(i));
            if(path==next||path.starts_with(next+"/"))work.emplace_back(&node->array[i],next);
        }
    }
    // Root object fields such as icon/metadata keep their location when their
    // exact value is unchanged. Array-index paths always require an identity.
    if(mapped.empty()) {
        const Json *left=&projected,*right=&original;
        for(std::size_t first=1;left&&right&&first<=path.size();) {
            const auto slash=path.find('/',first),end=slash==path.npos?path.size():slash;
            std::string token;for(std::size_t i=first;i<end;++i) {
                if(path[i]=='~'&&i+1<end&&(path[i+1]=='0'||path[i+1]=='1'))token+=path[++i]=='0'?'~':'/';
                else token+=path[i];
            }
            if(left->type!=Json::Type::Object||right->type!=Json::Type::Object)break;
            left=left->member(token);right=right->member(token);
            if(slash==path.npos) {
                if(left&&right&&canonical_json::exact(*left,*right))return std::string(path);
                break;
            }
            first=slash+1;
        }
    }
    // Unknown identity never becomes a coincidental array index in the
    // original tree after a conditional/call projection changed its order.
    return mapped;
}
}
void attributeDraftSourceDiagnostic(DocumentDiagnostic &diagnostic,FrogDraftDataView document,const Json &root) {
    const bool hasDeclaredOwner = !diagnostic.ownerStructureId.empty();
    // A diagnostic subject is not automatically a JSON Pointer. Preserve the
    // established node:port convention using actual IDs (which may contain ':').
    std::string subject=diagnostic.subjectId;
    if(!diagnostic.sourcePath.empty()&&!diagnostic.sourcePath.starts_with('/')) {
        if(subject.empty())subject=diagnostic.sourcePath;
        diagnostic.sourcePath.clear();
    }
    if(diagnostic.subjectId.empty())diagnostic.subjectId=subject;
    const DiagramNode *node=nullptr;
    bool ambiguous=false;
    const auto choose=[&](const DiagramNode &candidate,bool exact) {
        if(exact) {
            if(node&&node->id==candidate.id)ambiguous=true;
            else if(!node||node->id.size()<candidate.id.size())node=&candidate;
        } else if(!node||candidate.id.size()>node->id.size()) {node=&candidate;ambiguous=false;}
        else if(candidate.id.size()==node->id.size())ambiguous=true;
    };
    const auto requestedNode=diagnostic.nodeId.empty()?std::string_view(subject):std::string_view(diagnostic.nodeId);
    for(const auto &candidate:document.diagramNodes)if(candidate.id==requestedNode)choose(candidate,true);
    if(!node&&!subject.empty())for(const auto &candidate:document.diagramNodes)
        if(!candidate.id.empty()&&subject.size()>candidate.id.size()+1&&subject.starts_with(candidate.id)&&subject[candidate.id.size()]==':')choose(candidate,false);
    if(node&&!ambiguous) {
        diagnostic.nodeId=node->id;diagnostic.subjectId=node->id;
        if(diagnostic.portId.empty()&&subject.size()>node->id.size()+1&&subject.starts_with(node->id)&&subject[node->id.size()]==':')
            diagnostic.portId=subject.substr(node->id.size()+1);
        // An endpoint diagnostic may identify an inner region of this very
        // structure. The node's outer scope is only a missing-location fallback.
        if(diagnostic.ownerStructureId.empty()) {
            diagnostic.ownerStructureId=node->diagramOwnerStructureId;
            if(diagnostic.regionId.empty())diagnostic.regionId=node->diagramOwnerRegionId;
        }
        if(!node->widgetId.empty())diagnostic.widgetId=node->widgetId;
        if(diagnostic.sourcePath.empty()) {
            diagnostic.sourcePath=identityPath(root,node->id);
            if(node->kind=="frog_call"&&!diagnostic.portId.empty()&&!diagnostic.sourcePath.empty()) {
                std::optional<std::size_t> slot;bool unique=true;
                for(std::size_t i=0;i<node->callPorts.size();++i)if(node->callPorts[i].id==diagnostic.portId) {
                    if(slot)unique=false;else slot=i;
                }
                if(slot&&unique)diagnostic.sourcePath+="/call/ports/"+std::to_string(*slot);
            }
        }
        if(diagnostic.edgeId.empty()&&!diagnostic.portId.empty()) {
            const DiagramEdge *driver=nullptr;bool unique=true;
            const bool innerTerminal = diagnostic.ownerStructureId == node->id && !diagnostic.regionId.empty();
            for(const auto &edge:document.diagramEdges)if(edge.to.nodeId==node->id&&edge.to.portId==diagnostic.portId) {
                if (innerTerminal && (edge.diagramOwnerStructureId != node->id ||
                    edge.diagramOwnerRegionId != diagnostic.regionId)) continue;
                if(driver)unique=false;else driver=&edge;
            }
            if(unique&&driver)diagnostic.edgeId=driver->id;
        }
    } else if(!subject.empty()&&diagnostic.sourcePath.empty())diagnostic.sourcePath=identityPath(root,subject);
    // Same explicit JSON-pointer walk as the historical preparation owner.
    // It records nested region ownership without using geometry or labels.
    const Json *value=&root;std::string container,owner;
    const auto path=std::string_view(diagnostic.sourcePath);
    if(path.empty()||path.front()!='/')return;
    for(std::size_t first=1;first<=path.size();) {
        const auto slash=path.find('/',first);const auto encoded=path.substr(first,slash==path.npos?path.size()-first:slash-first);
        std::string token;for(std::size_t i=0;i<encoded.size();++i) {
            if(encoded[i]=='~'&&i+1<encoded.size()&&(encoded[i+1]=='0'||encoded[i+1]=='1'))token+=encoded[++i]=='0'?'~':'/';
            else token+=encoded[i];
        }
        if(value->type==Json::Type::Object) {container=token;value=value->member(token);}
        else if(value->type==Json::Type::Array) {
            std::size_t index=0;const auto parsed=std::from_chars(token.data(),token.data()+token.size(),index);
            if(parsed.ec!=std::errc{}||parsed.ptr!=token.data()+token.size()||index>=value->array.size())return;
            value=&value->array[index];
            if(value->type==Json::Type::Object)if(const auto *id=value->member("id");id&&id->type==Json::Type::String) {
                if(container=="nodes") {owner=id->string;diagnostic.nodeId=owner;}
                else if(container=="edges"||container=="wire_fragments") {diagnostic.edgeId=id->string;diagnostic.nodeId.clear();}
                else if(container=="widgets")diagnostic.widgetId=id->string;
                // The authored path can name the containing structure while
                // the producer has identified one of that structure's own regions.
                else if(container=="regions" && !hasDeclaredOwner) {
                    diagnostic.ownerStructureId=owner;
                    diagnostic.regionId=id->string;
                }
            }
        } else return;
        if(!value)return;
        if(slash==path.npos)break;first=slash+1;
    }
    // The public diagnostic carries the region identity and JSON Pointer.
    // A boundary error has no producer node in the failing region. Point to
    // the exact authored region so another consumer can locate its owner.
    if (hasDeclaredOwner && diagnostic.nodeId == diagnostic.ownerStructureId &&
        !diagnostic.regionId.empty() && value->type == Json::Type::Object) {
        const auto *id = value->member("id");
        const auto *regions = value->member("regions");
        if (id && id->type == Json::Type::String && id->string == diagnostic.ownerStructureId &&
            regions && regions->type == Json::Type::Array) {
            std::optional<std::size_t> matchingIndex;
            for (std::size_t i = 0; i < regions->array.size(); ++i) {
                const auto *regionId = regions->array[i].member("id");
                if (!regionId || regionId->type != Json::Type::String || regionId->string != diagnostic.regionId)
                    continue;
                if (matchingIndex) {
                    matchingIndex.reset();
                    break;
                }
                matchingIndex = i;
            }
            if (matchingIndex)
                diagnostic.sourcePath = canonical_json::pointer(
                    canonical_json::pointer(diagnostic.sourcePath, "regions"), std::to_string(*matchingIndex));
        }
    }
    if(diagnostic.subjectId.empty())diagnostic.subjectId=!diagnostic.edgeId.empty()?diagnostic.edgeId:
        !diagnostic.nodeId.empty()?diagnostic.nodeId:diagnostic.widgetId;
}
ImmutableFrontendInput::ImmutableFrontendInput(std::string_view source)
    :bytes(std::make_shared<const std::string>(source)),digest(hashing::sha256Hex(*bytes)) {}
DraftFrontendPreparation prepareDraftFrontend(std::string_view bytes,std::string_view uri,
    const ConditionalDisableCompilationContext &context,const DraftDependencyResolver &resolver,
    const std::function<void()> &checkpoint) {
    return prepareDraftFrontend(bytes,uri,context,resolver,checkpoint,nullptr);
}
DraftFrontendPreparation prepareDraftFrontend(std::string_view bytes,std::string_view uri,
    const ConditionalDisableCompilationContext &context,const DraftDependencyResolver &resolver,
    const std::function<void()> &checkpoint,const ImmutableFrontendInput *captured) {
    DraftFrontendPreparation out;
    const bool owned=captured&&bytes.data()==captured->bytes->data()&&bytes.size()==captured->bytes->size();
    out.originalDraft=owned?captured->bytes:std::make_shared<const std::string>(bytes);
    out.originalSourceUri=uri;out.originalSourceSha256=owned?captured->digest:hashing::sha256Hex(*out.originalDraft);
    const auto poll=[&]{if(checkpoint)checkpoint();};
    const auto error=[&](std::string code,std::string message,std::string path,
        DocumentDiagnosticDomain domain=DocumentDiagnosticDomain::Semantics,
        DocumentDiagnosticStage stage=DocumentDiagnosticStage::Validation,bool blocking=true) {
        DocumentDiagnostic d{blocking?DocumentDiagnosticSeverity::Error:DocumentDiagnosticSeverity::Information,
            domain,std::move(code),{},std::move(message),blocking,blocking};
        d.stage=stage;d.sourceUri=uri;d.sourcePath=std::move(path);out.diagnostics.push_back(std::move(d));
    };
    poll();std::string why;
    // Syntax is a read failure, independent of the storage encoding. Preserve
    // the reader's exact diagnostic instead of reclassifying malformed JSON
    // as an invalid ArrayStorage envelope.
    auto raw=readFrogDraftJson(bytes,&why);
    if(!raw||raw->type!=Json::Type::Object) {
        const bool budget=frogJsonResourceLimit(why);
        error(budget?"preparation.json.resource_limit":"preparation.json.invalid",why.empty()?"Source must be a JSON object.":why,{},
            budget?DocumentDiagnosticDomain::Control:DocumentDiagnosticDomain::Integrity,DocumentDiagnosticStage::Read);return out;
    }
    if(mixedFrogSourceAuthorities(*raw)) {
        error("preparation.authority.mixed","Public source and Studio draft envelopes cannot share one execution authority.",{},
            DocumentDiagnosticDomain::Compatibility,DocumentDiagnosticStage::Format);return out;
    }
    if(const auto *metadata=raw->member("metadata");metadata && metadata->type!=Json::Type::Object) {
        error("migration.metadata_invalid","File metadata must be an object.","/metadata",
            DocumentDiagnosticDomain::Integrity,DocumentDiagnosticStage::Adaptation);
        return out;
    }
    // Draft reading decodes NativeCall metadata before the migration stage.
    // Apply its existing scalar5 bounds to the authored configuration first.
    if(const auto refusal=nativeCallReadRefusal(*raw)) {
        error("migration.native_call_configuration_invalid",refusal->message,refusal->path);
        attributeDraftSourceDiagnostic(out.diagnostics.back(),FrogDraftData{},*raw);
        return out;
    }
    poll();
    auto normalized=prepareExecutionStorageSource(bytes,&why);
    if(!normalized){
        const bool resourceLimit = why == document_internal::executionArrayStorageBudgetError;
        error(resourceLimit ? "preparation.array.representation_budget" : "preparation.storage.invalid",
            why,"/storage",resourceLimit ? DocumentDiagnosticDomain::Control : DocumentDiagnosticDomain::Integrity,
            DocumentDiagnosticStage::Read);
        return out;
    }
    // Storage expansion may change revision 3 to readable revision 2. Retain
    // the original envelope by moving its tree; do not copy large literals.
    std::optional<Json> authoredEnvelope;
    if(*normalized!=bytes) {
        authoredEnvelope=std::move(raw);raw=readFrogDraftJson(*normalized,&why);
        if(!raw){error("preparation.storage.invalid",why,"/storage",DocumentDiagnosticDomain::Integrity,DocumentDiagnosticStage::Read);return out;}
    }
    const auto readFailure=[&](const FrogDocumentReadDiagnostic &diagnostic) {
        if(diagnostic.kind==FrogDocumentReadErrorKind::InvalidPresentation)
            error("migration.presentation_invalid",diagnostic.message,diagnostic.path,
                DocumentDiagnosticDomain::Semantics,DocumentDiagnosticStage::Validation);
        else error("preparation.source.unreadable",why,{},DocumentDiagnosticDomain::Integrity,DocumentDiagnosticStage::Read);
    };
    FrogDocumentReadDiagnostic readDiagnostic;
    poll();
    auto document=readFrogDraftData(*normalized,&why,&readDiagnostic);
    if(!document){readFailure(readDiagnostic);return out;}
    const auto &revisionOwner=authoredEnvelope?*authoredEnvelope:*raw;
    if(const auto *revision=revisionOwner.member("draft_revision");revision&&revision->type==Json::Type::Number) {
        const auto result=std::from_chars(revision->string.data(),revision->string.data()+revision->string.size(),out.sourceRevision);
        if(result.ec!=std::errc{}||result.ptr!=revision->string.data()+revision->string.size())out.sourceRevision=0;
    }
    if(document->publicSourceAuthority||document->privateSourceAwaitingDiagramMigration) {
        error("private_source.diagram_migration_required","The retained format has no authored Diagram; an explicit document migration is required.","/diagram",DocumentDiagnosticDomain::Compatibility);return out;
    }
    // Retain the original source identities, including nodes in inactive regions.
    std::optional<IdentityPathIndex> untranslatedPaths;
    for (const auto &node : document->diagramNodes) if (isUntranslatedLabViewNode(node) &&
            !isInsideTypeSpecialization(document->diagramNodes, node)) {
        poll();
        if (!untranslatedPaths) untranslatedPaths.emplace(*raw);
        error(kUntranslatedLabViewNodeDiagnostic, untranslatedLabViewNodeMessage(node),
            std::string(untranslatedPaths->find(node.id)));
        auto &diagnostic = out.diagnostics.back();
        diagnostic.subjectId = diagnostic.nodeId = node.id;
        diagnostic.ownerStructureId = node.diagramOwnerStructureId;
        diagnostic.regionId = node.diagramOwnerRegionId;
    }
    if (!out.diagnostics.empty()) return out;
    poll();
    DraftResolvedTypeDefinitionSource definitions;
    if (draftHasTypeDefinitionLinks(*document)) {
        definitions=prepareDraftTypeDefinitionSource(*normalized,uri,resolver,false,false);
    }
    if(!definitions.accepted()) {
        for(const auto &issue:definitions.resolution.diagnostics) {
            error(issue.code,issue.message,issue.fieldPath.empty()?identityPath(*raw,issue.instanceId):issue.fieldPath,DocumentDiagnosticDomain::Dependency,DocumentDiagnosticStage::Resolve);
            out.diagnostics.back().subjectId=issue.instanceId;
            attributeDraftSourceDiagnostic(out.diagnostics.back(),*document,*raw);
        }
        return out;
    }
    std::optional<FrogDraftData> verifiedTypeOwners;
    if(definitions.linked) {
        verifiedTypeOwners=std::move(document);
        readDiagnostic={};document=readFrogDraftData(definitions.sourceUtf8,&why,&readDiagnostic);
        if(!document){readFailure(readDiagnostic);return out;}
    }
    poll();const auto passages=projectSequenceFramePassagesForExecution(*document);
    if(!passages.error.empty()){error("sequence.passage_provenance_invalid",passages.error,"/diagram");return out;}
    auto selected=specializeConditionalDisableData(*document,context);
    if(!selected.diagnostics.empty()) {
        for(const auto &issue:selected.diagnostics) {
            error(issue.code,issue.message,{},issue.incomplete?DocumentDiagnosticDomain::Control:DocumentDiagnosticDomain::Semantics);
            out.diagnostics.back().subjectId=issue.subjectId;
            attributeDraftSourceDiagnostic(out.diagnostics.back(),*document,*raw);
        }
        return out;
    }
    // Schema protection precedes semantic admission even when another error
    // prevents FIR. Historical widgets use the same codec-bound normalization
    // as ordinary/composed migration; unknown fields are never discarded.
    for(const auto &issue:validateCanonicalSubFrogProjectionSource(*normalized,selected.document,
            verifiedTypeOwners?&*verifiedTypeOwners:nullptr))if(issue.blocking) {
        error(issue.code,issue.message,issue.path,issue.domain,
            issue.domain==DocumentDiagnosticDomain::Semantics?DocumentDiagnosticStage::Validation:DocumentDiagnosticStage::Adaptation);
        attributeDraftSourceDiagnostic(out.diagnostics.back(),*document,*raw);
    }
    if(!out.diagnostics.empty())return out;
    out.typeDefinitionSchemaFingerprint=definitions.resolution.schemaFingerprint;
    std::set<std::string> generated;
    const bool conditional=std::any_of(document->diagramNodes.begin(),document->diagramNodes.end(),[](const auto &node){return
        node.type=="frog.studio.structures.disabled_structure"||node.type=="frog.studio.structures.conditional_disable_structure"||
        isTypeSpecializationStructure(node);});
    if(conditional) {
        std::set<std::string> original;for(const auto &node:document->diagramNodes)original.insert(node.id);
        document=std::move(selected.document);
        for(auto &node:document->diagramNodes)if(!original.contains(node.id)) {
            generated.insert(node.id);if(node.kind!="conditional_default")continue;
            const auto type=binding::parseType(node.valueType);
            if(!type.valid()||type.type.kind!=binding::TypeKind::Primitive||
                (type.type.name!="bool"&&type.type.name!="string"&&!type.type.numeric())) {
                error("preparation.disabled.default_type_unavailable","The compile-time default has no admitted literal codec.","/diagram",DocumentDiagnosticDomain::FrontendCapability);return out;
            }
            node.kind="primitive";
            if(type.type.name=="bool"){node.type="frog.studio.boolean.false_constant";node.text="false";}
            else if(type.type.name=="string"){node.type="frog.studio.string.constant";node.text.clear();}
            else{node.type="frog.studio.numeric.numeric_constant";node.text="0";}
        }
    }
    if(document->declaredInterface) {
        // An explicit widget binding must resolve before draft migration can
        // derive a local Source with an ordinary Front Panel widget instead.
        // Reuse the common binding check and preserve the authored identity.
        for(auto &issue:inspectFrogDraftInterfaceBindings(
            document->declaredInterface,document->widgets,document->diagramNodes,document->properties,context)) {
            // Report the source widget before scalar migration sees its presentation map.
            // Keep unsupported boundaries on their existing capability path.
            if(!issue.blocksBuild || (issue.code!="draft_interface.binding_id_missing" &&
                issue.code!="draft_interface.binding_direction_mismatch" &&
                issue.code!="draft_interface.binding_type_mismatch" &&
                issue.code!="draft_interface.binding_connection_mismatch"))continue;
            issue.sourceUri=uri;
            issue.stage=DocumentDiagnosticStage::Validation;
            attributeDraftSourceDiagnostic(issue,*document,*raw);
            out.diagnostics.push_back(std::move(issue));
        }
        if(!out.diagnostics.empty())return out;
    }
    const auto inspectConnections=[&] {
        // Broken authored wires are editable program errors, not an unknown
        // storage format. Diagnose them before execution migration (which must
        // never drop them), using the existing readiness identity and anchors.
        for(const auto &fragment:document->diagramWireFragments) {
            error("incomplete_wire_fragment","A broken or incomplete wire remains in the Diagram.",{},
                DocumentDiagnosticDomain::Topology,DocumentDiagnosticStage::Validation);
            auto &diagnostic=out.diagnostics.back();diagnostic.subjectId=fragment.id;
            attributeDraftSourceDiagnostic(diagnostic,*document,*raw);
        }
        poll();
        auto connections=inspectDraftTypedConnections(*document);
        auto required=inspectDraftRequiredInputs(*document,&connections.connectedPorts);
        connections.diagnostics.insert(connections.diagnostics.end(),std::make_move_iterator(required.begin()),std::make_move_iterator(required.end()));
        for(auto &issue:connections.diagnostics) {
            issue.sourceUri=uri;attributeDraftSourceDiagnostic(issue,*document,*raw);
            out.diagnostics.push_back(std::move(issue));
        }
        return out.diagnostics.empty();
    };
    const bool hasPolymorphicCalls=std::any_of(document->diagramNodes.begin(),document->diagramNodes.end(),
        [](const auto &node){return node.kind=="frog_call"&&node.polymorphicFrogSelection.has_value();});
    // A family's authored ports are a presentation cache. Its concrete
    // member must be selected from source types before validating these wires.
    const bool hasClasses=draftHasClasses(*document);
    if(!hasPolymorphicCalls&&!hasClasses&&!inspectConnections())return out;
    const bool rewroteRoot=definitions.linked||passages.changed||conditional;
    std::string projected=rewroteRoot?serializeFrogDraftData(*document):*normalized;
    poll();
    if(hasClasses||std::any_of(document->diagramNodes.begin(),document->diagramNodes.end(),needsCallContextProjection)) {
        auto calls=projectPreparedSubFrogExecution({std::make_shared<const FrogDraftData>(*document),projected,
            std::string(uri),resolver,context,true,out.originalDraft,owned?captured:nullptr,checkpoint},rewroteRoot?nullptr:&*raw);
        for(const auto &issue:calls.diagnostics){error(issue.code,issue.message,issue.sourcePath,issue.domain);out.diagnostics.back().sourceUri=issue.sourceUri;out.diagnostics.back().subjectId=issue.callsiteId;out.diagnostics.back().callsiteId=issue.callsiteId;if(!issue.callsiteId.empty()){out.diagnostics.back().relatedSourceUri=uri;out.diagnostics.back().relatedSourcePath=identityPath(*raw,issue.callsiteId);}}
        if(!out.diagnostics.empty())return out;
        out.subprogramDependencyFingerprint=std::move(calls.dependencyFingerprint);out.dependencies=std::move(calls.frozenSources);
        for(auto &dependency:out.dependencies)if(dependency.source.canonicalUri==uri) {
            dependency.source.bytes=out.originalDraft;
            dependency.source.sha256=out.originalSourceSha256;
        }
        poll();
        out.dependencyIdentities=std::move(calls.identities);document=std::move(calls.document);projected=serializeFrogDraftData(*document);
    }
    if((hasPolymorphicCalls||hasClasses)&&!inspectConnections())return out;
    if(!generated.empty()) {
        auto tree=source::parseJson(projected,&why,source::JsonNumberPolicy::PreserveLexeme);
        const auto omit=[&](const auto &self,Json &node)->void {
            if(node.type==Json::Type::Object){if(const auto *id=node.member("id");id&&id->type==Json::Type::String&&generated.contains(id->string))node.object.erase("layout");for(auto &[_,child]:node.object)self(self,child);}
            else if(node.type==Json::Type::Array)for(auto &child:node.array)self(self,child);
        };
        if(tree){omit(omit,*tree);projected=canonical_json::encode(*tree);}
    }
    if (projected != *normalized) {
        auto projectedStorage = prepareExecutionStorageSource(projected, &why);
        if (!projectedStorage) {
            error("preparation.array.representation_budget", why, "/storage", DocumentDiagnosticDomain::Control);
            return out;
        }
        projected = std::move(*projectedStorage);
    }
    poll();auto migration=prepareDraftSemanticSource(*document,projected,uri);
    std::optional<Json> projectedTree;
    for(const auto &issue:migration.diagnostics) {
        std::string path=issue.path;
        if(path.starts_with('/')) {
            if(!projectedTree)projectedTree=source::parseJson(projected,nullptr,source::JsonNumberPolicy::PreserveLexeme);
            if(projectedTree)path=authoredPath(path,*projectedTree,*raw);
        }
        error(issue.code,issue.message,std::move(path),issue.domain,
            issue.domain==DocumentDiagnosticDomain::Semantics||issue.domain==DocumentDiagnosticDomain::Topology?
                DocumentDiagnosticStage::Validation:DocumentDiagnosticStage::Adaptation,issue.blocking);
        attributeDraftSourceDiagnostic(out.diagnostics.back(),*document,*raw);
    }
    if(!migration.accepted()) {
        if(out.diagnostics.empty())error("frontend.draft_validation_indeterminate",
            "Draft preparation did not produce a validated source or an attributable failure.","/diagram",DocumentDiagnosticDomain::Control);
        return out;
    }
    if(authoredEnvelope && projected==*normalized) {
        // Storage normalization feeds semantic preparation. Its derived
        // readable draft must never replace the exact authoring provenance.
        auto tree=source::parseJson(migration.publicSource->originalUtf8(),&why,
            source::JsonNumberPolicy::PreserveLexeme);
        if(!tree) {
            error("preparation.storage.provenance",why,"/storage",DocumentDiagnosticDomain::Integrity);
            return out;
        }
        auto &record=tree->object.at("ide").object.at("recoverability").object.at("graiphic_studio_migration");
        record.object.at("original_sha256")=canonical_json::string(out.originalSourceSha256);
        if(const auto *revision=authoredEnvelope->member("draft_revision"))
            record.object.insert_or_assign("original_draft_revision",*revision);
        record.object.at("preserved_authoring_source")=std::move(*authoredEnvelope);
        auto sourceWithProvenance=FrogSourceDocument::read(canonical_json::encode(*tree),&why);
        if(!sourceWithProvenance || sourceWithProvenance->envelopeStatus()!=FrogSourceEnvelopeStatus::Recognized ||
            !sourceWithProvenance->diagnostics().empty()) {
            error("preparation.storage.provenance",why.empty()?"The retained storage envelope could not be validated.":why,
                "/storage",DocumentDiagnosticDomain::Integrity);
            return out;
        }
        migration.publicSource=std::make_shared<const FrogSourceDocument>(std::move(*sourceWithProvenance));
    }
    const IdentityPathIndex authoredIdentities(*raw);
    // First match wins exactly as in the original projection. All keys borrow
    // stable owned IDs until the final mapping is rebuilt for this revision.
    std::unordered_map<std::string_view,std::size_t> projection;
    projection.reserve(out.dependencyIdentities.size());
    for(std::size_t i=0;i<out.dependencyIdentities.size();++i)
        projection.try_emplace(out.dependencyIdentities[i].projectedId,i);
    poll();
    for(auto &mapping:migration.identities) {
        if(const auto pos=projection.find(mapping.id);pos!=projection.end()) {
            const auto &dependency=out.dependencyIdentities[pos->second];
            mapping.originalPointer=authoredIdentities.find(dependency.callsiteId);mapping.generated=dependency.generated;
        }
        else if(generated.contains(mapping.id)||generated.contains(mapping.id.substr(0,mapping.id.find(':')))){mapping.generated=true;mapping.originalPointer="/diagram";}
        else if(const auto original=authoredIdentities.find(mapping.id);!original.empty())mapping.originalPointer=original;
    }
    out.source=std::move(migration.publicSource);out.identities=std::move(migration.identities);out.controls=std::move(migration.controls);
    out.projectedDraft=std::move(projected);out.document=std::make_shared<const FrogDraftData>(std::move(*document));
    return out;
}
}
