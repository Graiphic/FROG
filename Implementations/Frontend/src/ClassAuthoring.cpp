// SPDX-License-Identifier: Apache-2.0
#include "frog_native_engine/ClassAuthoring.hpp"
#include "ClassSignature.hpp"
#include "CanonicalJsonSupport.hpp"
#include "frog_native_engine/CollectionAuthoringState.hpp"
#include "frog_native_engine/TimestampSourceProjection.hpp"
#include "frog_native_engine/WidgetCatalog.hpp"
#include "frog_native_engine/WidgetBindingType.hpp"
#include "frog_native_engine/WidgetFamilyEngine.hpp"
#include "frog_native_engine/FrogDocumentWidgetValues.hpp"
#include "frog_native_engine/DraftInterfaceInspection.hpp"
#include "frog_native_engine/Sha256.hpp"
#include <algorithm>
#include <charconv>
#include <stdexcept>

namespace frog::native_engine {
namespace {
using binding::TypeRef;
using binding::TypeKind;
namespace cj = canonical_json;
WidgetInstance carrier(const TypeRef &type,const std::string &id,bool input,unsigned depth=0) {
    if(depth>32)throw std::runtime_error("Member connector type nesting exceeds32.");
    const bool collection=type.kind==TypeKind::Map||type.kind==TypeKind::Set;
    // An indicator may have a role definition without its own realization.
    // Start with the base widget and let the shared role owner convert it.
    const std::string_view classId =
        collection ? kCollectionWidgetClass :
        type.kind==TypeKind::Cluster ? "frog.widgets.cluster_control" :
        type.kind==TypeKind::Array ? "frog.widgets.array_control" :
        type.kind==TypeKind::Enum ? "frog.widgets.enum_control" :
        type.kind==TypeKind::Object || type.name=="variant" ? "frog.widgets.variant_control" :
        type.name=="bool" ? "frog.widgets.boolean_control" :
        type.name=="string" ? "frog.widgets.string_control" :
        type.name=="path" ? "frog.widgets.path_control" : "frog.widgets.numeric_control";
    const auto *entry=findWidgetCatalogEntryByClassId(classId);
    if(!entry)throw std::runtime_error("The native carrier widget is unavailable: "+std::string(classId));
    auto widget=makeWidgetData(id,*entry,{0,0,entry->defaultPreviewSize.width,entry->defaultPreviewSize.height});
    const auto role = input ? WidgetRole::Control : WidgetRole::Indicator;
    if (widget.role != widgetRoleName(role) && !setWidgetRole(widget,role))
        throw std::runtime_error("The native carrier cannot take the requested role: "+std::string(classId));
    // The Enum widget declares a choice item. Its complete nominal type is
    // resolved from the domain, representation and items below.
    if (type.kind != TypeKind::Enum) widget.valueType=type.canonical();
    widget.label=id;
    if(type.kind==TypeKind::Cluster) {
        auto &state=widget.clusterContainer.emplace();
        for(std::size_t i=0;i<type.children.size();++i) {
            auto child=carrier(type.children[i],id+".field."+std::to_string(i),input,depth+1);
            child.label=type.fieldNames.size()==type.children.size()?type.fieldNames[i]:type.fieldIds[i];
            state.elements.push_back({type.fieldIds[i],child.label,static_cast<std::uint32_t>(i),std::make_shared<WidgetInstance>(std::move(child))});
        }
    } else if(type.kind==TypeKind::Array && type.children.size()==1) {
        const auto child=carrier(type.children.front(),id+".element",input,depth+1);
        if(!setArrayElementTemplate(widget,child))throw std::runtime_error("The class Array cannot use its element model.");
        static_cast<void>(setArrayRank(widget,static_cast<std::uint32_t>(type.rank)));
        const auto size=minimumArrayBoundsForVisibleCounts(widget);
        widget.bounds.width=size.width;widget.bounds.height=size.height;
    } else if(type.kind==TypeKind::Enum && type.children.size()==1 && !type.choices.empty()) {
        static_cast<void>(setEnumRepresentationKind(widget,type.children.front().name));
        widget.enumDomainId=type.name;
        widget.ringItems.clear();
        for(const auto &choice:type.choices)
            widget.ringItems.push_back({choice.label,choice.value,choice.disabled,choice.id,choice.visible});
        widget.numericValue=static_cast<double>(type.choices.front().value);
        widget.initialValue=type.choices.front().id;
    } else if(collection) {
        auto state=makeEmptyCollectionState(type);
        if(!state)throw std::runtime_error("The class collection cannot use its exact typed model.");
        widget.collection=std::move(*state);
    } else if(type.kind==TypeKind::Primitive) {
        if(type.name=="bool"){widget.booleanValue=false;widget.initialValue="false";}
        else if(type.name=="string"||type.name=="path"||type.name=="variant")widget.initialValue="";
        else if(type.integer()) {
            static_cast<void>(setNumericRepresentationKind(widget,type.name));
            if(!setWidgetNumericIntegerValueLexeme(widget,"0"))throw std::runtime_error("The exact native connector carrier refused its integer type.");
        } else if(type.name=="f64"||type.name=="f32"||type.name=="timestamp") {
            static_cast<void>(setNumericRepresentationKind(widget,type.name));
            if(!setWidgetNumericValue(widget,0))throw std::runtime_error("The native connector carrier refused its numeric type.");
        } else throw std::runtime_error("This method connector type has no admitted native carrier.");
    } else if(type.kind!=TypeKind::Object)throw std::runtime_error("This method connector type has no admitted native carrier.");
    const auto actual=binding::widgetType(widget);
    if(!actual.valid()||actual.type!=type)throw std::runtime_error("The actual native widget carrier differs from the method port type.");
    return widget;
}

template<class T> bool readNumber(std::string_view text, T &value) {
    const auto parsed = std::from_chars(text.data(), text.data() + text.size(), value);
    return parsed.ec == std::errc{} && parsed.ptr == text.data() + text.size();
}

bool applyDefault(WidgetInstance &widget, const TypeRef &type, const source::JsonValue &value) {
    if (auto *cluster = clusterContainerState(widget)) {
        for (std::size_t i = 0; i < cluster->elements.size(); ++i) {
            const auto *field = value.member(type.fieldIds[i]);
            if (!field || !applyDefault(*cluster->elements[i].widget, type.children[i], *field)) return false;
        }
        return true;
    }
    if (auto *array = arrayContainerState(widget)) {
        const auto *shape = value.member("shape"), *elements = value.member("elements");
        if (!array->elementTemplate || !shape || !elements) return false;
        for (std::size_t axis = 0; axis < array->rank; ++axis)
            if (!readNumber(shape->array[axis].string, array->shape[axis])) return false;
        std::vector<std::uint32_t> index(array->rank);
        std::vector<ArrayElementValue> prepared;
        prepared.reserve(elements->array.size());
        for (std::size_t ordinal = 0; ordinal < elements->array.size(); ++ordinal) {
            auto cell = *array->elementTemplate;
            if (!applyDefault(cell, type.children.front(), elements->array[ordinal])) return false;
            auto stored = prepareArrayElementValueFromWidget(widget,index,cell);
            if (!stored) return false;
            prepared.push_back(std::move(*stored));
            for (std::size_t axis = index.size(); axis-- > 0;) {
                if (++index[axis] < array->shape[axis]) break;
                index[axis] = 0;
            }
        }
        array->elements=std::move(prepared);
        return true;
    }
    if (widget.collection) {
        const auto data = readCollectionData(type,value);
        return data && assignCollectionData(*widget.collection,*data);
    }
    if (type.kind == TypeKind::Enum) {
        std::uint32_t selected = 0;
        if (!readNumber(value.string,selected)) return false;
        const auto item = std::find_if(widget.ringItems.begin(),widget.ringItems.end(),
            [&](const auto &choice) { return choice.value == selected; });
        if (item == widget.ringItems.end()) return false;
        widget.numericValue = selected;
        widget.initialValue = item->id;
        return true;
    }
    if (type.name == "bool") return setWidgetBooleanValue(widget,value.boolean);
    if (type.name == "string") return widgetStringValue(widget)==value.string || setWidgetStringValue(widget,value.string);
    if (type.name == "path") return widgetPathValue(widget)==value.string || setWidgetPathValue(widget,value.string);
    if (type.name == "variant") { widget.initialValue=cj::encode(value); return true; }
    if (type.integer()) return setWidgetNumericIntegerValueLexeme(widget,value.string);
    if (type.name == "timestamp") {
        std::int64_t seconds = 0;
        std::uint64_t fraction = 0;
        if (!readNumber(value.object.at("seconds").string,seconds) ||
            !readNumber(value.object.at("fraction").string,fraction)) return false;
        const auto number = static_cast<double>(seconds) + std::ldexp(static_cast<double>(fraction),-64);
        const auto roundtrip = timestamp_source::fromBinary64(number);
        return roundtrip && roundtrip->seconds == seconds && roundtrip->fraction == fraction &&
            setWidgetNumericValue(widget,number);
    }
    double number = 0;
    return readNumber(value.string,number) && setWidgetNumericValue(widget,number);
}
}
std::optional<WidgetInstance> makeClassPortCarrier(const TypeRef &type,const std::string &id,bool input,ClassIssue *issue) {
    try{return carrier(type,id,input);}
    catch(const std::exception &failure){if(issue)*issue={"class.carrier_unavailable",{},"/interface",failure.what(),{}};return {};}
}
std::optional<WidgetInstance> makeClassValueWidget(const TypeRef &type, const source::JsonValue &value,
    const std::string &id, bool input, ClassIssue *issue) {
    auto widget = makeClassPortCarrier(type,id,input,issue);
    if (!widget) return {};
    if (prepareClassField("value", "Value", type, value) && applyDefault(*widget,type,value)) return widget;
    if (issue) *issue={"class.field_default",{},"/default","The exact class value has no native widget projection.",{}};
    return {};
}
ClassMemberDraft makeClassMemberDraft(const ClassDefinition &definition,std::string_view methodId,
    const ClassDependency &ownReference,bool withParentCall) {
    ClassMemberDraft result;
    const auto found=std::find_if(definition.methods.begin(),definition.methods.end(),[&](const auto &m){return m.id==methodId;});
    const auto issue=[&](std::string message){result.issues.push_back({"class.member_authoring",definition.id,"/methods",std::move(message),{}});};
    if(found==definition.methods.end()||ownReference.id!=definition.id||ownReference.revision!=definition.revision) {
        issue("The requested member or class reference does not match the actual definition.");return result;
    }
    if (withParentCall && !found->overrides) {
        issue("Call Parent belongs to an overriding member.");return result;
    }
    if(!readClassDependency(writeClassSourceOperation({ClassOperationKind::Default,ownReference,{}}).object.at("class"),kClassDefinitionExtension)) {
        issue("The class reference is not a persistent, admitted dependency.");return result;
    }
    try {
        const auto &method=*found;FrogDraftData document;document.title=method.name;
        document.properties.classSource.classes={ownReference};
        document.properties.classSource.member=ClassMemberIdentity{definition.id,method.id,method.implementation.id,method.implementation.revision};
        document.declaredInterface.emplace();
        unsigned inputs=0,outputs=0;
        for(const auto &p:method.ports) {
            const auto type=p.kind==ClassPortKind::Object?TypeRef::object(definition.id):p.dataType;
            const auto id="member-port."+p.publicPortId;
            auto widget=carrier(type,id,p.input);widget.label=p.slot;
            widget.interfaceMapSlotId="slot."+p.publicPortId;
            auto &row=p.input?inputs:outputs;
            widget.bounds.x=p.input?40.0:400.0;widget.bounds.y=60.0+120.0*row++;
            if(p.input){widget.publicInputId=p.publicPortId;widget.interfaceConnectionRequirement="required";}
            else widget.publicOutputId=p.publicPortId;
            widget.defaultData=serializeArrayElementWidget(widget);
            if(!document.declaredInterface->declarePort(p.input,p.publicPortId,type.canonical(),p.input?"required":""))
                throw std::runtime_error("The ordinary interface owner refused the actual method port.");
            DiagramNode terminal;terminal.id="terminal."+p.publicPortId;terminal.kind="widget_value";
            terminal.widgetId=widget.instanceId;terminal.type=diagramTerminalValueType(widget);
            terminal.layout.x=p.input?100.0:700.0;terminal.layout.y=100.0+120.0*(row-1);
            document.widgets.addObject({widget.instanceId,widget.bounds,std::move(widget)});
            document.diagramNodes.push_back(std::move(terminal));
        }
        if (withParentCall) {
            DiagramNode parent;
            parent.id = "call-parent";
            parent.kind = "frog_call";
            parent.type = "frog.studio.frog_call";
            parent.layout = {396, 100, 64, 52};
            parent.callDocumentTitle = "Call Parent Class Method";
            parent.classOperation = ClassSourceOperation{ClassOperationKind::ParentCall, ownReference, method.id};
            unsigned inputRow = 0, outputRow = 0;
            for (const auto &p : method.ports) {
                DiagramCallPort port;
                port.id = port.sourcePortId = p.publicPortId;
                port.label = p.slot;
                port.input = p.input;
                port.valueType = p.kind == ClassPortKind::Object ? TypeRef::object(definition.id).canonical() : p.dataType.canonical();
                port.normalizedX = p.input ? 0.0 : 1.0;
                port.normalizedY = p.input ? double(++inputRow)/(1+inputs) : double(++outputRow)/(1+outputs);
                port.connectionRequirement = p.input ? "required" : "recommended";
                parent.callPorts.push_back(std::move(port));
                DiagramEdge wire;
                wire.id = "parent-wire." + p.publicPortId;
                const DiagramEdgeEndpoint terminal{"terminal."+p.publicPortId, "value"}, body{parent.id, p.publicPortId};
                wire.from = p.input ? terminal : body;
                wire.to = p.input ? body : terminal;
                document.diagramEdges.push_back(std::move(wire));
            }
            document.diagramNodes.push_back(std::move(parent));
        }
        const auto connector=inspectFrogDraftInterface(*document.declaredInterface);
        ClassImplementationInterface actual{method.implementation.id,method.implementation.revision,{}};
        for(const auto &p:connector.ports)actual.ports.push_back({p.id,p.input,
            p.parsedType.type.kind==TypeKind::Object?ClassPortKind::Object:ClassPortKind::Data,
            p.parsedType.type.kind==TypeKind::Object?TypeRef{}:p.parsedType.type,
            p.parsedType.type.kind==TypeKind::Object?p.parsedType.type.name:std::string{}});
        result.issues=validateClassImplementation(definition,static_cast<std::size_t>(found-definition.methods.begin()),actual);
        if(result.issues.empty())result.document=std::move(document);
    } catch(const std::exception &failure){issue(failure.what());}
    return result;
}
std::optional<ClassMethod> makeClassOverride(const ClassHierarchy &hierarchy,const ClassDefinition &child,
    const ClassCallTarget &original,std::string methodId,ClassDependency implementation,ClassIssue *issue) {
    const auto fail=[&](std::string message)->std::optional<ClassMethod>{
        if(issue)*issue={"class.override_authoring",child.id,"/methods",std::move(message),{}};return {};
    };
    const auto *base=hierarchy.findMethod(original);
    if(!base||base->dispatch!=ClassDispatch::Dynamic||base->overrides||
        (base->visibility!=ClassVisibility::Public&&base->visibility!=ClassVisibility::Protected)||
        !child.parent||!hierarchy.assignable(child.parent->id,original.classId))
        return fail("Only an accessible inherited original dynamic slot can be overridden.");
    if(std::any_of(child.methods.begin(),child.methods.end(),[&](const auto &m){return m.id==methodId||
        (m.overrides&&*m.overrides==ClassOverride{original.classId,original.methodId});}))return fail("The child already declares this member or override slot.");
    ClassMethod result=*base;result.id=std::move(methodId);result.implementation=std::move(implementation);
    result.descendantsMustOverride = false;
    result.overridesMustCallParent = false;
    result.overrides=ClassOverride{original.classId,original.methodId};
    for(auto &p:result.ports)p.publicPortId="port."+hashing::sha256Hex(result.id+":"+p.slot);
    return result;
}
bool class_detail::projectConnector(ClassMethod &method, const std::string &owner,
    const FrogDraftData &source, const FrogDraftInterfaceInspection &actual, std::string &error) {
    if (!actual.contractValid || !actual.inspectable) {
        error = "An explicit, complete Connector Pane is required.";
        return false;
    }
    // A method has exactly one object input. Old panes omit this attribute:
    // only those retain the dispatch mode from their v1 class declaration.
    const auto contract = source::parseJson(source.declaredInterface->declarationUtf8(), &error,
        source::JsonNumberPolicy::PreserveLexeme);
    if (!contract) return false;
    if (const auto *map = contract->member("map")) {
        if (const auto *mode = map->member("receiver_dispatch")) {
            if (mode->type != source::JsonValue::Type::String ||
                (mode->string != "dynamic" && mode->string != "static")) {
                error = "Invalid dispatch mode on the object input.";
                return false;
            }
            method.dispatch = mode->string == "dynamic" ? ClassDispatch::Dynamic : ClassDispatch::Static;
        }
    }
    // A v1 slot is a cross-implementation identity, never a type declaration.
    // Preserve its order for old call sites. New ports get a stable local key.
    std::vector<ClassPort> projected;
    projected.reserve(actual.ports.size());
    const auto append = [&](const auto &port, std::string slot) {
        const auto &type = port.parsedType.type;
        const bool object = type.kind == TypeKind::Object;
        if (!port.parsedType.valid() || !type.known() || (object && type.name != owner) ||
            (object && port.input && port.connection != "required")) {
            error = "Invalid type or object receiver at port '" + port.id + "'.";
            return false;
        }
        projected.push_back({std::move(slot), port.id, port.input,
            object ? ClassPortKind::Object : ClassPortKind::Data, object ? TypeRef{} : type});
        return true;
    };
    for (const auto &anchor : method.ports) {
        const auto port = std::find_if(actual.ports.begin(), actual.ports.end(),
            [&](const auto &p){ return p.id == anchor.publicPortId; });
        if (port != actual.ports.end() && !append(*port, anchor.slot)) return false;
    }
    for (const auto &port : actual.ports) {
        if (std::any_of(method.ports.begin(), method.ports.end(),
            [&](const auto &anchor){ return anchor.publicPortId == port.id; })) continue;
        const auto &type = port.parsedType.type;
        std::string slot = "arg." + hashing::sha256Hex(port.id);
        if (type.kind == TypeKind::Object) slot = port.input ? "receiver" : "updated";
        else if (binding::isErrorCluster(type)) {
            const std::string role = port.input ? "error_in" : "error_out";
            if (std::none_of(projected.begin(), projected.end(), [&](const auto &p){return p.slot == role;}))
                slot = role;
        }
        if (!append(port, std::move(slot))) return false;
    }
    const auto bindings = inspectFrogDraftInterfaceBindings(source.declaredInterface, source.widgets,
        source.diagramNodes, source.properties, {});
    if (!bindings.empty()) {
        error = "Incomplete or invalid Connector Pane binding";
        for (const auto &port : actual.ports) {
            const auto &objects = source.widgets.objects();
            if (std::none_of(objects.begin(), objects.end(), [&](const auto &object) {
                return object.widget && (port.input ? object.widget->publicInputId : object.widget->publicOutputId) == port.id;
            })) { error += " at port '" + port.id + "'"; break; }
        }
        return false;
    }
    method.ports = std::move(projected);
    return true;
}

std::optional<ClassDefinition> adoptClassMemberConnector(const ClassDefinition &definition,std::string_view methodId,
    const FrogDraftData &source,std::vector<ClassIssue> &issues) {
    issues.clear();
    const auto fail=[&](std::string message)->std::optional<ClassDefinition>{
        issues.push_back({"class.connector_authoring",definition.id,"/methods",std::move(message),{}});return {};
    };
    auto result=definition;
    const auto method=std::find_if(result.methods.begin(),result.methods.end(),[&](const auto &m){return m.id==methodId;});
    if(method==result.methods.end()||!source.properties.classSource.member||!source.declaredInterface)
        return fail("The actual member and its explicit connector are required.");
    const auto &identity=*source.properties.classSource.member;
    if(identity.classId!=definition.id||identity.methodId!=methodId||identity.implementationId!=method->implementation.id||identity.revision!=method->implementation.revision)
        return fail("The actual source does not carry this member's stable identity/revision.");
    const auto actual=inspectFrogDraftInterface(*source.declaredInterface);
    std::string error;
    if (!class_detail::projectConnector(*method, definition.id, source, actual, error)) return fail(error);
    auto checked=readClassDefinition(writeClassDefinition(result),&error);
    if(!checked)return fail(error);
    return checked;
}
}
