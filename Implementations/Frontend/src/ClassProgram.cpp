// SPDX-License-Identifier: Apache-2.0
#include "frog_native_engine/ClassProgram.hpp"
#include "ClassSignature.hpp"
#include "frog_native_engine/DraftInterfaceInspection.hpp"
#include "frog_native_engine/DraftSourcePreparation.hpp"
#include "frog_native_engine/FrogDraftData.hpp"
#include "FrogDocumentArrayStorage.hpp"
#include "CanonicalJsonSupport.hpp"
#include <algorithm>
#include <charconv>
#include <map>

namespace frog::native_engine {
namespace {
using Json=source::JsonValue;
bool identity(std::string_view id) {
    return !id.empty()&&id.size()<=128&&std::all_of(id.begin(),id.end(),[](unsigned char c){
        return (c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')||c=='_'||c=='.'||c=='-';});
}
}
std::optional<ClassMemberIdentity> readClassMemberIdentity(const Json &root,std::string *error) {
    const auto *member=root.member("class_member");
    if(!member)return {};
    const auto fail=[&]()->std::optional<ClassMemberIdentity>{
        if(error)*error="class_member requires class_id, method_id, implementation_id and a positive uint32 revision.";
        return {};
    };
    if(member->type!=Json::Type::Object||member->object.size()!=4)return fail();
    ClassMemberIdentity result;
    for(auto pair:{std::pair{"class_id",&result.classId},std::pair{"method_id",&result.methodId},
        std::pair{"implementation_id",&result.implementationId}}) {
        const auto *value=member->member(pair.first);
        if(!value||value->type!=Json::Type::String||!identity(value->string))return fail();
        *pair.second=value->string;
    }
    const auto *rev=member->member("revision");
    if(!rev||rev->type!=Json::Type::Number)return fail();
    const auto parsed=std::from_chars(rev->string.data(),rev->string.data()+rev->string.size(),result.revision);
    if(parsed.ec!=std::errc{}||parsed.ptr!=rev->string.data()+rev->string.size()||!result.revision)return fail();
    return result;
}
const CapturedClassMethod *CapturedClassProgram::findMember(const ClassCallTarget &target) const {
    const auto found=std::find_if(methods.begin(),methods.end(),[&](const auto &m){return m.declaration==target;});
    return found==methods.end()?nullptr:&*found;
}
std::optional<ClassCallTarget> CapturedClassProgram::attributeMember(std::string_view uri,std::string_view digest) const {
    if(!accepted()||uri.empty()||digest.empty())return {};
    const auto found=std::find_if(methods.begin(),methods.end(),[&](const auto &m){return m.source.canonicalUri==uri&&m.source.sha256==digest;});
    return found==methods.end()?std::nullopt:std::optional{found->declaration};
}
CapturedClassProgram captureClassProgram(std::span<const ClassDependencyRoot> roots,const DraftDependencyResolver &resolver) {
    return captureClassProgram(roots, resolver, ClassCapturePurpose::Execution);
}

CapturedClassProgram captureClassProgram(std::span<const ClassDependencyRoot> roots,
    const DraftDependencyResolver &resolver, ClassCapturePurpose purpose) {
    CapturedClassProgram result;
    ClassDefinitions definitions;
    result.classes = class_detail::declarations(roots, resolver, definitions);
    if (!result.classes.issues.empty()) return result;
    constexpr std::size_t maximumBytes=64U*1024U*1024U,maximumMethods=1024;
    std::size_t totalBytes=0;
    for(const auto &definition:result.classes.definitions)totalBytes+=definition.bytes->size();
    std::map<std::string,ClassCallTarget,std::less<>> locations;
    // Keep the inspection's normalized requirement even for older members
    // without a widget map. Each method stays in definitions until validation.
    struct Contact { std::string slot, connection; };
    std::map<const ClassMethod *, std::map<std::string,Contact>> contacts;
    for(const auto &definition:result.classes.definitions) {
        auto *owner = &definitions.at(definition.identity);
        for(std::size_t index=0;index<owner->methods.size();++index) {
            auto &method=owner->methods[index];
            const ClassCallTarget target{owner->id,method.id};
            const auto pointer="/methods/"+std::to_string(index)+"/implementation";
            const auto issue=[&](std::string code,std::string message,std::string uri={},std::string related={}) {
                if(result.issues.size()<256)result.issues.push_back({std::move(code),owner->id,pointer,owner->name+"."+method.name+" ("+method.implementation.path+"): "+message,
                    definition.canonicalUri,std::move(uri),std::move(related)});
            };
            if(locations.size()>=maximumMethods){issue("class.member_limit","A class program exceeds 1024 actual member sources.");return result;}
            auto captured=resolveDraftDependency({DraftDependencyKind::Source,definition.canonicalUri,method.implementation.path,pointer,{},{},{}},resolver);
            if(captured.state!=DraftDependencyState::Present||!captured.bytes) {
                issue(captured.diagnosticCode.empty()?"class.member_unavailable":captured.diagnosticCode,
                    (captured.message.empty()?"The member FROG could not be captured.":captured.message));continue;
            }
            if(!locations.emplace(captured.canonicalUri,target).second) {
                issue("class.member_duplicate","Different member declarations resolve to the same source location.",captured.canonicalUri,"/class_member");continue;
            }
            if(captured.bytes->size()>maximumBytes-totalBytes) {
                issue("class.member_limit","The complete class/member closure exceeds 64 MiB.");return result;
            }
            totalBytes+=captured.bytes->size();
            std::string error;
            const auto raw=source::parseJson(*captured.bytes,&error,source::JsonNumberPolicy::PreserveLexeme);
            if(!raw){issue("class.member_format",error,captured.canonicalUri,"/");continue;}
            const auto member=readClassMemberIdentity(*raw,&error);
            if(!member||member->classId!=owner->id||member->methodId!=method.id||
                member->implementationId!=method.implementation.id||member->revision!=method.implementation.revision) {
                issue("class.member_identity",error.empty()?"Actual member attribution does not match its .fclass declaration.":error,
                    captured.canonicalUri,"/class_member");continue;
            }
            auto normalized=prepareExecutionStorageSource(*captured.bytes,&error);
            auto document=normalized?readFrogDraftData(*normalized,&error):std::nullopt;
            if(!document||document->publicSourceAuthority||document->privateSourceAwaitingDiagramMigration||!document->declaredInterface) {
                issue("class.member_format",error.empty()?"A class member requires an authored draft and explicit connector.":error,captured.canonicalUri,"/interface");continue;
            }
            const auto actual=inspectFrogDraftInterface(*document->declaredInterface);
            if(!actual.inspectable||!actual.contractValid) {
                issue("class.member_connector","The actual member connector is invalid.",captured.canonicalUri,"/interface");continue;
            }
            ClassImplementationInterface connector{member->implementationId,member->revision,{}};
            for(const auto &port:actual.ports) {
                const auto &type=port.parsedType.type;
                if(type.kind==binding::TypeKind::Object)
                    connector.ports.push_back({port.id,port.input,ClassPortKind::Object,{},type.name});
                else connector.ports.push_back({port.id,port.input,ClassPortKind::Data,type,{}});
            }
            if (!class_detail::projectConnector(method, owner->id, *document, actual, error)) {
                issue("class.method_connector", error, captured.canonicalUri, "/interface");
                continue;
            }
            auto &pane = contacts[&method];
            for (const auto &port : actual.ports)
                pane.emplace(port.id, Contact{{}, port.connection});
            for (const auto &object : document->widgets.objects()) if (object.widget) {
                const auto &w = *object.widget;
                const auto &id = w.publicInputId ? w.publicInputId : w.publicOutputId;
                if (!id || !w.interfaceMapSlotId) continue;
                if (auto pos = pane.find(*id); pos != pane.end()) pos->second.slot = *w.interfaceMapSlotId;
            }
            // The resolver's identity/revision describe a source snapshot.
            // Nominal member identity/revision come from verified source bytes.
            result.methods.push_back({target,std::move(captured),std::move(connector),
                std::make_shared<const FrogDraftData>(std::move(*document))});
        }
    }
    if (!result.issues.empty()) return result;
    // All contracts below use this one immutable set of actual implementations.
    // The dependency ledger above retains the original bytes and their digests.
    const auto sourceUri = [&](std::string_view id) {
        for (const auto &source : result.classes.definitions)
            if (source.identity == id) return source.canonicalUri;
        return std::string{};
    };
    for (const auto &member : result.methods) {
        const auto &owner = definitions.at(member.declaration.classId);
        const auto &methods = owner.methods;
        const auto &method = *std::find_if(methods.begin(), methods.end(), [&](const auto &m) {
            return m.id == member.declaration.methodId;
        });
        if (!method.overrides) continue;
        const auto &slot = *method.overrides;
        const auto *parent = result.findMember({slot.classId, slot.methodId});
        if (!parent) continue; // ClassHierarchy reports a missing/foreign ancestor.
        const auto &ancestor = definitions.at(slot.classId);
        const auto &base = *std::find_if(ancestor.methods.begin(), ancestor.methods.end(),
            [&](const auto &m){ return m.id == slot.methodId; });
        const auto mismatch = [&](const ClassPort &port, std::string reason) {
            if (result.issues.size() < 256)
                result.issues.push_back({"class.override_signature", owner.id, "/methods",
                    owner.name + "." + method.name + " (" + method.implementation.path + "), port '" +
                    port.publicPortId + "' " + reason + " " + ancestor.name + "." + base.name + ".",
                    sourceUri(owner.id), member.source.canonicalUri, "/interface"});
        };
        for (const auto &p : base.ports) {
            const auto q = std::find_if(method.ports.begin(), method.ports.end(),
                [&](const auto &other){ return p.slot == other.slot; });
            if (q == method.ports.end()) { mismatch(p, "is required by"); break; }
            if (p.input != q->input || p.kind != q->kind ||
                (p.kind == ClassPortKind::Data && !binding::fullTypeEqual(p.dataType, q->dataType))) {
                mismatch(p, "has a different direction or type from"); break;
            }
            const auto &a = *parent->document, &b = *member.document;
            const auto &left = contacts.at(&base).at(p.publicPortId);
            const auto &right = contacts.at(&method).at(q->publicPortId);
            if ((p.input && left.connection != right.connection) ||
                (!a.interfaceMapLayoutPatternId.empty() && !b.interfaceMapLayoutPatternId.empty() &&
                 (a.interfaceMapLayoutPatternId != b.interfaceMapLayoutPatternId ||
                  a.interfaceMapVisualTransforms != b.interfaceMapVisualTransforms || left.slot != right.slot))) {
                mismatch(p, "does not match the connector position or requirement of"); break;
            }
        }
        for (const auto &q : method.ports) if (std::none_of(base.ports.begin(), base.ports.end(),
            [&](const auto &p){ return p.slot == q.slot; })) {
            mismatch(q, "is absent from"); break;
        }
    }
    if (!result.issues.empty()) return result;
    result.classes.hierarchy = ClassHierarchy::validate(std::move(definitions), result.classes.issues);
    for (auto &failure : result.classes.issues) failure.sourceUri = sourceUri(failure.classId);
    if (!result.classes.hierarchy || purpose != ClassCapturePurpose::Execution) return result;
    result.issues = result.classes.hierarchy->missingRequiredOverrides();
    for (auto &failure : result.issues) failure.sourceUri = sourceUri(failure.classId);
    for (const auto &member : result.methods) {
        const auto &target = member.declaration;
        const auto &nodes = member.document->diagramNodes;
        if (result.classes.hierarchy->requiresParentCall(target) &&
            std::none_of(nodes.begin(), nodes.end(), [&](const auto &node) {
                return node.classOperation && node.diagramOwnerStructureId.empty() && node.diagramOwnerRegionId.empty() &&
                    node.classOperation->kind == ClassOperationKind::ParentCall &&
                    node.classOperation->owner.id == target.classId && node.classOperation->memberId == target.methodId;
            })) {
            const auto &hierarchy = *result.classes.hierarchy;
            result.issues.push_back({"class.parent_call_required", target.classId, "/methods",
                hierarchy.findClass(target.classId)->name + "." + hierarchy.findMethod(target)->name +
                " must call its parent implementation at the root of its diagram.", sourceUri(target.classId),
                member.source.canonicalUri, "/diagram"});
        }
    }
    return result;
}
}
