#include "frog_native_engine/ApplicationControlMemberContract.hpp"
#include "frog_native_engine/WidgetCatalog.hpp"
#include <algorithm>

namespace frog::native_engine {
std::string_view applicationControlReferenceWidgetBase(std::string_view classId) noexcept {
    if (const auto *family = binding::controlReferenceFamily(classId); family && family->id == classId)
        return family->controlClass;
    if (classId == binding::kPictureRingReferenceClass) return "frog.widgets.ring_control";
    if(classId=="frog.control.color_box" || classId=="frog.control.timestamp")return "frog.widgets.numeric_control";
    if(classId=="frog.control.dropdown_string")return "frog.widgets.string_control";
    if(classId=="frog.control.error_cluster")return "frog.widgets.cluster_control";
    return classId;
}

bool applicationControlValueSignalingAvailable(std::string_view classId) noexcept {
    if(classId=="frog.control")return true;
    const auto *definition=findWidgetDefinitionByClassId(applicationControlReferenceWidgetBase(classId));
    return definition && definition->terminal.direction!=WidgetTerminalDirection::None;
}

bool applicationControlBooleanColorsAvailable(std::string_view classId) noexcept {
    const auto *definition=findWidgetDefinitionByClassId(applicationControlReferenceWidgetBase(classId));
    return definition && (definition->family==WidgetFamily::Boolean || definition->family==WidgetFamily::Button);
}

bool applicationControlClusterControlsAvailable(std::string_view classId) noexcept {
    const auto *definition=findWidgetDefinitionByClassId(applicationControlReferenceWidgetBase(classId));
    return definition && widgetDefinitionHasCapability(*definition,WidgetCapability::ClusterContainer);
}

binding::TypeRef applicationControlBooleanColorsType() {
    using binding::TypeRef;
    auto colors=TypeRef::cluster({"foreground_color","background_color"},
        {TypeRef::primitive("u32"),TypeRef::primitive("u32")});
    colors.fieldNames={"Foreground Color","Background Color"};
    return TypeRef::array(std::move(colors));
}

binding::TypeRef applicationControlEnabledStateType() {
    using binding::TypeRef;
    auto state=TypeRef::enumeration("frog.widget.enabled_state",TypeRef::primitive("u8"));
    state.choiceKind=binding::ChoiceKind::Enum;
    state.choices={{"enabled","Enabled",0,false,true},{"disabled","Disabled",1,false,true},
        {"grayed","Disabled and Grayed",2,false,true}};
    return state;
}

bool applicationControlWidgetAppearanceMember(std::string_view classId,std::string_view member) noexcept {
    if(member=="boolean_text.text")return applicationControlBooleanColorsAvailable(classId);
    if(member=="interaction.disabled_state") {
        const auto *definition=findWidgetDefinitionByClassId(applicationControlReferenceWidgetBase(classId));
        return classId=="frog.control" ||
            (definition && widgetDefinitionHasCapability(*definition,WidgetCapability::EnabledState));
    }
    return member=="interaction.visible" && binding::referenceClassAssignable(classId,"frog.control");
}
ApplicationControlMemberDescriptor applicationQuitMethod() {
    ApplicationControlMemberDescriptor member;
    member.id="application.quit";
    member.label="Quit Application";
    member.kind=ApplicationControlMemberKind::Method;
    member.authoringAvailable=true;
    member.runtimeAvailable=true;
    member.parameters={{"quit","Quit?",binding::TypeRef::primitive("bool"),ApplicationControlParameterDirection::In,false,"true"}};
    member.help="Finish this running application when Quit? is true. An unwired input defaults to true.";
    return member;
}

ApplicationControlMemberDescriptor applicationControlPanelVisibilityMethod(bool open) {
    ApplicationControlMemberDescriptor member;
    member.kind=ApplicationControlMemberKind::Method;
    member.id=open?"front_panel.open":"front_panel.close";
    member.label=open?"Front Panel.Open":"Front Panel.Close";
    member.group="Methods";
    member.authoringAvailable=true;
    member.help="Shows or hides the front panel of the referenced program.";
    if(open)member.parameters={
        {"activate","Activate",binding::TypeRef::primitive("bool"),ApplicationControlParameterDirection::In,false,"true"},
        {"state","State",binding::TypeRef::primitive("u32"),ApplicationControlParameterDirection::In,false,"1"}};
    return member;
}

bool applicationControlHasReferenceInput(const ApplicationControlNode &node) noexcept {
    return node.kind!=ApplicationControlKind::Reference &&
        (node.kind!=ApplicationControlKind::Property || node.target.kind==ApplicationControlTargetKind::Unbound);
}

std::string applicationControlParameterPortId(std::string_view id,ApplicationControlPortDirection direction) {
    return "parameter:"+std::string(id)+(direction==ApplicationControlPortDirection::Input?":in":":out");
}
std::vector<ApplicationControlPort> applicationControlMethodPorts(const ApplicationControlMemberDescriptor &method,
    std::span<const ApplicationControlParameterBinding> bindings) {
    using D=ApplicationControlPortDirection;
    std::vector<ApplicationControlPort> result;
    if(method.kind!=ApplicationControlMemberKind::Method)return result;
    if(method.resultType && method.resultType->known() &&
        !(method.resultType->kind==binding::TypeKind::Primitive && method.resultType->name=="void"))
        result.push_back({"result",method.label,0U,D::Output,*method.resultType,false,{}});
    for(std::size_t i=0;i<method.parameters.size();++i) {
        const auto &param=method.parameters[i];
        const auto enabled=std::find_if(bindings.begin(),bindings.end(),[&](const auto &p){return p.id==param.id;});
        if(!param.required && enabled!=bindings.end() && !enabled->enabled)continue;
        if(param.direction!=ApplicationControlParameterDirection::Out)
            result.push_back({applicationControlParameterPortId(param.id,D::Input),param.label,i+1U,D::Input,param.type,param.required,param.defaultValue});
        if(param.direction!=ApplicationControlParameterDirection::In)
            result.push_back({applicationControlParameterPortId(param.id,D::Output),param.label,i+1U,D::Output,param.type,false,{}});
    }
    return result;
}
} // namespace frog::native_engine
