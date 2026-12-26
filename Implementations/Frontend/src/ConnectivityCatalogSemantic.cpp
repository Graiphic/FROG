#include "frog_native_engine/ConnectivityCatalog.hpp"
#include "frog_native_engine/FrogDraftData.hpp"
#include <algorithm>

namespace frog::native_engine {
#include "ConnectivityCatalog.generated.inc"
std::span<const ConnectivityFunctionMetadata> connectivityFunctions() { return generatedFunctions(); }
std::span<const ConnectivityPaletteMetadata> connectivityPalettes() { return generatedPalettes(); }
const ConnectivityFunctionMetadata *findConnectivityFunction(std::string_view id) {
    if(id.starts_with("frog.studio."))id.remove_prefix(12);
    const auto functions=connectivityFunctions();
    const auto found=std::find_if(functions.begin(),functions.end(),[id](const auto &f){return f.catalogId==id;});
    return found==functions.end()?nullptr:&*found;
}
const ConnectivityPaletteMetadata *findConnectivityPalette(std::string_view id) {
    if(id.empty())id="connectivity";
    const auto palettes=connectivityPalettes();
    const auto found=std::find_if(palettes.begin(),palettes.end(),[id](const auto &p){return p.id==id;});
    return found==palettes.end()?nullptr:&*found;
}
namespace {
const ConnectivityInstanceMetadata *selectedInstance(const ConnectivityFunctionMetadata &function,const DiagramNode &node) {
    if(!node.connectivity || node.connectivity->instanceId.empty())return nullptr;
    for(const auto &instance:function.instances)if(instance.id==node.connectivity->instanceId)return &instance;
    return nullptr;
}
bool missingInstance(const ConnectivityFunctionMetadata &function,const DiagramNode &node) {
    // The CMD mode uses the base connector unchanged.
    if (function.catalogId=="connectivity.system_exec" && node.connectivity && node.connectivity->instanceId=="cmd")
        return false;
    return node.connectivity && !node.connectivity->instanceId.empty() && !selectedInstance(function,node);
}
std::string missingInstanceReason(const DiagramNode &node) {
    return "Saved Connectivity instance '"+node.connectivity->instanceId+"' is unavailable; its signature cannot be established.";
}
// Only hydrate the five known nominal domains of the offline registry.
// Both the semantic resolver and instance selection need the label/value
// order of enum constants. Preserve all exact connection checks.
void registryChoices(binding::TypeRef &type) {
    if(type.kind==binding::TypeKind::Array && type.children.size()==1)
        return registryChoices(type.children.front());
    if(type.kind!=binding::TypeKind::Enum || !type.choices.empty())return;
    const auto fill=[&](std::initializer_list<const char*> names) {
        type.choiceKind=binding::ChoiceKind::Enum;
        for(auto name:names) {
            binding::ChoiceItemMetadata c;
            c.id="choice-"+std::to_string(type.choices.size());
            c.label=name;c.value=static_cast<std::uint32_t>(type.choices.size());
            c.visible=true;
            type.choices.push_back(std::move(c));
        }
    };
    if(type.name=="labview.enum.2774b284b7b84bada90bc661") fill({"HKEY_CLASSES_ROOT", "HKEY_CURRENT_USER", "HKEY_LOCAL_MACHINE", "HKEY_USERS", "HKEY_PERFORMANCE_DATA", "HKEY_CURRENT_CONFIG", "HKEY_DYN_DATA"});
    if(type.name=="labview.enum.1d90ab47c8667b6389d1f410") fill({"REG_OPTION_NON_VOLATILE", "REG_OPTION_VOLATILE", "REG_OPTION_BACKUP_RESTORE"});
    if(type.name=="labview.enum.fcad8439b181c2a280bdf985") fill({"KEY_QUERY_VALUE", "KEY_SET_VALUE", "KEY_CREATE_SUB_KEY", "KEY_ENUMERATE_SUB_KEYS", "KEY_NOTIFY", "KEY_CREATE_LINK", "KEY_READ", "KEY_WRITE", "KEY_ALL_ACCESS", "KEY_READ | KEY_WRITE"});
    if(type.name=="labview.enum.32f3f9705f6921189a265594") fill({"String", "Binary", "DWORD"});
    if(type.name=="labview.enum.16ab255880cb074b2fe574d2") fill({"Unknown", "REG_CREATED_NEW_KEY", "REG_OPENED_EXISTING_KEY"});
}
// Physical US scan positions (E0 occupies bit 7). The enum is dense so
// that the index, constant value and indicator label survive serialization.
void inputDeviceChoices(binding::TypeRef &type) {
    if(type.kind==binding::TypeKind::Array && type.children.size()==1)
        return inputDeviceChoices(type.children.front());
    if(type.kind!=binding::TypeKind::Enum || !type.choices.empty())return;
    auto append=[&](std::string label) {
        const auto value=static_cast<std::uint32_t>(type.choices.size());
        binding::ChoiceItemMetadata c;
        c.id="choice-"+std::to_string(value);
        c.value=value;c.label=std::move(label);c.visible=true;
        type.choices.push_back(std::move(c));
    };
    if(type.name=="connectivity.input_device.key_mode"){
        type.choiceKind=binding::ChoiceKind::Enum;
        append("Relative");append("Absolute");
    }else if(type.name=="connectivity.input_device.keys_pressed"){
        static const char *const names[256]={
            nullptr, "ESCAPE", "1", "2", "3", "4", "5", "6",
            "7", "8", "9", "0", "MINUS", "EQUALS", "BACK", "TAB",
            "Q", "W", "E", "R", "T", "Y", "U", "I",
            "O", "P", "LBRACKET", "RBRACKET", "RETURN", "LCONTROL", "A", "S",
            "D", "F", "G", "H", "J", "K", "L", "SEMICOLON",
            "APOSTROPHE", "GRAVE", "LSHIFT", "BACKSLASH", "Z", "X", "C", "V",
            "B", "N", "M", "COMMA", "PERIOD", "SLASH", "RSHIFT", "MULTIPLY",
            "LALT", "SPACE", "CAPSLOCK", "F1", "F2", "F3", "F4", "F5",
            "F6", "F7", "F8", "F9", "F10", "NUMLOCK", "SCROLL", "NUMPAD_7",
            "NUMPAD_8", "NUMPAD_9", "SUBTRACT", "NUMPAD_4", "NUMPAD_5", "NUMPAD_6", "ADD", "NUMPAD_1",
            "NUMPAD_2", "NUMPAD_3", "NUMPAD_0", "DECIMAL", nullptr, nullptr, "OEM_102", "F11",
            "F12", nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr,
            nullptr, nullptr, nullptr, nullptr, "F13", "F14", "F15", "F16",
            "F17", "F18", "F19", "F20", "F21", "F22", "F23", nullptr,
            nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, "F24", nullptr,
            nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr,
            nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr,
            nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr,
            nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr,
            nullptr, nullptr, nullptr, nullptr, "NUMPAD_ENTER", "RCONTROL", nullptr, nullptr,
            nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr,
            nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr,
            nullptr, nullptr, nullptr, nullptr, nullptr, "DIVIDE", nullptr, "SYSRQ",
            "RALT", nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr,
            nullptr, nullptr, nullptr, nullptr, nullptr, "PAUSE", nullptr, "HOME",
            "UP", "PRIOR", nullptr, "LEFT", nullptr, "RIGHT", nullptr, "END",
            "DOWN", "NEXT", "INSERT", "DELETE", nullptr, nullptr, nullptr, nullptr,
            nullptr, nullptr, nullptr, "LWIN", "RWIN", "APPS", nullptr, nullptr,
            nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr,
            nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr,
            nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr,
            nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr
        };
        type.choiceKind=binding::ChoiceKind::Enum;
        type.choices.reserve(256);
        for(auto name:names)append(name?name:"Scan "+std::to_string(type.choices.size()));
    }
}
const binding::TypeRef *evidenceType(std::span<const ConnectivityTypeEvidence> evidence,std::string_view id) {
    for(const auto &item:evidence)if(item.portId==id)return &item.valueType;
    return nullptr;
}
bool targetShape(const binding::TypeRef &type,std::string_view shape) {
    using Kind=binding::TypeKind;
    if(shape=="scalar")return type.kind==Kind::Primitive || type.kind==Kind::Reference || type.kind==Kind::Enum;
    if(shape=="cluster")return type.kind==Kind::Cluster;
    if(type.kind!=Kind::Array || type.children.size()!=1)return false;
    if(shape=="array_rank_2")return type.rank==2;
    if(type.rank!=1)return false;
    if(shape=="array_rank_1")return true;
    if(shape=="array_rank_1_cluster")return type.children.front().kind==Kind::Cluster;
    if(shape=="array_rank_1_noncluster")return type.children.front().kind!=Kind::Cluster;
    return false;
}
} // namespace
const ConnectivityInstanceMetadata *connectivitySelectedInstance(
    const ConnectivityFunctionMetadata &function,const DiagramNode &node,
    std::span<const ConnectivityTypeEvidence> evidence) {
    // A previous manual instance is a fallback only for unwired devices.
    // Other connected ports must still validate against the chosen instance.
    if(!missingInstance(function,node) && function.catalogId.starts_with("connectivity.input_device.")){
        if(const auto *ref=evidenceType(evidence,"device_id");ref && ref->known())
            for(const auto &instance:function.instances)for(const auto &port:instance.ports)
                if(!port.output && port.id=="device_id" &&
                   binding::connect(*ref,binding::parseType(port.type).type,binding::ConnectionPolicy::Exact).accepted())
                    return &instance;
    }
    if(const auto *selected=selectedInstance(function,node))return selected;
    if(missingInstance(function,node) || evidence.empty() ||
        (function.configuration!="polymorphic" && function.configuration!="type_input"))return nullptr;
    const ConnectivityInstanceMetadata *candidate=nullptr;std::size_t candidates=0;
    for(const auto &instance:function.instances) {
        bool compatible=true,matched=false;
        for(const auto &item:evidence) {
            const auto port=std::find_if(instance.ports.begin(),instance.ports.end(),
                [&](const auto &p){return !p.output && p.id==item.portId;});
            if(port==instance.ports.end()){compatible=false;break;}
            auto parsed=binding::parseType(port->type);
            if(parsed.valid() && function.catalogId.starts_with("connectivity.registry."))registryChoices(parsed.type);
        if(parsed.valid() && function.catalogId.starts_with("connectivity.input_device."))inputDeviceChoices(parsed.type);
            if(!parsed.valid() || !parsed.type.known())continue;
            if(!item.valueType.known()){compatible=false;break;}
            matched=true;
            if(!binding::connect(item.valueType,parsed.type,binding::ConnectionPolicy::Exact).accepted()){
                compatible=false;break;
            }
        }
        if(compatible && matched){candidate=&instance;++candidates;}
    }
    return candidates==1?candidate:nullptr;
}
binding::TypeResolution connectivityDatabaseConversion(const DiagramNode &node,
    std::span<const ConnectivityTypeEvidence> evidence) {
    using Status=binding::ResolutionStatus;
    const auto *function=findConnectivityFunction(node.type);
    if(!function || function->catalogId!="connectivity.database.variant_to_data")
        return {Status::Incompatible,{},"binding.database_conversion_node","This is not Database Variant To Data."};
    if(missingInstance(*function,node))return {Status::Unresolved,{},"binding.connectivity_instance_unavailable",missingInstanceReason(node)};
    const auto *selected=selectedInstance(*function,node);
    binding::TypeRef source,target=node.connectivity?node.connectivity->targetType:binding::TypeRef{};
    const auto *sourceEvidence=evidenceType(evidence,"database_variant");
    const auto &declaredPorts=selected?selected->ports:function->inputs;
    for(const auto &p:declaredPorts)if(p.id=="database_variant" && !p.output) {
        const auto parsed=binding::parseType(p.type); if(parsed.valid())source=parsed.type;
    }
    if(sourceEvidence) {
        if(selected && sourceEvidence->known() && source.known() &&
            !binding::connect(*sourceEvidence,source,binding::ConnectionPolicy::Exact).accepted())
            return {Status::Incompatible,{},"binding.database_instance_shape",
                "Database variant input does not match the explicitly selected instance '"+selected->id+"'."};
        source=*sourceEvidence;
    }
    if(const auto *wired=evidenceType(evidence,"type"))target=*wired;
    if(!source.known())return {Status::Unresolved,{},"binding.database_source_unresolved","Database Variant To Data requires a concrete scalar, 1D or 2D variant source shape."};
    const ConnectivityConversionRule *rule=nullptr;
    for(const auto &candidate:function->conversionMatrix) {
        const auto parsed=binding::parseType(candidate.sourceType);
        if(parsed.valid() && parsed.type.known() &&
            binding::connect(source,parsed.type,binding::ConnectionPolicy::Exact).accepted()) {rule=&candidate;break;}
    }
    if(!rule) {
        if(function->conversionMatrix.empty())return {Status::Unresolved,{},"binding.database_matrix_unavailable","The reviewed database conversion matrix is unavailable."};
        return {Status::Incompatible,{},"binding.database_source_shape",
            "Database Variant To Data accepts only scalar variant, 1D variant array or 2D variant array; received "+source.canonical()+"."};
    }
    if(!target.known())return {Status::Unresolved,{},"binding.database_target_unresolved","Database Variant To Data requires a concrete target type specimen."};
    if(!std::any_of(rule->targetShapes.begin(),rule->targetShapes.end(),[&](const auto &shape){return targetShape(target,shape);}))
        return {Status::Incompatible,{},"binding.database_conversion_shape",
            "Database source rank "+std::to_string(rule->sourceRank)+" cannot convert to "+target.canonical()+". "+rule->rule};
    return {Status::Compatible,target,{},{}};
}
std::vector<ConnectivityConfiguredPort> connectivityNodePorts(
    const DiagramNode &node,std::span<const ConnectivityTypeEvidence> evidence) {
    const auto *function=findConnectivityFunction(node.type);
    if(!function)return {};
    if(node.nativeCall) {
        std::vector<ConnectivityConfiguredPort> result;
        auto config=*node.nativeCall;
        for(auto &parameter:config.arguments)if(parameter.type.fromWire) {
            const auto *source=evidenceType(evidence,"param."+parameter.id+".in");
            if(source)resolveNativeCallWiredType(parameter,*source,sizeof(void*)*8);
        }
        for(const auto &port:nativeCallPorts(config,sizeof(void*)*8))
            result.push_back({port.id,port.name,port.output,port.valueType,port.description,port.unresolvedReason});
        return result;
    }
    const bool databaseConversion=function->catalogId=="connectivity.database.variant_to_data";
    const auto unavailableInstance=missingInstance(*function,node);
    if(node.connectivity && node.connectivity->kind!=ConnectivityNodeKind::Polymorphic && !databaseConversion) {
        auto result=connectivityConfiguredPorts(*node.connectivity,evidence);
        if(unavailableInstance)for(auto &p:result){p.valueType={};p.unresolvedReason=missingInstanceReason(node);}
        return result;
    }
    std::vector<ConnectivityConfiguredPort> result;
    const ConnectivityInstanceMetadata *selected=connectivitySelectedInstance(*function,node,evidence);
    auto append=[&](const ConnectivityPortMetadata &p,bool output){
        auto parsed=binding::parseType(p.type);
        if(parsed.valid() && function->catalogId.starts_with("connectivity.registry."))registryChoices(parsed.type);
        if(parsed.valid() && function->catalogId.starts_with("connectivity.input_device."))inputDeviceChoices(parsed.type);
        // The SCC declaration owns the enum domain and carrier. The connected
        // source owns the identities and localized names of its ordered choices.
        if (parsed.valid() && !output &&
            ((function->catalogId=="connectivity.source_control.get_latest_version" && p.id=="retrieval_method") ||
             (function->catalogId=="connectivity.source_control.compare_files" && p.id=="compare_method"))) {
            const auto *actual=evidenceType(evidence,p.id);
            if (actual && actual->kind==binding::TypeKind::Enum &&
                actual->canonical()==parsed.type.canonical() && actual->choiceKind==binding::ChoiceKind::Enum &&
                actual->choices.size()==(p.id=="retrieval_method"?3u:4u)) {
                bool ordered=true;
                for (std::size_t i=0;i<actual->choices.size();++i)
                    if (actual->choices[i].value!=i) ordered=false;
                if (ordered) {
                    parsed.type.choices=actual->choices;
                    parsed.type.choiceKind=actual->choiceKind;
                }
            }
        }
        result.push_back({p.id,p.name,output,parsed.valid()?parsed.type:binding::TypeRef{},p.description,
            parsed.valid()&&parsed.type.known()?"":"Type not established: "+p.type});
    };
    if(selected) for(const auto &p:selected->ports)append(p,p.output);
    else {
        for(const auto &p:function->inputs)append(p,false);
        for(const auto &p:function->outputs)append(p,true);
    }
    if(unavailableInstance) {
        for(auto &p:result){p.valueType={};p.unresolvedReason=missingInstanceReason(node);}
        return result;
    }
    if(databaseConversion) {
        binding::TypeRef target=node.connectivity?node.connectivity->targetType:binding::TypeRef{};
        for(const auto &item:evidence)if(item.portId=="type")target=item.valueType;
        const auto conversion=connectivityDatabaseConversion(node,evidence);
        for(auto &p:result) {
            if(p.id=="type") {
                p.valueType=target;p.unresolvedReason=conversion.accepted()?"":conversion.message;
            } else if(p.id=="data") {
                p.valueType=conversion.accepted()?target:binding::TypeRef{};
                p.unresolvedReason=conversion.accepted()?"":conversion.message;
            }
        }
    }
    return result;
}
}
