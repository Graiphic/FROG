// SPDX-License-Identifier: Apache-2.0
#include "frog_native_engine/DraftClassProjection.hpp"
#include "frog_native_engine/ApplicationControlMemberContract.hpp"
#include "frog_native_engine/ClassAuthoring.hpp"
#include "ClassSignature.hpp"
#include "frog_native_engine/ClusterFunctionBinding.hpp"
#include "frog_native_engine/DiagramBindingResolver.hpp"
#include "frog_native_engine/DiagramTunnelIdentity.hpp"
#include "frog_native_engine/DiagramStructureCatalog.hpp"
#include "frog_native_engine/DraftInterfaceInspection.hpp"
#include "frog_native_engine/DraftSourcePreparation.hpp"
#include "frog_native_engine/CollectionAuthoringState.hpp"
#include "frog_native_engine/WidgetBindingType.hpp"
#include "frog_native_engine/Sha256.hpp"
#include "CanonicalJsonSupport.hpp"
#include <algorithm>
#include <iterator>
#include <map>
#include <set>
#include <stdexcept>

namespace frog::native_engine {
namespace {
using Json=source::JsonValue;
namespace cj=canonical_json;
using binding::TypeRef;
using binding::TypeKind;
std::string classType(std::string_view id){return TypeRef::object(std::string(id)).canonical();}
std::string nodePath(const Json &scope,std::string_view id,std::string prefix="/diagram",bool edge=false) {
    if(edge)if(const auto *edges=scope.member("edges");edges&&edges->type==Json::Type::Array)
        for(std::size_t e=0;e<edges->array.size();++e)if(const auto *found=edges->array[e].member("id");found&&found->type==Json::Type::String&&found->string==id)
            return prefix+"/edges/"+std::to_string(e);
    if(const auto *nodes=scope.member("nodes");nodes&&nodes->type==Json::Type::Array)
        for(std::size_t n=0;n<nodes->array.size();++n) {
            const auto &node=nodes->array[n];const auto at=prefix+"/nodes/"+std::to_string(n);
            if(const auto *found=node.member("id");!edge&&found&&found->type==Json::Type::String&&found->string==id)return at;
            if(const auto *regions=node.member("regions");regions&&regions->type==Json::Type::Array)
                for(std::size_t r=0;r<regions->array.size();++r)if(const auto *diagram=regions->array[r].member("diagram"))
                    if(auto result=nodePath(*diagram,id,at+"/regions/"+std::to_string(r)+"/diagram",edge);!result.empty())return result;
        }
    return {};
}
const ClassField *field(const ClassDefinition &owner,std::string_view id) {
    const auto found=std::find_if(owner.fields.begin(),owner.fields.end(),[&](const auto &f){return f.id==id;});
    return found==owner.fields.end()?nullptr:&*found;
}
const Json *rawNode(const Json &scope,std::string_view id) {
    if(const auto *nodes=scope.member("nodes");nodes&&nodes->type==Json::Type::Array)
        for(const auto &node:nodes->array) {
            if(const auto *found=node.member("id");found&&found->type==Json::Type::String&&found->string==id)return &node;
            if(const auto *regions=node.member("regions");regions&&regions->type==Json::Type::Array)
                for(const auto &region:regions->array)if(const auto *diagram=region.member("diagram"))
                    if(const auto *found=rawNode(*diagram,id))return found;
        }
    return nullptr;
}
DiagramCallPort port(std::string id,std::string type,bool input) {
    DiagramCallPort p;p.id=id;p.sourcePortId=std::move(id);p.valueType=std::move(type);p.input=input;
    p.connectionRequirement=input?"required":"recommended";p.normalizedX=input?0.0:1.0;return p;
}
struct Invalid {ClassIssue issue;};
}
bool clusterContainsClassValue(const binding::TypeRef &type) {
    if(type.kind!=binding::TypeKind::Cluster)return false;
    return std::any_of(type.children.begin(),type.children.end(),[](const auto &child) {
        return child.kind==binding::TypeKind::Object || clusterContainsClassValue(child);
    });
}
bool draftHasClasses(const FrogDraftData &document) {
    if(!document.properties.classSource.classes.empty()||document.properties.classSource.member)return true;
    return std::any_of(document.diagramNodes.begin(),document.diagramNodes.end(),[](const auto &n){return n.classOperation.has_value();});
}
CapturedClassProgram captureDraftClassProgram(const FrogDraftData &document,std::string_view uri,const DraftDependencyResolver &resolver) {
    std::vector<ClassDependencyRoot> roots;
    for(std::size_t i=0;i<document.properties.classSource.classes.size();++i)
        roots.push_back({std::string(uri),"/classes/"+std::to_string(i),document.properties.classSource.classes[i]});
    for(const auto &node:document.diagramNodes)if(node.classOperation)
        roots.push_back({std::string(uri),"/diagram/"+node.id+"/call/class_operation/class",node.classOperation->owner});
    return captureClassProgram(roots,resolver);
}
std::optional<std::vector<DiagramCallPort>> classOperationPorts(const ClassSourceOperation &operation,
    const CapturedClassProgram &program,ClassIssue *issue) {
    const auto fail=[&](std::string code,std::string message)->std::optional<std::vector<DiagramCallPort>> {
        if(issue)*issue={std::move(code),operation.owner.id,"/call/class_operation",std::move(message),{}};return {};
    };
    if(!program.accepted())return fail("class.program_unavailable","The class/member closure has not been admitted.");
    const auto *owner=program.classes.hierarchy->findClass(operation.owner.id);
    if(!owner||owner->revision!=operation.owner.revision)return fail("class.dependency_identity","The class definition identity or revision differs.");
    std::vector<DiagramCallPort> ports;
    switch(operation.kind) {
    case ClassOperationKind::Default:ports.push_back(port("value",classType(owner->id),false));break;
    case ClassOperationKind::ReadField:
    case ClassOperationKind::WriteField: {
        const auto *value=field(*owner,operation.memberId);
        if(!value)return fail("class.field_missing","The selected declaring class has no such private field.");
        const bool update=operation.kind==ClassOperationKind::WriteField;
        ports={port("object",classType(owner->id),true),port("value",value->type.canonical(),update)};
        if(update)ports.push_back(port("updated",classType(owner->id),false));break;
    }
    case ClassOperationKind::StaticCall:
    case ClassOperationKind::ParentCall:
    case ClassOperationKind::DynamicCall: {
        const ClassCallTarget target{owner->id,operation.memberId};
        const auto *method=program.classes.hierarchy->findMethod(target);
        if(!method)return fail("class.method_missing","The selected class has no such method declaration.");
        const auto expected=operation.kind==ClassOperationKind::DynamicCall?ClassDispatch::Dynamic:ClassDispatch::Static;
        if (operation.kind == ClassOperationKind::ParentCall) {
            if (!program.classes.hierarchy->parentImplementation(target))
                return fail("class.parent_call_context", "Call Parent requires a declared override.");
        } else if(method->dispatch!=expected||(expected==ClassDispatch::Dynamic&&method->overrides))
            return fail("class.dispatch_mode","The call must name the original slot and its declared dispatch mode.");
        const auto *actual = program.findMember(target);
        for(const auto &p:method->ports) {
            auto boundary=port(p.publicPortId,p.kind==ClassPortKind::Object?classType(owner->id):p.dataType.canonical(),p.input);
            boundary.label=p.slot;
            if (actual && actual->document) {
                for (const auto &object : actual->document->widgets.objects()) if (object.widget) {
                    const auto &w = *object.widget;
                    if ((p.input ? w.publicInputId : w.publicOutputId) != p.publicPortId) continue;
                    if (w.interfaceMapSlotId) boundary.interfaceMapSlotId = *w.interfaceMapSlotId;
                    if (w.interfaceConnectionRequirement) boundary.connectionRequirement = *w.interfaceConnectionRequirement;
                    if (!w.label.empty()) boundary.label = w.label;
                    break;
                }
            }
            ports.push_back(std::move(boundary));
        }
        break;
    }
    }
    std::size_t inputs=0,outputs=0;for(const auto &p:ports)(p.input?inputs:outputs)++;
    std::size_t in=0,out=0;for(auto &p:ports)p.normalizedY=double(p.input?++in:++out)/double(1+(p.input?inputs:outputs));
    return ports;
}

DraftClassProjection projectDraftClassOperations(const FrogDraftData &authored,const Json &original,
    const CapturedClassProgram &program,std::string_view uri,std::string_view digest,const DraftDependencyResolver &dependencies,bool root) {
    DraftClassProjection result;result.document=authored;
    if(!program.accepted()) {
        result.issues=program.classes.issues;result.issues.insert(result.issues.end(),program.issues.begin(),program.issues.end());return result;
    }
    const auto &hierarchy=*program.classes.hierarchy;
    const auto caller=program.attributeMember(uri,digest);
    const auto path=[&](std::string_view id){
        const auto generated = result.generatedFrom.find(std::string(id));
        if (generated != result.generatedFrom.end()) id = generated->second;
        const auto *diagram=original.member("diagram");return diagram?nodePath(*diagram,id):std::string{};
    };
    const auto wirePath=[&](std::string_view id){const auto *diagram=original.member("diagram");return diagram?nodePath(*diagram,id,"/diagram",true):std::string{};};
    const auto refuse=[&](std::string code,std::string message,std::string pointer,std::string classId={}) {
        throw Invalid{{std::move(code),std::move(classId),std::move(pointer),std::move(message),std::string(uri)}};
    };
    try {
        // Every authored location still resolves to the same frozen definition.
        // An ID copied beside a different path is not dependency attestation.
        std::vector<ClassDependencyRoot> roots;
        for(std::size_t i=0;i<authored.properties.classSource.classes.size();++i)
            roots.push_back({std::string(uri),"/classes/"+std::to_string(i),authored.properties.classSource.classes[i]});
        for(const auto &node:authored.diagramNodes)if(node.classOperation)
            roots.push_back({std::string(uri),path(node.id)+"/call/class_operation/class",node.classOperation->owner});
        if(!roots.empty()) {
            ClassDefinitions metadata;
            const auto local=class_detail::declarations(roots,dependencies,metadata);
            if(!local.issues.empty())throw Invalid{local.issues.empty()?ClassIssue{"class.closure_required",{},"/classes","Missing declared class closure.",std::string(uri)}:local.issues.front()};
            for(const auto &definition:local.definitions) {
                const auto found=std::find_if(program.classes.definitions.begin(),program.classes.definitions.end(),[&](const auto &d){return d.identity==definition.identity;});
                if(found==program.classes.definitions.end()||found->canonicalUri!=definition.canonicalUri||found->sha256!=definition.sha256)
                    refuse("class.dependency_changed","A member references a different class definition than the root's frozen closure.","/classes",definition.identity);
            }
        }
        if(authored.properties.classSource.member) {
            const auto &m=*authored.properties.classSource.member;
            if(!caller||*caller!=ClassCallTarget{m.classId,m.methodId})
                refuse("class.member_unattributed","Private access requires the actual member URI and bytes captured from its .fclass declaration.","/class_member",m.classId);
        }
        const auto declaration=authored.declaredInterface?inspectFrogDraftInterface(*authored.declaredInterface):FrogDraftInterfaceInspection{};
        const auto *panel=original.member("frontPanel");
        const auto *panelWidgets=panel?panel->member("widgets"):nullptr;
        std::set<std::string,std::less<>> defaultObjectControls;
        for(const auto &object:authored.widgets.objects())if(object.widget) {
            const auto schema=binding::widgetType(*object.widget);
            if(schema.type.kind!=TypeKind::Object && !clusterContainsClassValue(schema.type))continue;
            const auto &widget=*object.widget;
            // An empty class control with no instance data denotes the declared
            // class default. Never treat a serialized Variant as an object.
            const auto *definition=schema.type.kind==TypeKind::Object?hierarchy.findClass(schema.type.name):nullptr;
            if(root && definition && definition->fields.empty() && !definition->parent &&
               widget.role=="control" && widget.classId=="frog.widgets.variant_control" &&
               !widget.publicInputId && !widget.publicOutputId && !widget.initialValue && !widget.defaultData &&
               panelWidgets && panelWidgets->type==Json::Type::Array) {
                const auto source=std::find_if(panelWidgets->array.begin(),panelWidgets->array.end(),[&](const auto &item){
                    const auto *id=item.member("id");
                    return id && id->type==Json::Type::String && id->string==object.id;
                });
                if(source!=panelWidgets->array.end()) {
                    const auto *props=source->member("props");
                    if(!source->member("state") && (!props || (!props->member("variant.payload") && !props->member("data.default")))) {
                        defaultObjectControls.insert(object.id);
                        continue;
                    }
                }
            }
            const auto bound=std::find_if(declaration.ports.begin(),declaration.ports.end(),[&](const auto &p){
                const auto &id=p.input?widget.publicInputId:widget.publicOutputId;
                // Interface type expressions identify Enum domains and representations.
                // Their labels and values come from the actual bound widget.
                return id && *id==p.id && schema.valid() && schema.type.known() &&
                    schema.type.canonical()==p.parsedType.type.canonical();
            });
            if((root && !caller)||bound==declaration.ports.end())refuse("class.object_factory_required",
                "Entry objects require a checked default-object operation; an object interface carrier requires an actual caller.","/frontPanel/"+object.id,schema.type.name);
            if (root && bound->input && definition)
                defaultObjectControls.insert(object.id);
        }
        for(const auto &node:authored.diagramNodes)if(node.classOperation) {
            const auto &op=*node.classOperation;const auto at=path(node.id);
            const auto *diagram=original.member("diagram");const auto *raw=diagram?rawNode(*diagram,node.id):nullptr;
            const auto *call=raw?raw->member("call"):nullptr;
            if(!call||call->type!=Json::Type::Object)refuse("class.source_invalid","The exact class operation source is absent.",at);
            for(const auto &[key,_]:call->object)if(key!="document_path"&&key!="document_title"&&key!="icon_svg"&&key!="ports"&&key!="class_operation")
                refuse("class.source_unknown_field","This call field has no class-operation contract.",at+"/call/"+key);
            const auto *rawPorts=call->member("ports");
            if(!rawPorts||rawPorts->type!=Json::Type::Array||rawPorts->array.size()!=node.callPorts.size())
                refuse("class.connector_invalid","The raw connector contains invalid or duplicated ports.",at+"/call/ports");
            std::set<std::string> rawIds;
            for(const auto &p:rawPorts->array) {
                if(p.type!=Json::Type::Object)refuse("class.connector_invalid","A connector entry must be an object.",at+"/call/ports");
                for(const auto &[key,_]:p.object)if(key!="id"&&key!="source_port_id"&&key!="interface_map_slot"&&key!="label"&&key!="value_type"&&key!="direction"&&key!="connection_requirement"&&key!="normalized_x"&&key!="normalized_y")
                    refuse("class.source_unknown_field","This connector field has no class-operation contract.",at+"/call/ports/"+key);
                const auto *id=p.member("id"),*direction=p.member("direction");
                if(!id||id->type!=Json::Type::String||!rawIds.insert(id->string).second||!direction||direction->type!=Json::Type::String||
                    (direction->string!="input"&&direction->string!="output"))
                    refuse("class.connector_invalid","Stable connector IDs and exact directions are required.",at+"/call/ports");
            }
            if(node.kind!="frog_call"||node.polymorphicFrogSelection||!node.callDocumentPath.empty())
                refuse("class.operation_owner","A class operation is distinct from a file call or signature-polymorphic family.",at,op.owner.id);
            ClassIssue issue;const auto expected=classOperationPorts(op,program,&issue);
            if(!expected)refuse(issue.code,issue.message,at+"/call/class_operation",op.owner.id);
            const bool methodCall = op.kind == ClassOperationKind::StaticCall ||
                op.kind == ClassOperationKind::DynamicCall || op.kind == ClassOperationKind::ParentCall;
            if (!methodCall && expected->size() != node.callPorts.size())
                refuse("class.connector_stale","The class operation connector is incomplete.",at+"/call/ports",op.owner.id);
            // A saved call is a projection. Refresh additions and unconnected removals
            // by stable ID only. Never redirect a wire or accept a substituted source.
            for (const auto &saved : node.callPorts) {
                const auto p = std::find_if(expected->begin(), expected->end(),
                    [&](const auto &q){ return q.id == saved.id; });
                const bool wired = std::any_of(authored.diagramEdges.begin(), authored.diagramEdges.end(),
                    [&](const auto &e) { return (e.from.nodeId == node.id && e.from.portId == saved.id) ||
                        (e.to.nodeId == node.id && e.to.portId == saved.id); });
                if (saved.sourcePortId != saved.id || ((!methodCall || wired) &&
                    (p == expected->end() || saved.input != p->input || saved.valueType != p->valueType)))
                    refuse("class.connector_stale","Missing or incompatible connector port '" + saved.id + "'.",
                        at+"/call/ports",op.owner.id);
            }
            if(op.kind==ClassOperationKind::ReadField||op.kind==ClassOperationKind::WriteField) {
                if(!caller||!hierarchy.canAccessField(*caller,op.owner.id,op.memberId))
                    refuse("class.private_access","Only an actual method of the declaring class may directly access its private field.",at+"/call/class_operation/member_id",op.owner.id);
            } else if (op.kind == ClassOperationKind::ParentCall) {
                if (!caller || *caller != ClassCallTarget{op.owner.id,op.memberId})
                    refuse("class.parent_call_context", "Call Parent belongs to the body of the overriding method.", at, op.owner.id);
            } else if(op.kind==ClassOperationKind::StaticCall||op.kind==ClassOperationKind::DynamicCall) {
                if(!hierarchy.canAccess(caller,{op.owner.id,op.memberId}))
                    refuse("class.method_access","The caller is outside the method's declared scope.",at+"/call/class_operation/member_id",op.owner.id);
            }
        }
        const auto memberWidgets=static_cast<FrogWidgetDataView>(authored.widgets).withClassMember(caller ? &*caller : nullptr);
        binding::TypeResolver resolver(authored.diagramNodes,authored.diagramEdges,memberWidgets,{},&hierarchy);
        std::set<std::string,std::less<>> memberByName;
        for(auto &node:result.document.diagramNodes) {
            if(!isClusterByName(node.type))continue;
            const auto incoming=std::find_if(authored.diagramEdges.begin(),authored.diagramEdges.end(),[&](const auto &edge) {
                return edge.to.nodeId==node.id && edge.to.portId=="cluster";
            });
            if(incoming==authored.diagramEdges.end())continue;
            const auto rail=resolver.resolveSource(*incoming).resolution;
            if(rail.type.kind!=TypeKind::Object)continue;
            const auto schema=resolver.byNameFieldSchema(rail);
            if(!schema.accepted() || !caller)
                refuse("class.object_operation_required","A private field requires an actual method of its declaring class.",wirePath(incoming->id));
            std::vector<std::vector<std::string>> physicalPaths;
            for(unsigned row=0;row<clusterFunctionCount(node);++row) {
                auto ids=clusterRecordFieldIdPath(node,schema.type,row);
                if(ids.empty())refuse("class.field_missing","Select an existing private field for this row.",path(node.id));
                const auto slot=hierarchy.privateRecordSlot(*caller,rail.type.name,ids.front());
                if(!slot)refuse("class.private_access","The method cannot access this private field.",path(node.id));
                ids.front()=*slot;
                physicalPaths.push_back(std::move(ids));
            }
            node.clusterFieldIdPaths=std::move(physicalPaths);
            memberByName.insert(node.id);
        }
        std::map<std::string, TypeRef, std::less<>> objectProperties;
        std::size_t propertyRows = 0;
        for (const auto &node : authored.diagramNodes) {
            if (!node.applicationControl || node.applicationControl->kind != ApplicationControlKind::Property) continue;
            const auto receiver = resolver.resolveInRegion({node.id, "reference_in"},
                node.diagramOwnerStructureId, node.diagramOwnerRegionId);
            if (receiver.resolution.accepted() && receiver.resolution.type.kind == TypeKind::Object) {
                propertyRows += node.applicationControl->properties.size();
                objectProperties.emplace(node.id, receiver.resolution.type);
            }
        }
        const auto permissible=[&](const DiagramEdgeEndpoint &endpoint,const TypeRef &nominal) {
            const auto n=std::find_if(authored.diagramNodes.begin(),authored.diagramNodes.end(),[&](const auto &v){return v.id==endpoint.nodeId;});
            if(n==authored.diagramNodes.end())return false;
            if(n->kind=="frog_call"||n->kind=="widget_value"||n->type=="frog.studio.structures.select")return true;
            if(memberByName.contains(n->id))return true;
            if (objectProperties.contains(n->id))
                return endpoint.portId == "reference_in" || endpoint.portId == "reference_out";
            if(clusterContainsClassValue(nominal)) {
                if(n->type=="frog.studio.cluster.constant" && endpoint.portId=="value")return true;
                if((n->type=="frog.studio.cluster.bundle_by_name" || n->type=="frog.studio.cluster.unbundle_by_name") &&
                   (endpoint.portId=="cluster" || endpoint.portId=="result")) {
                    // Resolve each selection before lowering. A private field inside
                    // an Object cannot become a selectable field of its carrier.
                    for(unsigned row=0;row<clusterFunctionCount(*n);++row)
                        if(!clusterSelectedField(*n,nominal,row))return false;
                    return true;
                }
            }
            return isDiagramStructureNodeType(n->type)&&endpoint.portId.starts_with("tunnel:");
        };
        for(const auto &edge:authored.diagramEdges) {
            const auto from=resolver.resolveSource(edge),to=resolver.resolveInRegion(edge.to,edge.diagramOwnerStructureId,edge.diagramOwnerRegionId);
            const bool object=from.resolution.type.kind==TypeKind::Object||to.resolution.type.kind==TypeKind::Object;
            if(!object && !clusterContainsClassValue(from.resolution.type) && !clusterContainsClassValue(to.resolution.type))continue;
            if(!object && (!from.complete || !from.resolution.accepted()))
                refuse("class.object_connection","A Cluster's nominal fields require a complete producer.",wirePath(edge.id));
            if(!permissible(edge.from,from.resolution.type)||!permissible(edge.to,to.resolution.type))refuse("class.object_operation_required",
                "An object's private transport cannot be inspected or forged by a Cluster or reference operation.",wirePath(edge.id));
            // File-call type expressions omit Enum labels and values. The composed
            // call validator checks the producer against the frozen callee widget.
            const auto target=std::find_if(authored.diagramNodes.begin(),authored.diagramNodes.end(),
                [&](const auto &node){return node.id==edge.to.nodeId;});
            if(!object && target!=authored.diagramNodes.end() && target->kind=="frog_call" &&
               !target->classOperation && !target->callDocumentPath.empty()) {
                if(!to.resolution.accepted() || from.resolution.type.canonical()!=to.resolution.type.canonical())
                    refuse("subfrog.interface.type_mismatch","The file-call connector and its producer have different nominal types.",wirePath(edge.id));
                continue;
            }
            const auto connection=resolver.connection(edge);
            if(!connection.accepted())refuse(connection.code.empty()?"class.object_connection":connection.code,connection.message,wirePath(edge.id));
        }
        std::set<std::string> ids;
        for(const auto &n:authored.diagramNodes)ids.insert(n.id);
        for(const auto &e:authored.diagramEdges)ids.insert(e.id);
        for(const auto &o:authored.widgets.objects())ids.insert(o.id);
        const auto fresh=[&](std::string_view origin,std::string_view role,std::string_view identity) {
            const auto id="__class_"+hashing::sha256Hex(std::string(origin)+":"+std::string(role)+":"+std::string(identity));
            if(!ids.insert(id).second)refuse("class.generated_identity","A compiler-generated identity collided with source state.",path(origin));
            const auto prior = result.generatedFrom.find(std::string(origin));
            result.generatedFrom.emplace(id, prior == result.generatedFrom.end() ? std::string(origin) : prior->second);
            return id;
        };
        // The same nominal object occurs on both sides of each call and on
        // every case tunnel. Its physical schema belongs to this closure.
        std::map<std::string, ClassRecordLayout, std::less<>> layouts;
        const auto layoutFor = [&](const std::string &name) -> const ClassRecordLayout & {
            auto [entry, inserted] = layouts.try_emplace(name);
            if (inserted) {
                auto layout = hierarchy.recordLayout(name);
                if (!layout) refuse("class.layout_unavailable", "The nominal object has no admitted closed value layout.", "/diagram", name);
                entry->second = std::move(*layout);
            }
            return entry->second;
        };
        const auto lowerValue=[&](auto &self,TypeRef &type) -> void {
            if(type.kind==TypeKind::Object) {
                type = layoutFor(type.name).schema;
            } else if(type.kind==TypeKind::Cluster) {
                for(auto &field:type.children)self(self,field);
            }
        };
        const auto physical=[&](std::string &expression) {
            auto type=binding::parseType(expression);
            if(type.valid()&&(type.type.kind==TypeKind::Object||clusterContainsClassValue(type.type))) {
                lowerValue(lowerValue,type.type);
                expression=type.type.canonical();
            }
        };
        // Resolve inferred Select/tunnel types before replacing nominal rails.
        for(auto &node:result.document.diagramNodes) {
            if(node.type=="frog.studio.structures.select") {
                const auto type=resolver.resolve({node.id,"result"});
                if(type.resolution.type.kind==TypeKind::Object)node.valueType=type.resolution.type.canonical();
            }
            physical(node.valueType);for(auto &p:node.callPorts)physical(p.valueType);
            for(auto &t:node.caseStructureTunnels)physical(t.valueType);
        }
        const auto lowerWidget=[&](auto &self,WidgetInstance &widget) -> void {
            const auto nominal=binding::widgetType(widget);
            if(nominal.valid()&&nominal.type.kind==TypeKind::Object) {
                const auto &old=widget;const auto layout=hierarchy.recordLayout(nominal.type.name);
                ClassIssue issue;
                std::optional<WidgetInstance> value;
                if(layout && defaultObjectControls.contains(old.instanceId)) {
                    const auto initial=hierarchy.defaultRecord(nominal.type.name,*layout);
                    if(!initial)refuse("class.default_invalid","The control's declared object default cannot be realized.","/frontPanel/"+old.instanceId,nominal.type.name);
                    value=makeClassValueWidget(layout->schema,*initial,old.instanceId,true,&issue);
                } else if(layout) {
                    value=makeClassPortCarrier(layout->schema,old.instanceId,old.role=="control",&issue);
                }
                if(!value)refuse("class.carrier_unavailable",issue.message,"/frontPanel/"+widget.instanceId,nominal.type.name);
                value->bounds=old.bounds;value->label=old.label;value->publicInputId=old.publicInputId;value->publicOutputId=old.publicOutputId;
                value->interfaceMapSlotId=old.interfaceMapSlotId;value->interfaceConnectionRequirement=old.interfaceConnectionRequirement;
                value->defaultData=serializeArrayElementWidget(*value);widget=std::move(*value);
            } else if(nominal.valid() && clusterContainsClassValue(nominal.type)) {
                auto *container=clusterContainerState(widget);
                if(!container)refuse("class.carrier_unavailable","Missing Cluster field model.","/frontPanel/"+widget.instanceId);
                for(auto &field:container->elements)if(field.widget)self(self,*field.widget);
                widget.valueType=binding::widgetType(widget).type.canonical();
                widget.defaultData=serializeArrayElementWidget(widget);
            }
        };
        for(auto &o:result.document.widgets.mutableObjects())if(o.widget) {
            const auto nominal=binding::widgetType(*o.widget);
            if(!nominal.valid() || (nominal.type.kind!=TypeKind::Object && !clusterContainsClassValue(nominal.type)))continue;
            lowerWidget(lowerWidget,*o.widget);
            for(auto &node:result.document.diagramNodes)if(node.kind=="widget_value"&&node.widgetId==o.id) {
                node.type=o.widget->valueType;node.valueType=o.widget->valueType;
            }
        }
        if(result.document.declaredInterface) {
            const auto declaration=inspectFrogDraftInterface(*result.document.declaredInterface);
            for(const auto &p:declaration.ports)if(p.parsedType.type.kind==TypeKind::Object || clusterContainsClassValue(p.parsedType.type)) {
                auto type=p.typeExpression;physical(type);std::string why;
                if(!result.document.declaredInterface->editPortForAuthoring(p.id,p.input,p.typeExpression,p.input,type,std::nullopt,&why))
                    refuse("class.connector_projection",why,p.sourcePath);
            }
        }
        std::vector<DiagramNode> extra;std::vector<DiagramEdge> wires;
        const auto remap=[&](const std::string &node,std::string_view old,std::string_view next,bool input) {
            for(auto &edge:result.document.diagramEdges) {
                auto &endpoint=input?edge.to:edge.from;
                if(endpoint.nodeId==node&&endpoint.portId==old)endpoint.portId=next;
            }
        };
        const auto literal=[&](const auto &self,DiagramNode node,const TypeRef &type,const Json &value,const std::string &origin)->void {
            node.kind="primitive";node.classOperation.reset();node.callPorts.clear();node.callDocumentPath.clear();node.valueType=type.canonical();
            if(type.kind==TypeKind::Cluster) {
                node.type="frog.studio.cluster.constant";node.clusterConstantCollapsed=true;
                const auto parent=node.id;
                const auto structure=node.diagramOwnerStructureId;
                const auto region=node.diagramOwnerRegionId;
                extra.push_back(std::move(node));
                for(std::size_t i=0;i<type.children.size();++i) {
                    const auto *v=value.member(type.fieldIds[i]);if(!v)refuse("class.default_invalid","A private default field is absent.",path(origin));
                    DiagramNode child;child.id=fresh(origin,"default_field",parent+":"+type.fieldIds[i]);
                    child.constantOwnerNodeId=parent;child.constantFieldId=type.fieldIds[i];child.constantFieldOrder=static_cast<std::uint32_t>(i);
                    child.diagramOwnerStructureId=structure;
                    child.diagramOwnerRegionId=region;
                    child.label=type.fieldIds[i];
                    self(self,std::move(child),type.children[i],*v,origin);
                }
            } else if(type.kind==TypeKind::Enum||type.kind==TypeKind::Array) {
                ClassIssue issue;
                const auto widget=makeClassValueWidget(type,value,node.id,true,&issue);
                if(!widget)refuse("class.default_invalid",issue.message,path(origin));
                const auto id=node.id;
                std::vector<DiagramNode> constant;
                constant.push_back(std::move(node));
                std::string reason;
                if(!installTypeDefinitionConstantWidget(constant,id,*widget,&reason))
                    refuse("class.default_invalid",reason,path(origin));
                extra.push_back(std::move(constant.front()));
            } else {
                if(type.name=="bool"){node.type=value.boolean?"frog.studio.boolean.true_constant":"frog.studio.boolean.false_constant";node.text=value.boolean?"true":"false";}
                else if(type.name=="string"){node.type="frog.studio.string.constant";node.text=value.string;}
                else if(type.name=="path"){node.type="frog.studio.path.constant";node.text=value.string;}
                else if(type.name=="variant"){node.type="frog.studio.variant.constant";node.text=cj::encode(value);}
                else if(type.name=="timestamp") {
                    const auto widget=makeClassValueWidget(type,value,node.id,true);
                    if(!widget)refuse("class.default_invalid","The Timestamp default has no exact native value.",path(origin));
                    node.type="frog.studio.timestamp.constant";node.text=widget->initialValue.value_or("0");
                } else if(type.kind==TypeKind::Map||type.kind==TypeKind::Set) {
                    const auto data=readCollectionData(type,value);
                    auto state=data?makeCollectionState(*data):std::nullopt;
                    if(!state)refuse("class.default_invalid","The Collection default has no exact native value.",path(origin));
                    node.type=type.kind==TypeKind::Map?"frog.studio.collection.map.constant":"frog.studio.collection.set.constant";
                    node.collectionConstant=std::move(*state);
                }
                else{node.type="frog.studio.numeric.numeric_constant";node.text=value.string;}
                extra.push_back(std::move(node));
            }
        };
        std::set<std::string> replaced;
        if (!objectProperties.empty()) {
            using PortKey = std::pair<std::string, std::string>;
            std::map<PortKey, DiagramEdgeEndpoint> inputs, outputs;
            std::map<PortKey, std::vector<const DiagramEdge *>> incoming;
            std::set<std::string, std::less<>> errorConsumers;
            for (const auto &edge : authored.diagramEdges) {
                if (objectProperties.contains(edge.to.nodeId)) incoming[{edge.to.nodeId, edge.to.portId}].push_back(&edge);
                if (edge.from.portId == "error_out" && objectProperties.contains(edge.from.nodeId))
                    errorConsumers.insert(edge.from.nodeId);
            }
            // Read only from authored. Emit straight into the execution copy
            // in row order, without staging and moving a second node vector.
            auto &calls = result.document.diagramNodes;
            calls.reserve(calls.size() + std::min<std::size_t>(propertyRows, 1024));
            std::vector<DiagramEdge> dependencies;
            dependencies.reserve(propertyRows);
            // At most two signatures (read and write) in this immutable scope.
            // Neither the object nor the field value belongs to the signature.
            struct RecentAccessor {
                std::string_view receiver, member;
                std::optional<ClassPropertyAccessor> accessor;
            };
            RecentAccessor lastRead, lastWrite;
            for (const auto &node : authored.diagramNodes) {
                const auto nominal = objectProperties.find(node.id);
                if (nominal == objectProperties.end()) continue;
                const auto at = path(node.id) + "/studio_application_control/properties";
                const auto source = [&](std::string_view input) -> std::optional<DiagramEdgeEndpoint> {
                    const auto found = incoming.find({node.id, std::string(input)});
                    if (found == incoming.end()) return {};
                    std::optional<DiagramEdgeEndpoint> signal;
                    for (const auto *edge : found->second) {
                        if (edge->diagramOwnerStructureId != node.diagramOwnerStructureId ||
                            edge->diagramOwnerRegionId != node.diagramOwnerRegionId)
                            refuse("class.property_input", "A property input must be wired in its own region.", at);
                        if (signal) refuse("class.property_input", "A property input requires a single producer.", at);
                        signal = edge->from;
                    }
                    return signal;
                };
                auto object = source("reference_in");
                auto error = source("error_in");
                if (!object) refuse("class.property_receiver", "A Property Node requires a wired class object.", at);
                if (node.applicationControl->properties.empty())
                    refuse("class.property_missing", "Select a published class property.", at, nominal->second.name);
                const auto link = [&](const DiagramEdgeEndpoint &from, DiagramEdgeEndpoint to) {
                    DiagramEdge edge;
                    edge.id = fresh(node.id, "property_wire", to.nodeId + ":" + to.portId);
                    edge.from = from;
                    edge.to = std::move(to);
                    edge.diagramOwnerStructureId = node.diagramOwnerStructureId;
                    edge.diagramOwnerRegionId = node.diagramOwnerRegionId;
                    dependencies.push_back(std::move(edge));
                };
                const auto defaultError = [&]() -> DiagramEdgeEndpoint {
                    const auto type = resolver.resolveInRegion({node.id, "error_in"},
                        node.diagramOwnerStructureId, node.diagramOwnerRegionId).resolution.type;
                    auto noError = cj::object();
                    Json code;
                    code.type = Json::Type::Number;
                    code.string = "0";
                    noError.object = {{"status", cj::boolean(false)}, {"code", std::move(code)}, {"source", cj::string("")}};
                    DiagramNode value;
                    value.id = fresh(node.id, "property_default", "error");
                    value.diagramOwnerStructureId = node.diagramOwnerStructureId;
                    value.diagramOwnerRegionId = node.diagramOwnerRegionId;
                    const DiagramEdgeEndpoint endpoint{value.id, "value"};
                    literal(literal, std::move(value), type, noError, node.id);
                    return endpoint;
                };
                std::set<std::string> rows;
                for (std::size_t index = 0; index < node.applicationControl->properties.size(); ++index) {
                    const auto &row = node.applicationControl->properties[index];
                    const auto rowPath = at + "/" + std::to_string(index);
                    if (row.id.empty() || !rows.insert(row.id).second)
                        refuse("class.property_row_identity", "Property row identities must be unique and stable.", rowPath);
                    const bool write = row.mode == ApplicationControlPropertyMode::Write;
                    auto &recent = write ? lastWrite : lastRead;
                    if (!recent.accessor || recent.receiver != nominal->second.name || recent.member != row.memberId) {
                        ClassIssue issue;
                        recent.accessor = hierarchy.propertyAccessor(nominal->second.name, row.memberId, write, &issue);
                        if (!recent.accessor) refuse(issue.code, issue.message, rowPath + "/member_id", issue.classId);
                        recent.receiver = nominal->second.name;
                        recent.member = row.memberId;
                    }
                    const auto &accessor = recent.accessor;
                    const auto &target = accessor->target;
                    if (!hierarchy.canAccess(caller, target))
                        refuse("class.property_access", "Property '" + row.memberId + "' cannot call accessor '" +
                            target.methodId + "' from this member scope.", rowPath + "/member_id", target.classId);
                    const auto *owner = hierarchy.findClass(target.classId);
                    ClassSourceOperation operation;
                    operation.kind = accessor->method->dispatch == ClassDispatch::Dynamic
                        ? ClassOperationKind::DynamicCall : ClassOperationKind::StaticCall;
                    operation.owner = {owner->id, {}, owner->revision};
                    operation.memberId = target.methodId;
                    DiagramNode call;
                    call.id = fresh(node.id, "property_call", row.id);
                    call.kind = "frog_call";
                    call.type = "frog.studio.frog_call";
                    call.diagramOwnerStructureId = node.diagramOwnerStructureId;
                    call.diagramOwnerRegionId = node.diagramOwnerRegionId;
                    call.classOperation = std::move(operation);
                    const auto valuePort = applicationControlPropertyPortId(row.id);
                    if (write) {
                        if (!source(valuePort)) refuse("class.property_value_required", "The write accessor needs a value.", rowPath);
                        inputs.emplace(PortKey{node.id, valuePort}, DiagramEdgeEndpoint{call.id, accessor->value->publicPortId});
                    } else outputs.emplace(PortKey{node.id, valuePort}, DiagramEdgeEndpoint{call.id, accessor->value->publicPortId});
                    link(*object, {call.id, accessor->receiver->publicPortId});
                    if (accessor->updated) object = DiagramEdgeEndpoint{call.id, accessor->updated->publicPortId};
                    if (accessor->errorIn) {
                        if (!error) error = defaultError();
                        link(*error, {call.id, accessor->errorIn->publicPortId});
                        error = DiagramEdgeEndpoint{call.id, accessor->errorOut->publicPortId};
                    }
                    calls.push_back(std::move(call));
                }
                outputs.emplace(PortKey{node.id, "reference_out"}, *object);
                if (!error && errorConsumers.contains(node.id)) error = defaultError();
                if (error) outputs.emplace(PortKey{node.id, "error_out"}, *error);
                replaced.insert(node.id);
            }
            result.document.diagramEdges.insert(result.document.diagramEdges.end(),
                std::make_move_iterator(dependencies.begin()), std::make_move_iterator(dependencies.end()));
            std::erase_if(result.document.diagramEdges, [&](const auto &edge) {
                return objectProperties.contains(edge.to.nodeId) &&
                    (edge.to.portId == "reference_in" || edge.to.portId == "error_in");
            });
            for (auto &edge : result.document.diagramEdges) {
                if (objectProperties.contains(edge.to.nodeId)) {
                    const auto found = inputs.find({edge.to.nodeId, edge.to.portId});
                    if (found == inputs.end())
                        refuse("class.property_port", "The connection must target a write property row.", wirePath(edge.id));
                    edge.to = found->second;
                }
                std::set<PortKey> aliases;
                while (objectProperties.contains(edge.from.nodeId)) {
                    const PortKey key{edge.from.nodeId, edge.from.portId};
                    const auto found = outputs.find(key);
                    if (found == outputs.end() || !aliases.insert(key).second)
                        refuse("class.property_port", "The connection needs an available property output.", wirePath(edge.id));
                    edge.from = found->second;
                }
            }
        }
        // A projection owns one immutable class/member capture and one authenticated
        // caller. A method pointer identifies a single signature in that capture.
        // Never keep a plan or a port past this scope (even across same-ID edits).
        struct Dispatch {
            ClassDispatchPlan plan;
            std::map<std::string, const ClassDispatchArm *, std::less<>> byClass;
        };
        struct Connector {
            std::string uri, title;
            std::vector<DiagramCallPort> ports;
            std::map<std::string, std::string, std::less<>> publicIdBySlot;
        };
        std::map<const ClassMethod *, Dispatch> dispatches;
        std::map<std::pair<std::string, std::string>, Connector> connectors;
        const auto configureCall = [&](DiagramNode &call, const ClassCallTarget &target,
                                       const std::string &origin) -> const Connector & {
            auto [entry, freshConnector] = connectors.try_emplace({target.classId, target.methodId});
            auto &connector = entry->second;
            if (freshConnector) {
                const auto *actual = program.findMember(target);
                const auto *method = hierarchy.findMethod(target);
                if (!actual || !method)
                    refuse("class.member_unavailable", "The selected implementation has no actual captured member.", path(origin));
                connector.uri = actual->source.canonicalUri;
                connector.title = method->name;
                connector.ports.reserve(method->ports.size());
                for (const auto &p : method->ports) {
                    auto type = p.kind == ClassPortKind::Object ? classType(target.classId) : p.dataType.canonical();
                    physical(type);
                    auto boundary = port(p.publicPortId, std::move(type), p.input);
                    for (const auto &object : actual->document->widgets.objects()) if (object.widget) {
                        const auto &widget = *object.widget;
                        const auto &id = p.input ? widget.publicInputId : widget.publicOutputId;
                        if (id && *id == p.publicPortId) {
                            if (widget.interfaceMapSlotId) boundary.interfaceMapSlotId = *widget.interfaceMapSlotId;
                            if (widget.interfaceConnectionRequirement) boundary.connectionRequirement = *widget.interfaceConnectionRequirement;
                        }
                    }
                    connector.ports.push_back(std::move(boundary));
                    connector.publicIdBySlot.emplace(p.slot, p.publicPortId);
                }
            }
            call.kind = "frog_call";
            call.type = "frog.studio.frog_call";
            call.callDocumentPath = connector.uri;
            call.callDocumentTitle = connector.title;
            call.callPorts = connector.ports;
            call.polymorphicFrogSelection.reset();
            call.classOperation.reset();
            result.memberCalls.emplace(call.id, target);
            return connector;
        };
        const auto corresponding = [&](const Connector &connector, const ClassPort &slot,
                                       const std::string &origin) -> const std::string & {
            const auto found = connector.publicIdBySlot.find(slot.slot);
            if (found == connector.publicIdBySlot.end())
                refuse("class.override_signature", "An actual override lost its stable connector slot.", path(origin));
            return found->second;
        };
        std::map<std::string, std::string, std::less<>> literals;
        for (const auto &node : authored.diagramNodes)
            if (node.classOperation && node.classOperation->kind == ClassOperationKind::Default)
                literals.emplace(node.id, node.classOperation->owner.id);

        for(auto &node:result.document.diagramNodes)if(node.classOperation) {
            const auto op=*node.classOperation;const auto origin=node.id;
            node.classOperation.reset();
            if(op.kind==ClassOperationKind::Default) {
                const auto &layout = layoutFor(op.owner.id);
                const auto value = hierarchy.defaultRecord(op.owner.id, layout);
                if(!value)refuse("class.default_invalid","The concrete object's declared defaults cannot be realized.",path(origin));
                literal(literal,node,layout.schema,*value,origin);replaced.insert(origin);continue;
            }
            if(op.kind==ClassOperationKind::ReadField||op.kind==ClassOperationKind::WriteField) {
                const bool update=op.kind==ClassOperationKind::WriteField;
                const auto descriptor=hierarchy.lowerPrivateField(*caller,op.owner.id,op.memberId,update,path(origin));
                if(!descriptor)refuse("class.private_access","Private field lowering was refused.",path(origin));
                node.kind="primitive";node.type=update?"frog.studio.cluster.bundle_by_name":"frog.studio.cluster.unbundle_by_name";
                node.callPorts.clear();node.clusterFunctionTerminals=1;node.clusterFieldIdPaths=descriptor->fieldPaths;
                node.clusterFieldNames={op.memberId};remap(origin,"object","cluster",true);
                remap(origin,"value","element1",update);if(update)remap(origin,"updated","result",false);continue;
            }
            const ClassCallTarget declaration{op.owner.id,op.memberId};const auto *declared=hierarchy.findMethod(declaration);
            if(op.kind==ClassOperationKind::StaticCall){configureCall(node,declaration,origin);continue;}
            if (op.kind == ClassOperationKind::ParentCall) {
                const auto target = hierarchy.parentImplementation(declaration);
                if (!target) refuse("class.parent_call_context", "The overriding member has no ancestor implementation.", path(origin));
                const auto *parent = hierarchy.findMethod(*target);
                const auto translate = [&](DiagramEdgeEndpoint &endpoint, bool input) {
                    if (endpoint.nodeId != origin) return;
                    const auto from = std::find_if(declared->ports.begin(), declared->ports.end(),
                        [&](const auto &slot) { return slot.publicPortId == endpoint.portId && slot.input == input; });
                    if (from == declared->ports.end()) refuse("class.connector_stale", "Unknown override connector.", path(origin));
                    const auto to = std::find_if(parent->ports.begin(), parent->ports.end(),
                        [&](const auto &slot) { return slot.slot == from->slot; });
                    if (to == parent->ports.end()) refuse("class.override_signature", "Missing corresponding parent connector.", path(origin));
                    endpoint.portId = to->publicPortId;
                };
                for (auto &edge : result.document.diagramEdges) {
                    translate(edge.from,false);
                    translate(edge.to,true);
                }
                configureCall(node, *target, origin);
                continue;
            }
            auto [position, freshDispatch] = dispatches.try_emplace(declared);
            auto &dispatch = position->second;
            if (freshDispatch) {
                auto resolved = hierarchy.planDynamicCall(op.owner.id, declaration, caller, path(origin));
                if (!resolved)
                    refuse("class.dynamic_dispatch", "The original dynamic slot has no valid concrete implementations.", path(origin));
                dispatch.plan = std::move(*resolved);
                for (const auto &arm : dispatch.plan.arms) dispatch.byClass.emplace(arm.concreteClassId, &arm);
            }
            const auto *plan = &dispatch.plan;
            const auto receiver = std::find_if(declared->ports.begin(), declared->ports.end(),
                [](const auto &p) { return p.kind == ClassPortKind::Object && p.input; });
            const auto drivesReceiver = [&](const auto &e) {
                return e.to.nodeId == origin && e.to.portId == receiver->publicPortId;
            };
            const auto driver = std::find_if(result.document.diagramEdges.begin(), result.document.diagramEdges.end(), drivesReceiver);
            if (driver == result.document.diagramEdges.end())
                refuse("class.receiver_required", "Dynamic dispatch requires a real object producer.", path(origin));

            // Only a direct, immutable constructor proves the exact tag. Never
            // infer it from a nominal wire, FP default, selector or prior Run.
            const auto literalClass = literals.find(driver->from.nodeId);
            if (literalClass != literals.end() && driver->from.portId == "value" &&
                std::none_of(std::next(driver), result.document.diagramEdges.end(), drivesReceiver)) {
                const auto selected = dispatch.byClass.find(literalClass->second);
                if (selected == dispatch.byClass.end())
                    refuse("class.dynamic_dispatch", "The concrete class is outside the dispatch slot.", path(origin));
                const auto &target = selected->second->implementation;
                const auto &connector = configureCall(node, target, origin);
                // Translate once per endpoint. Two overrides may permute IDs.
                if (target != declaration) {
                    const auto translate = [&](DiagramEdgeEndpoint &endpoint, bool input) {
                        if (endpoint.nodeId != origin) return;
                        const auto slot = std::find_if(declared->ports.begin(), declared->ports.end(),
                            [&](const auto &p) { return p.input == input && p.publicPortId == endpoint.portId; });
                        if (slot == declared->ports.end())
                            refuse("class.connector_stale", "Unknown dynamic connector.", path(origin));
                        endpoint.portId = corresponding(connector, *slot, origin);
                    };
                    for (auto &edge : result.document.diagramEdges) {
                        translate(edge.from, false);
                        translate(edge.to, true);
                    }
                }
                continue;
            }

            DiagramNode selector;selector.id=fresh(origin,"discriminant",op.owner.id);selector.kind="primitive";
            selector.type="frog.studio.cluster.unbundle_by_name";selector.clusterFunctionTerminals=1;
            selector.clusterFieldIdPaths=plan->selector.fieldPaths;selector.clusterFieldNames={"Concrete type"};
            selector.diagramOwnerStructureId=node.diagramOwnerStructureId;selector.diagramOwnerRegionId=node.diagramOwnerRegionId;
            auto edge=*driver;edge.id=fresh(origin,"receiver",receiver->publicPortId);edge.to={selector.id,"cluster"};edge.bends.clear();wires.push_back(std::move(edge));
            edge={};edge.id=fresh(origin,"selector",op.owner.id);edge.from={selector.id,"element1"};edge.to={origin,"selector"};
            edge.diagramOwnerStructureId=node.diagramOwnerStructureId;edge.diagramOwnerRegionId=node.diagramOwnerRegionId;wires.push_back(std::move(edge));
            extra.push_back(std::move(selector));
            node.kind="primitive";node.type="frog.studio.structures.case_structure";node.callDocumentPath.clear();node.callPorts.clear();
            node.caseStructureSelectorValueType="u32";node.caseStructureRegions.clear();node.caseStructureTunnels.clear();
            for(const auto &p:declared->ports) {
                DiagramCaseStructureTunnel tunnel;tunnel.id=p.publicPortId;tunnel.valueType=p.kind==ClassPortKind::Object?classType(op.owner.id):p.dataType.canonical();physical(tunnel.valueType);
                tunnel.outputFromStructure=!p.input;tunnel.side=p.input?"left":"right";node.caseStructureTunnels.push_back(tunnel);
                remap(origin,p.publicPortId,p.input?diagram_identity::tunnelInputId(tunnel.id):diagram_identity::tunnelOutputId(tunnel.id),p.input);
            }
            for(std::size_t armIndex=0;armIndex<plan->arms.size();++armIndex) {
                const auto &arm=plan->arms[armIndex];
                const auto region="concrete_"+std::to_string(arm.discriminant);
                DiagramCaseStructureRegion r;r.id=region;r.title=arm.concreteClassId;
                // Object construction and field writes seal the finite tag
                // domain. The existing integer Case requires a default; its
                // remaining valid tag is this real member, not a witness or
                // an invented result. No authored U32/Record can enter here.
                r.isDefault=armIndex==0;
                if(!r.isDefault)r.matches.push_back({"integer_exact",std::to_string(arm.discriminant),{}, {}});
                node.caseStructureRegions.push_back(std::move(r));
                DiagramNode call;call.id=fresh(origin,"implementation",arm.concreteClassId);
                const auto &connector = configureCall(call, arm.implementation, origin);
                call.diagramOwnerStructureId=origin;call.diagramOwnerRegionId=region;
                for(const auto &p:declared->ports) {
                    const auto &publicId = corresponding(connector, p, origin);
                    DiagramEdge wire;wire.id=fresh(origin,"argument",arm.concreteClassId+":"+p.slot);
                    if(p.input){wire.from={origin,diagram_identity::tunnelOutputId(p.publicPortId)};wire.to={call.id,publicId};}
                    else{wire.from={call.id,publicId};wire.to={origin,diagram_identity::tunnelInputId(p.publicPortId)};}
                    wire.diagramOwnerStructureId=origin;wire.diagramOwnerRegionId=region;wires.push_back(std::move(wire));
                }
                extra.push_back(std::move(call));
            }
        }
        std::erase_if(result.document.diagramNodes,[&](const auto &node){return replaced.contains(node.id);});
        result.document.diagramNodes.insert(result.document.diagramNodes.end(),std::make_move_iterator(extra.begin()),std::make_move_iterator(extra.end()));
        result.document.diagramEdges.insert(result.document.diagramEdges.end(),std::make_move_iterator(wires.begin()),std::make_move_iterator(wires.end()));
        result.document.properties.classSource={};result.changed=true;
    } catch(const Invalid &failure){result.issues.push_back(failure.issue);result.document=authored;result.generatedFrom.clear();result.memberCalls.clear();result.changed=false;}
    return result;
}
}
