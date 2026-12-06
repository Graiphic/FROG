#include "frog/sdk/catalog_terminal_defaults.hpp"
#include "frog_native_engine/QueueFunctionBinding.hpp"
#include "frog_native_engine/FrogDraftData.hpp"
#include "frog_native_engine/QueueReference.hpp"
#include "frog_native_engine/FunctionBindingCatalog.hpp"
#include <algorithm>
#include <array>

namespace frog::native_engine {
namespace {
using binding::TypeRef;
using binding::ResolutionStatus;
std::string_view identity(std::string_view id) {
    if(id.starts_with("frog.studio."))id.remove_prefix(12);
    return id;
}
QueueTypeResult rejected(std::string code,std::string message) {
    return {{ResolutionStatus::Incompatible,{},std::move(code),std::move(message)},false};
}
QueueTypeResult unresolved(std::string code,std::string message) {
    return {{ResolutionStatus::Unresolved,{},std::move(code),std::move(message)},false};
}
}
bool isQueueFunction(std::string_view id) noexcept {
    id=identity(id);
    static constexpr std::array<std::string_view,8> ids{
        "synchronization.queue.obtain","synchronization.queue.enqueue",
        "synchronization.queue.preview","synchronization.queue.status",
        "synchronization.queue.release","synchronization.queue.lossy_enqueue",
        "synchronization.queue.dequeue","synchronization.queue.flush"};
    return std::find(ids.begin(),ids.end(),id)!=ids.end();
}
std::optional<std::string> queueOptionalInputDefault(std::string_view operationId,std::string_view port) {
    if(!isQueueFunction(operationId))return {};
    const auto id=identity(operationId);
    const auto *definition=findFunctionBindingDefinition(id);
    const auto *descriptor=definition?findFunctionBindingPort(*definition,port):nullptr;
    if(!descriptor || descriptor->direction!=FunctionPortDirection::Input ||
        descriptor->requirement==FunctionPortRequirement::Required)return {};
    if (const auto value = sdk::catalogTerminalDefault(operationId, port))
        return sdk::terminalDefaultText(*value);
    return {};
}
QueueTypeResult resolveQueueFunctionPort(std::string_view operationId,std::string_view nodeId,
    std::string_view requested,
    std::span<const QueueTypeEvidence> evidence) {
    const auto id=identity(operationId);
    const auto *definition=findFunctionBindingDefinition(id);
    if(!isQueueFunction(id) || !definition)
        return rejected("binding.queue_unknown","The Queue operation is not registered.");
    const auto *port=findFunctionBindingPort(*definition,requested);
    if(!port)return rejected("binding.queue_port","The Queue terminal does not exist.");
    const auto supplied=[&](std::string_view name)->const TypeRef* {
        const auto found=std::find_if(evidence.begin(),evidence.end(),
            [&](const auto &item){return item.portId==name;});
        return found==evidence.end()?nullptr:&found->valueType;
    };
    const bool obtain=id=="synchronization.queue.obtain";
    TypeRef element=TypeRef::primitive("f64");
    bool hasElement=obtain;
    std::optional<QueueTypeResult> elementFailure;
    if(obtain) {
        if(const auto *specimen=supplied("element_type")){element=*specimen;hasElement=element.known();}
    } else if(const auto *queue=supplied("queue")) {
        const auto *schema=queueReferenceElementType(*queue);
        if(!queue->known())
            elementFailure=unresolved("binding.queue_input_unresolved","The connected Queue reference has no established type.");
        else if(!isQueueReference(*queue))
            elementFailure=rejected("binding.queue_reference_required","Node "+std::string(nodeId)+
                ", terminal queue: expected a Queue<T> resource reference, got "+queue->canonical()+".");
        else if(!schema || !schema->known())
            elementFailure=unresolved("binding.queue_element_unresolved","The connected Queue resource has no complete element schema.");
        else {element=*schema;hasElement=true;}
    } else if(const auto *value=supplied("element")) {
        // Authoring evidence may describe an unwired node, but it does not
        // reinterpret an existing Queue or make a required Queue input complete.
        element=*value;hasElement=element.known();
    }

    bool complete=true;
    for(const auto &input:definition->ports) {
        if(input.direction!=FunctionPortDirection::Input)continue;
        const auto *actual=supplied(input.portId);
        if(!actual){complete=complete && input.requirement!=FunctionPortRequirement::Required;continue;}
        if(input.portId=="queue" && elementFailure) {
            if(requested==input.portId)return *elementFailure;
            complete=false;
            continue;
        }
        if(!actual->known()) {
            if(requested==input.portId)
                return unresolved("binding.queue_input_unresolved","Node "+std::string(nodeId)+
                    ", terminal "+input.portId+": the connected input has no established type.");
            complete=false;
            continue;
        }
        const bool message=input.portId=="element" || input.portId=="element_type";
        const auto expected=message?element:binding::parseType(input.typeExpression).type;
        const bool accepted=input.portId=="queue"?hasElement:message?
            hasElement && (*actual==expected || binding::requiresVariantBoxing(*actual,expected)):
            binding::connect(*actual,expected,input.connectionPolicy==FunctionPortConnectionPolicy::NumericImplicit?
                binding::ConnectionPolicy::NumericImplicit:binding::ConnectionPolicy::Exact).accepted();
        if(accepted)continue;
        // The rejected input prevents execution, but cannot change the type of
        // an independent terminal, such as error_out or a known Queue<T>.
        complete=false;
        if(requested!=input.portId)continue;
        if(message && !hasElement) {
            if(elementFailure)return *elementFailure;
            return unresolved("binding.queue_element_unresolved","The Queue element type is not established.");
        }
        std::string difference;
        if(message && expected.kind==binding::TypeKind::Cluster && actual->kind==binding::TypeKind::Cluster) {
            for(std::size_t i=0;i<expected.fieldIds.size();++i) {
                const auto &id=expected.fieldIds[i];
                if(std::find(actual->fieldIds.begin(),actual->fieldIds.end(),id)!=actual->fieldIds.end())continue;
                const auto &label=i<expected.fieldNames.size() && !expected.fieldNames[i].empty()?expected.fieldNames[i]:id;
                difference+=" Missing cluster field '"+label+"'.";
            }
        }
        return rejected("binding.queue_input_type","Node "+std::string(nodeId)+", terminal "+input.portId+
            ": expected "+expected.canonical()+", got "+actual->canonical()+"."+difference);
    }

    const bool reference=requested=="queue" || requested=="queue_out";
    const bool item=requested=="element" || requested=="element_type" || requested=="overflow_element";
    const bool collection=requested=="elements" || requested=="remaining_elements";
    if((reference || item || collection) && !hasElement) {
        if(elementFailure)return *elementFailure;
        return unresolved("binding.queue_element_unresolved","The Queue element type is not established.");
    }
    TypeRef resolved=binding::parseType(port->defaultValueType).type;
    if(reference)resolved=queueReferenceType(element);
    if(item)resolved=element;
    if(collection)resolved=TypeRef::array(element,1);
    if(const auto *actual=supplied(requested);actual && binding::requiresVariantBoxing(*actual,resolved))
        return {binding::connectValue(*actual,resolved),complete};
    return {{ResolutionStatus::Compatible,std::move(resolved),{},{}},complete};
}
QueueTypeResult resolveQueueFunctionPort(const DiagramNode &node,
    std::string_view port,std::span<const QueueTypeEvidence> evidence) {
    return resolveQueueFunctionPort(node.type,node.id,port,evidence);
}
} // namespace frog::native_engine
