#include "frog_native_engine/FrogDraftData.hpp"
#include "frog_native_engine/CanonicalFileNative.hpp"
#include "frog_native_engine/FrogJson.hpp"
#include "CanonicalJsonSupport.hpp"
#include <array>
#include <utility>
namespace frog::native_engine {
namespace {
constexpr std::array<std::pair<std::string_view,std::string_view>,31> entries{{
    {"file.exists","frog.studio.file.exists.windows.v1"},
    {"file.text_read","frog.studio.file.text_read.windows.v1"},
    {"file.text_write","frog.studio.file.text_write.windows.v1"},
    {"file.flush","frog.studio.file.flush.windows.v1"},
    {"file.get_position","frog.studio.file.get_position.windows.v1"},
    {"file.set_position","frog.studio.file.set_position.windows.v1"},
    {"file.deny_access","frog.studio.file.deny_access.windows.v1"},
    {"file.binary_read_preallocated","frog.studio.file.binary_read_preallocated.windows.v1"},
    {"file.get_size","frog.studio.file.get_size.windows.v1"},
    {"file.set_size","frog.studio.file.set_size.windows.v1"},
    {"file.create_folder","frog.studio.file.create_folder.windows.v1"},
    {"file.info","frog.studio.file.info.windows.v1"},
    {"file.list_folder","frog.studio.file.list_folder.windows.v1"},
    {"file.create_incrementing","frog.studio.file.create_incrementing.windows.v1"},
    {"file.spreadsheet_read","frog.studio.file.spreadsheet_read.windows.v1"},
    {"file.spreadsheet_write","frog.studio.file.spreadsheet_write.windows.v1"},
    {"file.labview_spreadsheet_write","frog.studio.file.labview_spreadsheet_write.windows.v1"},
    {"file.labview_xml_read","frog.studio.file.labview_xml_read.windows.v1"},
    {"file.labview_xml_write","frog.studio.file.labview_xml_write.windows.v1"},
    {"file.labview_recursive_list","frog.studio.file.labview_recursive_list.windows.v1"},
    {"file.labview_show_in_file_system","frog.studio.file.labview_show_in_file_system.windows.v1"},
    {"file.copy","frog.studio.file.copy.windows.v1"},
    {"file.move","frog.studio.file.move.windows.v1"},
    {"file.delete","frog.studio.file.delete.windows.v1"},
    {"file.get_permissions","frog.studio.file.get_permissions.windows.v1"},
    {"file.set_permissions","frog.studio.file.set_permissions.windows.v1"},
    {"file.get_type_creator","frog.studio.file.get_type_creator.windows.v1"},
    {"file.set_type_creator","frog.studio.file.set_type_creator.windows.v1"},
    {"file.volume_info","frog.studio.file.volume_info.windows.v1"},
    {"file.flatten_to_xml","frog.studio.file.flatten_to_xml.windows.v1"},
    {"file.unflatten_from_xml","frog.studio.file.unflatten_from_xml.windows.v1"}
}};
constexpr auto ids=[] {std::array<std::string_view,entries.size()> out{};for(std::size_t i=0;i<out.size();++i)out[i]=entries[i].second;return out;}();
}
std::string_view canonicalFileMigrationIdentity(std::string_view id)noexcept {
    if(id.starts_with("frog.studio."))id.remove_prefix(12);
    for(const auto &[catalog,operation]:entries)if(catalog==id)return operation;return {};
}
std::span<const std::string_view> canonicalFileNativeOperationIds()noexcept{return ids;}
FileWiringPorts canonicalFileWiringPorts(std::string_view operation) noexcept {
    if (operation.starts_with("frog.studio.")) operation.remove_prefix(12);
    if (operation.ends_with(".windows.v1")) operation.remove_suffix(11);
    if (operation == "file.flatten_to_xml") return {"data", {}};
    if (operation == "file.unflatten_from_xml") return {"type", {}};
    if (operation == "file.create_incrementing") return {"path", "file_ref"};
    if (operation == "file.exists" || operation == "file.create_folder" || operation == "file.info" ||
        operation == "file.list_folder" || operation == "file.delete" || operation == "file.get_permissions" ||
        operation == "file.set_permissions" || operation == "file.get_type_creator" ||
        operation == "file.set_type_creator" || operation == "file.volume_info" ||
        operation == "file.spreadsheet_read" || operation == "file.spreadsheet_write" ||
        operation == "file.labview_spreadsheet_write" || operation == "file.labview_xml_read" ||
        operation == "file.labview_xml_write" || operation == "file.labview_recursive_list" ||
        operation == "file.labview_show_in_file_system") return {"path", {}};
    if (operation == "file.copy" || operation == "file.move") return {"source", {}};
    if (operation == "file.flush" || operation == "file.get_position" || operation == "file.set_position" ||
        operation == "file.deny_access" || operation == "file.binary_read_preallocated")
        return {"file_ref", "file_ref_out"};
    return {"file", "file_ref"};
}
bool isFileReference(const binding::TypeRef &type) noexcept {
    return type.kind==binding::TypeKind::Reference && type.name=="file" && type.children.empty();
}
bool isNullFileReferenceValue(const ApplicationControlNode &value) noexcept {
    return value.kind==ApplicationControlKind::Reference && value.expectedClass=="file" &&
        value.valueType==binding::TypeRef{} && value.target.kind==ApplicationControlTargetKind::Unbound &&
        value.target.ownerDocumentId.empty() && value.target.widgetId.empty() &&
        value.methodId.empty() && value.properties.empty() && value.parameters.empty();
}
std::string canonicalFileNativeConfigurationJson(const CanonicalFileNativeConfiguration &c) {
    // The two actual writer flags are file_read_lines / file_convert_eol. The
    // normalized recipe below retains them plus Source-attested wiring only.
    const auto bit=[](bool v){return v?"true":"false";};
    auto result=std::string("{\"profile\":\"frog.studio.file.windows@1\",\"version\":1,\"read_lines\":")+bit(c.readLines)+
        ",\"convert_eol\":"+bit(c.convertEol)+",\"count_connected\":"+bit(c.countConnected)+
        ",\"file_connected\":"+bit(c.fileConnected)+",\"retain_reference\":"+bit(c.retainReference);
    if(c.labViewXmlRootName)
        result+=",\"labview_xml_root_name\":"+canonical_json::encode(canonical_json::string(*c.labViewXmlRootName));
    return result+'}';
}
std::optional<CanonicalFileNativeConfiguration> canonicalFileNativeConfigurationFromJson(std::string_view text,std::string *error)noexcept {
    const auto bad=[&](std::string message)->std::optional<CanonicalFileNativeConfiguration>{if(error)*error=std::move(message);return {};};
    try {
        const auto root=source::parseJson(text,nullptr,source::JsonNumberPolicy::PreserveLexeme);
        if(!root||root->type!=source::JsonValue::Type::Object)return bad("The File recipe must be an object.");
        const auto *chain=root->member("labview_resource_error_call_chain");
        const auto *name=root->member("labview_xml_root_name");
        if(root->object.size()!=7u+bool(chain)+bool(name) ||
           (chain && (chain->type!=source::JsonValue::Type::String || chain->string.size()>65535)) ||
           (name && (name->type!=source::JsonValue::Type::String || name->string.size()>8192)))
            return bad("Unknown File recipe field or invalid import metadata.");
        const auto *profile=root->member("profile"),*version=root->member("version");
        if(!profile||profile->type!=source::JsonValue::Type::String||profile->string!="frog.studio.file.windows@1"||
            !version||version->type!=source::JsonValue::Type::Number||version->string!="1")return bad("The File recipe lost its exact profile/version.");
        CanonicalFileNativeConfiguration out;
        const std::array<std::pair<std::string_view,bool*>,5> fields{{
            {"read_lines",&out.readLines},{"convert_eol",&out.convertEol},{"count_connected",&out.countConnected},
            {"file_connected",&out.fileConnected},{"retain_reference",&out.retainReference}}};
        for(const auto &[id,target]:fields){const auto *value=root->member(id);if(!value||value->type!=source::JsonValue::Type::Boolean)return bad("Every File recipe flag must retain its actual Boolean value.");*target=value->boolean;}
        if(name)out.labViewXmlRootName=name->string;
        return out;
    }catch(...){return bad("The exact File configuration could not be decoded.");}
}
CanonicalFileNativeConfiguration canonicalFileNativeConfiguration(const DiagramNode &node,
    bool fileConnected,bool countConnected,bool retainReference) {
    return {node.fileReadLines,node.fileConvertEol,countConnected,fileConnected,retainReference,node.fileXmlLabViewRootName};
}
}
