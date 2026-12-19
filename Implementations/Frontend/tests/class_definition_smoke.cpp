// SPDX-License-Identifier: Apache-2.0
#include "frog_native_engine/ClassDefinition.hpp"
#include "frog_native_engine/ClassProgram.hpp"
#include "frog_native_engine/FrogDraftData.hpp"
#include "frog_native_engine/Sha256.hpp"
#include "frog_native_engine/DraftFrontendPreparation.hpp"
#include "frog_native_engine/DraftClassProjection.hpp"
#include "frog_native_engine/ClassAuthoring.hpp"
#include "frog_native_engine/DraftInterfaceInspection.hpp"
#include "frog_native_engine/DiagramBindingResolver.hpp"
#include "frog_native_engine/WidgetTypedValueSource.hpp"
#include "frog_native_engine/WidgetBindingType.hpp"

#include <algorithm>
#include <array>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <set>

namespace {
using namespace frog::native_engine;
using binding::TypeRef;

void check(bool condition, const char *message) {
    if (!condition) throw std::runtime_error(message);
}

source::JsonValue value(std::string_view text) {
    return source::parseJson(text, nullptr, source::JsonNumberPolicy::PreserveLexeme).value();
}

void emptyObjectControlDefault() {
    constexpr std::string_view uri="fixture:/entry.frog";
    constexpr std::string_view draft=R"({"format":"frog.document.draft","draft_revision":10,"language":"FROG",
        "title":"Entry control","classes":[{"id":"comparator","path":"Compare.fclass","revision":1}],
        "frontPanel":{"widgets":[{"id":"compare","classId":"frog.widgets.variant_control",
        "label":"Comparator","role":"control","valueType":"object<\"comparator\">",
        "bounds":{"x":0,"y":0,"width":80,"height":24}}]},"diagram":{"nodes":[],"edges":[]}})";
    ClassDefinition definition{"comparator", "Comparator", 1, {}, {}, {}};
    const DraftDependencyResolver resolver=[&](const DraftDependencyRequest &request) {
        if(request.kind!=DraftDependencyKind::ClassDefinition||request.authoredReference!="Compare.fclass")
            return DraftDependencyResult{};
        return DraftDependencyResult{DraftDependencyState::Present,"fixture:/Compare.fclass","comparator","1",{},
            std::make_shared<const std::string>(writeClassDefinition(definition)),{}};
    };
    const auto project=[&](std::string_view text) {
        auto source=readFrogDraftData(text);
        check(source.has_value(),"An entry Object control is unreadable");
        auto closure=captureDraftClassProgram(*source,uri,resolver);
        check(closure.accepted(),"Entry Object control dependency could not be captured");
        return projectDraftClassOperations(*source,value(text),closure,uri,hashing::sha256Hex(text),resolver,true);
    };
    const auto projected=project(draft);
    check(projected.accepted(),"An empty nominal class control must accept its declared default");
    const auto *widget=projected.document.widgets.widgetById("compare");
    const auto initial=widget?typedWidgetSourceValue(*widget):std::nullopt;
    check(initial&&initial->member("class:concrete")&&initial->member("class:concrete")->string=="1"&&widget->defaultData,
        "The entry control must carry a checked class record instead of a zero discriminator");
    const auto reopened=readFrogDraftData(draft);
    check(reopened&&project(serializeFrogDraftData(*reopened)).accepted(),"Reopening the nominal control lost its default");
    auto invalid=std::string(draft);
    const auto at=invalid.find("\"bounds\"");
    invalid.insert(at,R"("props":{"variant.payload":"{\"value\":false}"},)");
    auto rejected=project(invalid);
    check(!rejected.accepted()&&rejected.issues.front().code=="class.object_factory_required",
        "A Variant payload must not initialize a nominal Object control");
    definition.fields.push_back({"offset","Offset",TypeRef::primitive("i64"),value("4")});
    rejected=project(draft);
    check(!rejected.accepted()&&rejected.issues.front().code=="class.object_factory_required",
        "Object controls with private data still require a verified initializer");
}

ClassMethod measure(std::string_view owner, std::string id, std::optional<ClassOverride> base = {}) {
    return {std::move(id), "Mesurer", {std::string(owner) + ".measure", "Mesurer.frog", 1},
        ClassVisibility::Public, ClassDispatch::Dynamic, std::move(base),
        {{"receiver", std::string(owner) + ".self", true, ClassPortKind::Object, {}},
         {"result", std::string(owner) + ".reading", false, ClassPortKind::Data, TypeRef::primitive("i64")}}};
}

ClassDefinitions sensors() {
    const ClassDependency parent{"sensor", "Capteur.fclass", 1};
    ClassDefinition sensor{"sensor", "Capteur", 1, {},
        {{"offset", "Offset", TypeRef::primitive("i64"), value("9007199254740993")}}, {measure("sensor", "measure")}};
    sensor.methods.push_back({"set-offset", "Set Offset", {"sensor.offset", "Set Offset.frog", 1},
        ClassVisibility::Public, ClassDispatch::Static,
        {}, {{"receiver", "self-in", true, ClassPortKind::Object, {}},
             {"offset", "offset", true, ClassPortKind::Data, TypeRef::primitive("i64")},
             {"updated", "self-out", false, ClassPortKind::Object, {}}}});
    for (const auto visibility : {ClassVisibility::Private, ClassVisibility::Protected}) {
        auto helper = measure("sensor", visibility == ClassVisibility::Private ? "private" : "protected");
        helper.implementation.id = "sensor." + helper.id;
        helper.implementation.path = helper.id + ".frog";
        helper.dispatch = ClassDispatch::Static;
        helper.visibility = visibility;
        sensor.methods.push_back(std::move(helper));
    }
    ClassDefinition analog{"analog", "Analogique", 1, parent,
        {{"offset", "Calibration", TypeRef::primitive("i64"), value("-3")}},
        {measure("analog", "measure-analog", ClassOverride{"sensor", "measure"})}};
    ClassDefinition digital{"digital", "Numérique", 1, parent,
        {{"resolution", "Résolution", TypeRef::primitive("u32"), value("8")}},
        {measure("digital", "measure-digital", ClassOverride{"sensor", "measure"})}};
    ClassDefinition inherited{"inherited", "Hérité", 1, parent, {}, {}};
    ClassDefinition other{"other", "Sans relation", 1, {}, sensor.fields, {}};
    return {{sensor.id, sensor}, {analog.id, analog}, {digital.id, digital},
        {inherited.id, inherited}, {other.id, other}};
}

void rejects(ClassDefinitions invalid, std::string_view code, std::string_view pointer) {
    std::vector<ClassIssue> issues;
    check(!ClassHierarchy::validate(std::move(invalid), issues), "Invalid hierarchy accepted");
    check(std::any_of(issues.begin(), issues.end(), [&](const auto &issue) {
        return issue.code == code && issue.pointer == pointer;
    }), "Missing located class diagnostic");
}

void classPresentationAndAccess() {
    auto definitions = sensors();
    auto &owner = definitions.at("sensor");
    const auto legacyBytes = writeClassDefinition(owner);
    const auto legacy = readClassDefinition(legacyBytes);
    check(legacy && legacy->description.empty() && legacy->documentationUrl.empty() && !legacy->wireColor &&
        legacy->friends.empty() && !legacy->methods.front().descendantsMustOverride &&
        !legacy->methods.front().overridesMustCallParent && writeClassDefinition(*legacy) == legacyBytes,
        "An older class acquired authored presentation or policy while reopening");

    std::vector<ClassIssue> issues;
    const auto oldHierarchy = ClassHierarchy::validate(definitions, issues);
    check(oldHierarchy && issues.empty(), "Class presentation fixture is not valid");
    owner.description = "Calibration de référence\nSecond paragraphe";
    owner.documentationUrl = "guides/Capteur.html#calibration";
    owner.wireColor = 0x3ac878;
    definitions.at("digital").wireColor = 0; // Black is an explicit choice, not inheritance.
    const auto authoredBytes = writeClassDefinition(owner);
    const auto reopened = readClassDefinition(authoredBytes);
    check(reopened && reopened->description == owner.description && reopened->documentationUrl == owner.documentationUrl &&
        reopened->wireColor == owner.wireColor && reopened->revision == legacy->revision &&
        writeClassDefinition(*reopened) == authoredBytes, "Class metadata did not round-trip independently of the revision");
    const auto hierarchy = ClassHierarchy::validate(definitions, issues);
    check(hierarchy && hierarchy->effectiveWireColor("sensor") == owner.wireColor &&
        hierarchy->effectiveWireColor("analog") == owner.wireColor && hierarchy->effectiveWireColor("digital") == 0 &&
        !hierarchy->effectiveWireColor("other") && !hierarchy->effectiveWireColor("missing") &&
        hierarchy->lowerDefaultObject("analog", "/object") == oldHierarchy->lowerDefaultObject("analog", "/object"),
        "Class wire inheritance or documentation changed the executable object");
    auto invalid = authoredBytes;
    const auto color = invalid.find(std::to_string(*owner.wireColor));
    check(color != std::string::npos, "The class codec did not encode the packed RGB color");
    invalid.replace(color, std::to_string(*owner.wireColor).size(), "16777216");
    std::string error;
    check(!readClassDefinition(invalid, &error) && error.starts_with("/wire_color"),
        "Class codec accepted a color beyond RGB");

    auto styled = definitions;
    auto &styledParent = styled.at("sensor");
    styledParent.wireColor.reset();
    styledParent.wireStyle = ClassWireStyle{0x579ACC, 0xF8DF95, 0x444450, 8, 5, ClassWirePattern::Dashed};
    styled.at("analog").studioWireStyle = true;
    const auto richBytes = writeClassDefinition(styledParent);
    const auto rich = readClassDefinition(richBytes);
    const auto studio = readClassDefinition(writeClassDefinition(styled.at("analog")));
    check(rich && rich->wireStyle == styledParent.wireStyle && !rich->wireColor &&
        rich->revision == styledParent.revision && writeClassDefinition(*rich) == richBytes &&
        studio && studio->studioWireStyle && !studio->wireStyle, "Explicit class wire modes did not round-trip");
    const auto richHierarchy = ClassHierarchy::validate(styled, issues);
    check(richHierarchy && richHierarchy->wireStyleOwner("inherited")->id == styledParent.id &&
        richHierarchy->effectiveWireColor("inherited") == styledParent.wireStyle->foreground &&
        richHierarchy->wireStyleOwner("analog")->studioWireStyle && !richHierarchy->effectiveWireColor("analog") &&
        richHierarchy->effectiveWireColor("digital") == 0, "Wire style inheritance ignored an explicit override");
    auto invalidStyle = richBytes;
    const auto centerWidth = invalidStyle.find("\"center_width\":5");
    check(centerWidth != std::string::npos, "The class codec did not encode the center width");
    invalidStyle[centerWidth + std::string_view{"\"center_width\":"}.size()] = '9';
    check(!readClassDefinition(invalidStyle, &error) && error.starts_with("/wire_style"),
        "Class codec accepted a stroke with a center wider than its border");

    auto outsider = measure("other", "outsider");
    outsider.implementation.path = "Other Measure.frog";
    definitions.at("other").methods.push_back(std::move(outsider));
    owner.methods.at(1).visibility = ClassVisibility::Community;
    owner.friends = {{"analog", "child/Analogique.fclass", 1}};
    const auto communityBytes = writeClassDefinition(owner);
    const auto reopenedCommunity = readClassDefinition(communityBytes);
    check(reopenedCommunity && reopenedCommunity->friends == owner.friends &&
        reopenedCommunity->methods.at(1).visibility == ClassVisibility::Community,
        "Community or friend reference was lost on Save/Open");
    const auto friends = ClassHierarchy::validate(definitions, issues);
    const ClassCallTarget member{"sensor", "set-offset"};
    check(friends && friends->canAccess(ClassCallTarget{"sensor", "private"}, member) &&
        friends->canAccess(ClassCallTarget{"analog", "measure-analog"}, member) &&
        !friends->canAccess(ClassCallTarget{"analog", "invented-member"}, member) &&
        !friends->canAccess(ClassCallTarget{"other", "outsider"}, member) && !friends->canAccess({}, member),
        "Community did not require same-class or known explicit friend member access");

    auto bad = definitions;
    bad.at("sensor").friends.push_back(owner.friends.front());
    rejects(std::move(bad), "class.friend_dependency", "/friends/1");
    bad = definitions;
    bad.at("sensor").friends.front().revision = 2;
    rejects(std::move(bad), "class.friend_dependency", "/friends/0");
    bad = definitions;
    bad.at("sensor").methods.at(1).dispatch = ClassDispatch::Dynamic;
    rejects(std::move(bad), "class.community_dispatch", "/methods/1/visibility");
    bad = definitions;
    bad.at("sensor").methods.at(1).overridesMustCallParent = true;
    rejects(std::move(bad), "class.static_override_policy", "/methods/1/override_policy");

    owner.friends.clear();
    const auto removed = ClassHierarchy::validate(std::move(definitions), issues);
    check(removed && !removed->canAccess(ClassCallTarget{"analog", "measure-analog"}, member),
        "Removing the friend retained Community access");
}

void fieldPresentationContract(ClassDefinitions definitions) {
    auto &sensor = definitions.at("sensor");
    auto &analog = definitions.at("analog");
    const auto second = prepareClassField("online", "Online", "bool", "true");
    check(second.has_value(), "Class editor refused a Boolean field");
    sensor.fields.push_back(*second);

    const auto legacyBytes = writeClassDefinition(sensor);
    const auto legacy = readClassDefinition(legacyBytes);
    check(legacy && !legacy->fields[0].layout && !legacy->fields[1].layout &&
        writeClassDefinition(*legacy) == legacyBytes, "Reading a legacy class invented field layout");

    std::vector<ClassIssue> issues;
    const auto previousHierarchy = ClassHierarchy::validate(definitions, issues);
    check(previousHierarchy && issues.empty(), "Class layout fixture has invalid semantics");
    const auto previousRecord = previousHierarchy->recordLayout("analog");
    check(previousRecord.has_value(), "Class layout fixture has no Record carrier");

    sensor.fields[0].layout = Rect{36.25, 132.5, 90.25, 24.5};
    sensor.fields[1].layout = Rect{216.5, 27.25, 36.5, 24.25};
    analog.fields[0].layout = Rect{168.25, 62.5, 108.25, 24.5};
    const auto movedBytes = writeClassDefinition(sensor);
    auto moved = readClassDefinition(movedBytes);
    check(moved && writeClassDefinition(*moved) == movedBytes, "Class layout did not round-trip exactly");
    check(moved->fields[0].layout && moved->fields[1].layout &&
        moved->fields[0].id == "offset" && moved->fields[0].layout->x == 36.25 &&
        moved->fields[0].layout->y == 132.5 && moved->fields[0].layout->width == 90.25 &&
        moved->fields[0].layout->height == 24.5 && moved->fields[1].id == "online" &&
        moved->fields[1].layout->x == 216.5 && moved->fields[1].layout->y == 27.25 &&
        moved->fields[1].layout->width == 36.5 && moved->fields[1].layout->height == 24.25,
        "Class field rectangles did not stay associated with the expected identities");
    for (auto &field : moved->fields) field.layout.reset();
    check(writeClassDefinition(*moved) == legacyBytes,
        "Moving fields changed their logical order, defaults, types or class revision");

    const auto movedHierarchy = ClassHierarchy::validate(definitions, issues);
    check(movedHierarchy && issues.empty(), "Field geometry changed the class hierarchy");
    const auto movedRecord = movedHierarchy->recordLayout("analog");
    const ClassCallTarget accessor{"sensor", "set-offset"};
    const auto oldAccessor = previousHierarchy->lowerPrivateField(accessor, "analog", "offset", true, "");
    const auto newAccessor = movedHierarchy->lowerPrivateField(accessor, "analog", "offset", true, "");
    check(movedRecord && movedRecord->schema == previousRecord->schema &&
        movedRecord->discriminants == previousRecord->discriminants &&
        oldAccessor && newAccessor && *oldAccessor == *newAccessor,
        "Changing presentation modified the existing accessor or Record carrier");

    sensor.fields.push_back({"scale", "Scale", TypeRef::primitive("i64"), value("83")});
    const auto originalHierarchy = ClassHierarchy::validate(definitions, issues);
    std::swap(sensor.fields[0], sensor.fields[2]);
    const auto reordered = readClassDefinition(writeClassDefinition(sensor));
    check(reordered && reordered->revision == sensor.revision && reordered->fields[0].id == "scale" &&
        reordered->fields[2].id == "offset" && reordered->fields[2].layout &&
        reordered->fields[2].layout->x == 36.25 && reordered->fields[2].layout->y == 132.5,
        "Reopening after a private field permutation lost field identity, layout or class revision");
    sensor = *reordered;
    const auto reorderedHierarchy = ClassHierarchy::validate(definitions, issues);
    const auto checkValues = [&](const ClassHierarchy &hierarchy) {
        const auto layout = hierarchy.recordLayout("sensor");
        const auto offset = hierarchy.privateRecordSlot(accessor, "sensor", "offset");
        const auto scale = hierarchy.privateRecordSlot(accessor, "sensor", "scale");
        if (!layout || !offset || !scale || *offset == *scale) return false;
        const auto record = hierarchy.defaultRecord("sensor", *layout);
        return record && record->member(*offset) && record->member(*scale) &&
            record->member(*offset)->string == "9007199254740993" && record->member(*scale)->string == "83";
    };
    check(originalHierarchy && reorderedHierarchy && checkValues(*originalHierarchy) && checkValues(*reorderedHierarchy),
        "A same-type private field permutation changed the accessor slot or its default value");

    const auto malformed = [](std::string_view layout) {
        return std::string{R"({"format":"frog.class","version":1,"id":"broken","name":"Broken","revision":1,"parent":null,"fields":[{"id":"field","label":"Field","type":"bool","default":false,"layout":)"}
            + std::string(layout) + R"(}],"methods":[]})";
    };
    std::string error;
    for (const auto layout : {R"({"x":4,"y":5,"width":0,"height":10})",
        R"({"x":4,"y":5,"width":15,"height":-10})",
        R"({"x":1e100,"y":5,"width":15,"height":10})",
        R"({"x":4,"y":5,"width":15})", R"({"x":4,"y":5,"width":15,"height":10,"extra":2})", "null"}) {
        check(!readClassDefinition(malformed(layout), &error) && error.starts_with("/fields/0/layout"),
            "Class reader failed to locate malformed presentation in the field");
    }
}

void typedPrivateFields() {
    auto ring = TypeRef::primitive("u32");
    ring.choiceKind = binding::ChoiceKind::Ring;
    ring.choices = {{"exact", "Exact", 9}};
    auto enumeration = TypeRef::enumeration("author.mode", TypeRef::primitive("u8"));
    enumeration.choiceKind = binding::ChoiceKind::Enum;
    enumeration.choices = {{"stop", "Stop", 0}, {"go", "Go", 1}};
    const auto grid = TypeRef::array(TypeRef::primitive("i64"), 2);
    const auto gridDefault = value(R"({"shape":[2,2],"elements":[9007199254740993,-2,17,42]})");
    auto ringField = prepareClassField("choice", "Choice", ring, value("9"));
    auto enumField = prepareClassField("mode", "Mode", enumeration, value("1"));
    auto arrayField = prepareClassField("samples", "Samples", grid, gridDefault);
    check(ringField && enumField && arrayField, "Class lost an exact Ring, Enum or rank-two Array default");
    check(ringField->type.choiceKind == binding::ChoiceKind::None && binding::fullTypeEqual(enumField->type, enumeration),
        "The Ring catalogue entered the field's type or the Enum domain was erased");
    check(!prepareClassField("mode", "Mode", enumeration, value("2")), "Undeclared Enum value accepted");
    check(!prepareClassField("samples", "Samples", grid, value(R"({"shape":[1,2],"elements":[42]})")),
        "An Array default with a mismatched shape was accepted");
    ringField->presentation = value(R"({"classId":"frog.widgets.ring_control","catalogue":["Exact"]})");
    ClassDefinitions definitions = sensors();
    auto &sensor = definitions.at("sensor");
    sensor.fields.insert(sensor.fields.end(), {*ringField, *enumField, *arrayField});
    const auto bytes = writeClassDefinition(sensor);
    const auto reopened = readClassDefinition(bytes);
    check(reopened && writeClassDefinition(*reopened) == bytes && reopened->revision == sensor.revision &&
        reopened->fields[1].presentation && reopened->fields[1].presentation->member("catalogue") &&
        binding::fullTypeEqual(reopened->fields[2].type, enumeration) && reopened->fields[3].type == grid &&
        reopened->fields[3].defaultValue.member("elements")->array.front().string == "9007199254740993",
        "Class codec projected a numeric lexeme, lost a domain/shape or changed presentation identity");
    std::vector<ClassIssue> issues;
    auto hierarchy = ClassHierarchy::validate(definitions, issues);
    check(hierarchy && issues.empty(), "The class member closure refused the new stored fields");
    const auto object = hierarchy->lowerDefaultObject("analog", "/object");
    check(object.has_value(), "Object default lost an inherited typed field");
    sensor.fields[1].presentation = value(R"({"classId":"frog.widgets.ring_control","catalogue":["Renamed"]})");
    hierarchy = ClassHierarchy::validate(std::move(definitions), issues);
    check(hierarchy && hierarchy->lowerDefaultObject("analog", "/object") == object,
        "A presentation-only change affected the executable object default");
    for (const auto *field : {&*enumField,&*arrayField}) {
        const auto widget = makeClassValueWidget(field->type,field->defaultValue,field->id,true);
        const auto literal = widget ? typedWidgetSourceValue(*widget) : std::nullopt;
        check(widget && binding::widgetType(*widget).type == field->type && literal,
            "Native class carrier lost the exact type");
        if (field->id == "mode") check(literal->string == "1", "Native Enum lost its selected item");
        else {
            const auto *shape = literal->member("shape"), *elements = literal->member("elements");
            check(shape && shape->array.size() == 2 && shape->array[0].string == "2" && shape->array[1].string == "2" &&
                elements && elements->array.size() == 4 && elements->array.front().string == "9007199254740993" &&
                elements->array[1].string == "-2" && elements->array[2].string == "17" && elements->array[3].string == "42",
                "Native Array lost its shape or exact defaults");
        }
    }

    const auto layout = hierarchy->recordLayout("analog");
    const auto defaults = layout ? hierarchy->defaultRecord("analog", *layout) : std::nullopt;
    check(layout && defaults, "Mixed class Record has no exact default");
    FrogDraftData document;
    document.title = "Mixed class Record port carriers";
    for (const bool input : {true, false}) {
        const std::string id = input ? "receiver" : "result";
        ClassIssue issue;
        auto widget = makeClassValueWidget(layout->schema, *defaults, id, input, &issue);
        if (!widget) throw std::runtime_error(issue.message);
        const auto *cluster = clusterContainerState(*widget);
        check(cluster && widget->role == (input ? "control" : "indicator"),
              "Mixed class Record has the wrong port role");
        const auto array = std::find_if(cluster->elements.begin(), cluster->elements.end(),
            [](const auto &field) { return field.widget && isArrayWidget(*field.widget); });
        check(array != cluster->elements.end() &&
              array->widget->classId == (input ? "frog.widgets.array_control" : "frog.widgets.array_indicator") &&
              arrayContainerState(*array->widget)->shape == std::vector<std::uint32_t>{2, 2},
              "Mixed class Record lost the real Array role or its exact shape");
        widget->bounds.x = input ? 30 : 240;
        widget->defaultData = serializeArrayElementWidget(*widget);
        DiagramNode terminal;
        terminal.id = id + "-terminal";
        terminal.kind = "widget_value";
        terminal.widgetId = id;
        terminal.type = diagramTerminalValueType(*widget);
        document.widgets.addObject({id, widget->bounds, std::move(*widget)});
        document.diagramNodes.push_back(std::move(terminal));
    }
    document.diagramEdges.push_back({"mixed-record", {"receiver-terminal", "value"}, {"result-terminal", "value"}});
    const auto migrated = prepareDraftFrontend(serializeFrogDraftData(document), "fixture:/MixedClassCarriers.frog", {}, {});
    if (!migrated.accepted()) {
        std::string why = "Mixed class Record failed native widget migration:";
        for (const auto &diagnostic : migrated.diagnostics)
            why += "\n" + diagnostic.code + " at " + diagnostic.sourcePath + ": " + diagnostic.message;
        throw std::runtime_error(why);
    }
}

void run() {
    classPresentationAndAccess();
    std::string fieldError;
    const auto preparedField = prepareClassField("offset", "Offset", "i64", "9007199254740993", &fieldError);
    check(preparedField && preparedField->defaultValue.string == "9007199254740993" && fieldError.empty(),
        "Class editor projected an exact field default through binary64");
    check(!prepareClassField("offset", "Offset", "i64", "1.5", &fieldError) && fieldError.starts_with("/default"),
        "Class editor accepted a nonintegral default");
    auto definitions = sensors();
    fieldPresentationContract(definitions);
    typedPrivateFields();
    const auto memberDraft=makeClassMemberDraft(definitions.at("sensor"),"set-offset",{"sensor","Capteur.fclass",1});
    if(!memberDraft.accepted())throw std::runtime_error(memberDraft.issues.front().message);
    const auto actualBindings=inspectFrogDraftInterfaceBindings(memberDraft.document->declaredInterface,
        memberDraft.document->widgets,memberDraft.document->diagramNodes,memberDraft.document->properties,{});
    if(!actualBindings.empty())throw std::runtime_error("Ordinary native member authoring: "+actualBindings.front().code+": "+actualBindings.front().message);
    const auto memberRoundTrip=readFrogDraftData(serializeFrogDraftData(*memberDraft.document));
    check(memberRoundTrip&&memberRoundTrip->properties.classSource==memberDraft.document->properties.classSource,
        "New native member attribution did not survive Save/Open");
    std::vector<ClassIssue> connectorIssues;
    const auto adopted=adoptClassMemberConnector(definitions.at("sensor"),"set-offset",*memberDraft.document,connectorIssues);
    check(adopted&&connectorIssues.empty()&&writeClassDefinition(*adopted)==writeClassDefinition(definitions.at("sensor")),
        "Explicit actual connector adoption changed stable identities or signature slots");
    auto foreignMember=*memberDraft.document;foreignMember.properties.classSource.member->classId="foreign";
    check(!adoptClassMemberConnector(definitions.at("sensor"),"set-offset",foreignMember,connectorIssues)&&
        !connectorIssues.empty(),"Connector adoption accepted a member of another class");
    for (auto &[id, definition] : definitions) {
        const auto bytes = writeClassDefinition(definition);
        std::string error;
        const auto read = readClassDefinition(bytes, &error);
        if (!read) throw std::runtime_error(error);
        check(read->id == id && writeClassDefinition(*read) == bytes, "Lossy class round trip");
        definition = *read;
    }
    auto renamed = definitions;
    renamed.at("sensor").name = "Capteur renommé";
    renamed.at("sensor").methods[0].name = "Lire";
    renamed.at("sensor").methods[0].implementation.path = "Lire.frog";
    std::vector<ClassIssue> issues;
    const auto hierarchy = ClassHierarchy::validate(std::move(renamed), issues);
    check(hierarchy.has_value() && issues.empty(), "Renaming broke nominal identity");
    const ClassCallTarget measure{"sensor", "measure"}, setOffset{"sensor", "set-offset"};
    const ClassCallTarget member{"analog", "measure-analog"};
    ClassIssue overrideIssue;
    const auto override=makeClassOverride(*hierarchy,definitions.at("inherited"),{"sensor","measure"},
        "inherited.custom",{"inherited.custom.impl","Custom.frog",1},&overrideIssue);
    check(override&&override->overrides==ClassOverride{"sensor","measure"}&&override->ports[0].slot=="receiver"&&
        override->ports[0].publicPortId!="sensor.self","Override authoring did not specialize the inherited connector with stable independent identities");
    auto child=definitions.at("inherited");child.methods.push_back(*override);
    const auto overrideDraft=makeClassMemberDraft(child,override->id,{"inherited","Herite.fclass",1});
    check(overrideDraft.accepted(),"Native authoring cannot realize a specialized object connector");
    check(!makeClassOverride(*hierarchy,definitions.at("inherited"),{"sensor","private"},
        "bad.override",{"bad.override.impl","Bad.frog",1}),"Private/static method became an overridable dynamic slot");
    check(hierarchy->assignable("analog", "sensor"), "No upcast");
    std::vector<DiagramNode> objectNodes(2);
    objectNodes[0].id="child-source";objectNodes[0].kind="frog_call";
    objectNodes[0].callPorts.push_back({"value","value",{},{},TypeRef::object("analog").canonical(),false});
    objectNodes[1].id="parent-target";objectNodes[1].kind="frog_call";
    objectNodes[1].callPorts.push_back({"object","object",{},{},TypeRef::object("sensor").canonical(),true});
    objectNodes[1].callPorts.push_back({"unrelated", "unrelated", {}, {}, TypeRef::object("other").canonical(), true});
    objectNodes[1].callPorts.push_back({"payload", "payload", {}, {}, "variant", true});
    DiagramEdge objectWire;objectWire.id="object-upcast";objectWire.from={"child-source","value"};objectWire.to={"parent-target","object"};
    std::vector<DiagramEdge> objectWires{objectWire};
    FrogWidgetDataView qualified(std::span<const SceneObject>{},{},8,{},nullptr,nullptr,{},&*hierarchy);
    binding::TypeResolver qualifiedResolver(objectNodes,objectWires,qualified);
    check(qualifiedResolver.connection(objectWire).accepted(),"Existing resolver consumers cannot use a borrowed common class context");
    const auto unrelatedWire = qualifiedResolver.connection(objectWire.from, {"parent-target", "unrelated"});
    check(!unrelatedWire.accepted() && unrelatedWire.code == "class.unrelated_types",
        "An unrelated nominal receiver must report the captured hierarchy's rejection");
    const auto boxedWire = qualifiedResolver.connection(objectWire.from, {"parent-target", "payload"});
    check(boxedWire.status == binding::ResolutionStatus::Coercion && boxedWire.code == "binding.variant_box",
        "A Variant receiver must box the nominal source value");
    binding::TypeResolver unqualifiedResolver(objectNodes,objectWires,{});
    check(!unqualifiedResolver.connection(objectWire).accepted(),"A canvas-free structural pass invented inheritance without a qualified context");
    check(!hierarchy->assignable("sensor", "analog") && !hierarchy->assignable("other", "sensor"), "Unsafe nominal conversion");
    check(!hierarchy->canAccess({}, {"sensor", "protected"}) &&
        hierarchy->canAccess(member, {"sensor", "protected"}), "Incorrect protected access");
    check(!hierarchy->canAccess(member, {"sensor", "private"}) &&
        hierarchy->canAccess(setOffset, {"sensor", "private"}), "Incorrect private method access");
    check(hierarchy->dispatchTargets("sensor", measure, {}).size() == 4, "Wrong candidate closure");
    const auto targets = hierarchy->dispatchTargets("sensor", measure, {});
    check(targets.at("analog") == member && targets.at("digital") == ClassCallTarget{"digital", "measure-digital"} &&
        targets.at("sensor") == measure && targets.at("inherited") == measure, "Wrong dynamic override or inheritance");
    check(hierarchy->dispatchTargets("sensor", setOffset, {}).at("analog") == setOffset, "Incorrect static call");
    check(hierarchy->dispatchTargets("sensor", member, {}).empty(), "Invalid call through parent or override ID");
    const auto call = hierarchy->planDynamicCall("sensor", measure, {}, "/diagram/nodes/2");
    check(call && call->arms.size() == 4 && call->arms.front().implementation == member &&
        call->arms.front().concreteClassId == "analog" && call->selector.ports.back().type == "u32" &&
        call->selector.configurationSourcePointer == "/diagram/nodes/2", "Missing runtime discriminator plan");
    check(!hierarchy->planDynamicCall("sensor", setOffset, {}, "/diagram/nodes/3"), "Static member lowered as dynamic");
    const auto parentLayout = hierarchy->recordLayout("sensor");
    const auto childLayout = hierarchy->recordLayout("analog");
    const auto unrelatedLayout = hierarchy->recordLayout("other");
    check(parentLayout && childLayout && unrelatedLayout && parentLayout->schema == childLayout->schema &&
        parentLayout->schema != unrelatedLayout->schema, "Incorrect transport layouts");
    const auto offset = hierarchy->privateRecordSlot(setOffset, "sensor", "offset");
    const auto calibration = hierarchy->privateRecordSlot(member, "analog", "offset");
    check(offset && calibration && offset != calibration && !hierarchy->privateRecordSlot(member, "sensor", "offset") &&
        !hierarchy->privateRecordSlot(member, "analog", "resolution"), "Private field scope or identity is incorrect");
    const auto literal = hierarchy->lowerDefaultObject("analog", "/diagram/nodes/0");
    const auto update = hierarchy->lowerPrivateField(setOffset, "sensor", "offset", true, "/diagram/nodes/1");
    check(literal && update && literal->ports.front().type == update->ports.front().type &&
        update->ports.back().type == update->ports.front().type &&
        update->fieldPaths == std::vector<std::vector<std::string>>{{*offset}}, "Parent write does not keep the exact family carrier");
    check(!hierarchy->lowerPrivateField(member, "sensor", "offset", false, "/diagram/nodes/1"), "Private read lowered outside its owner");
    const auto sealed = canonicalObjectReferenceDescriptorFromAttributes(canonicalObjectReferenceAttributes(*update),
        update->configurationSourcePointer);
    check(sealed && *sealed == *update, "Record lowering did not pass the existing descriptor contract");
    const auto before = hierarchy->defaultRecord("analog", *parentLayout);
    check(before && before->member(*offset) && before->member(*calibration) &&
        before->member(*offset)->string == "9007199254740993" &&
        before->member(*calibration)->string == "-3" &&
        before->member("class:concrete")->string == std::to_string(parentLayout->discriminants.at("analog")),
        "Object literal lost concrete identity or exact defaults");
    auto branch = *before;
    branch.object[*offset] = value("7");
    check(before->member(*offset)->string == "9007199254740993" &&
        branch.member(*calibration)->string == "-3" &&
        branch.member("class:concrete")->string == before->member("class:concrete")->string, "Record copy changed sibling branch or concrete class");

    ClassImplementationInterface actual{"analog.measure", 1,
        {{"analog.self", true, ClassPortKind::Object, {}, "analog"},
         {"analog.reading", false, ClassPortKind::Data, TypeRef::primitive("i64"), {}}}};
    check(validateClassImplementation(definitions.at("analog"), 0, actual).empty(), "Valid implementation interface refused");
    actual.ports[0].objectClassId = "sensor";
    actual.id = "other";
    const auto invalid = validateClassImplementation(definitions.at("analog"), 0, actual);
    check(invalid.size() == 2 && invalid[0].pointer == "/methods/0/implementation" &&
        invalid[1].pointer == "/methods/0/ports/0", "Missing member connector diagnostics");

    auto bad = definitions;
    bad.erase("sensor");
    rejects(bad, "class.parent_dependency", "/parent");
    bad = definitions;
    bad.at("sensor").parent = ClassDependency{"analog", "Analogique.fclass", 1};
    rejects(bad, "class.inheritance_cycle", "/parent");
    bad = definitions;
    bad.at("analog").methods.front().ports.back().dataType = TypeRef::primitive("u64");
    rejects(bad, "class.override_signature", "/methods/0/overrides");
    bad = definitions;
    bad.at("sensor").fields[0].defaultValue = value("9223372036854775808");
    rejects(bad, "class.field_default", "/fields/0/default");
    bad = definitions;
    bad.at("sensor").methods[0].visibility = ClassVisibility::Private;
    rejects(bad, "class.private_dispatch", "/methods/0/visibility");
    check(!readClassDefinition(R"({"format":"frog.class","version":2})"), "Future format silently accepted");

    std::map<std::string, std::string> project{
        {"Analogique.fclass", writeClassDefinition(definitions.at("analog"))},
        {"Capteur.fclass", writeClassDefinition(definitions.at("sensor"))}};
    const ClassDependencyRoot root{"file:///example/main.frog", "/classes/0", {"analog", "Analogique.fclass", 1}};
    const auto resolve = [&](const DraftDependencyRequest &request) {
        DraftDependencyResult result;
        if (request.kind != DraftDependencyKind::ClassDefinition) return result;
        if (request.authoredReference == "Capteur.fclass")
            check(request.ownerUri == "file:///example/Analogique.fclass" && request.sourcePointer == "/parent",
                "Parent reference resolved relative to the wrong owner");
        if (const auto file = project.find(request.authoredReference); file != project.end()) {
            result.state = DraftDependencyState::Present;
            result.canonicalUri = "file:///example/" + file->first;
            result.bytes = std::make_shared<const std::string>(file->second);
        }
        return result;
    };
    const auto captured = captureClassHierarchy({&root, 1}, resolve);
    check(captured.hierarchy && captured.definitions.size() == 2 && captured.definitions[1].identity == "sensor" &&
        captured.definitions[1].sha256.size() == 64, "Capture did not seal the class closure");
    project.erase("Capteur.fclass");
    const auto missing = captureClassHierarchy({&root, 1}, resolve);
    check(!missing.hierarchy && missing.issues.size() == 1 && missing.issues[0].code == "class.dependency_unavailable" &&
        missing.issues[0].sourceUri == "file:///example/Analogique.fclass" && missing.issues[0].pointer == "/parent",
        "Missing parent not attributed to the correct source");
    auto changed = definitions.at("sensor");
    ++changed.revision;
    project.emplace("Capteur.fclass", writeClassDefinition(changed));
    const auto incompatible = captureClassHierarchy({&root, 1}, resolve);
    check(!incompatible.hierarchy && incompatible.issues.size() == 1 &&
        incompatible.issues[0].code == "class.dependency_identity" && incompatible.issues[0].pointer == "/parent",
        "A changed revision was silently substituted");
}

void actualMembers() {
    auto definitions=sensors();
    std::map<std::string,std::string,std::less<>> files;
    for(auto &[id,definition]:definitions) {
        for(auto &method:definition.methods) {
            method.implementation.path=method.implementation.id+".frog";
            FrogDraftData document;document.title=method.name;
            document.properties.classSource.member=ClassMemberIdentity{id,method.id,method.implementation.id,method.implementation.revision};
            document.declaredInterface.emplace();
            for(const auto &port:method.ports)check(document.declaredInterface->declarePort(port.input,port.publicPortId,
                port.kind==ClassPortKind::Object?TypeRef::object(id).canonical():port.dataType.canonical(),port.input?"required":""),"Could not author actual member connector");
            files.emplace(method.implementation.path,serializeFrogDraftData(document));
        }
        files.emplace(id+".fclass",writeClassDefinition(definition));
    }
    // Parent paths are authored in the owning .fclass, independently of names.
    files.emplace("Capteur.fclass",files.at("sensor.fclass"));
    const std::vector<ClassDependencyRoot> roots{{"fixture:/Main.frog","/classes/0",{"analog","analog.fclass",1}},
        {"fixture:/Main.frog","/classes/1",{"digital","digital.fclass",1}},
        {"fixture:/Main.frog","/classes/2",{"inherited","inherited.fclass",1}}};
    const DraftDependencyResolver resolve=[&](const DraftDependencyRequest &request) {
        DraftDependencyResult result;
        if(const auto found=files.find(request.authoredReference);found!=files.end()) {
            result.state=DraftDependencyState::Present;result.canonicalUri="fixture:/"+request.authoredReference;
            result.bytes=std::make_shared<const std::string>(found->second);
        }
        return result;
    };
    std::size_t sourceReads = 0;
    const auto counted = [&](const DraftDependencyRequest &request) {
        if (request.kind == DraftDependencyKind::Source) ++sourceReads;
        return resolve(request);
    };
    const auto metadata = captureClassHierarchy(roots, counted);
    check(metadata.hierarchy && sourceReads == 0, "Exploring class metadata loaded member diagrams");
    const auto capture=captureClassProgram(roots,counted);
    check(sourceReads == 6, "Each actual member must be resolved once per capture");
    if(!capture.accepted())throw std::runtime_error(capture.issues.empty()?capture.classes.issues.front().message:capture.issues.front().message);
    check(capture.methods.size()==6,"Actual member closure is incomplete");
    const ClassCallTarget member{"analog","measure-analog"};
    const auto *actual=capture.findMember(member);check(actual&&actual->document,"Missing immutable actual member");
    check(capture.attributeMember(actual->source.canonicalUri,actual->source.sha256)==member,"Actual member was not attributed");
    check(!capture.attributeMember("fixture:/copy.frog",actual->source.sha256),"Copied member annotation gained private privileges");
    check(!capture.attributeMember(actual->source.canonicalUri,hashing::sha256Hex("changed")),"Changed member bytes kept privileges");
    check(!capture.attributeMember(actual->source.canonicalUri,{}),"Unsealed source gained privileges");
    const auto saved=serializeFrogDraftData(*actual->document);
    const auto reopened=readFrogDraftData(saved);
    check(reopened&&reopened->properties.classSource==actual->document->properties.classSource,
        "Save/Open changed semantic member attribution");
    const auto assertRefused=[&](std::string_view code) {
        const auto rejected=captureClassProgram(roots,resolve);
        check(!rejected.accepted(),"Invalid actual member accepted");
        check(std::any_of(rejected.issues.begin(),rejected.issues.end(),[&](const auto &i){return i.code==code&&
            i.sourceUri=="fixture:/analog.fclass"&&!i.relatedSourceUri.empty();}),"Actual member refusal lost its declaration/member locations");
    };
    auto changed=*actual->document;
    changed.properties.classSource.member->implementationId="unrelated.member";
    files["analog.measure.frog"]=serializeFrogDraftData(changed);assertRefused("class.member_identity");
    changed=*actual->document;
    check(changed.declaredInterface->editPortForAuthoring("analog.self",true,TypeRef::object("analog").canonical(),
        true,TypeRef::object("sensor").canonical(),std::nullopt),"Could not edit negative connector fixture");
    files["analog.measure.frog"]=serializeFrogDraftData(changed);assertRefused("class.method_connector");
    files["analog.measure.frog"]=saved;
    check(captureClassProgram(roots,resolve).accepted(),"Restored actual member did not recover");

    // A legacy child can describe a stale type/direction while the two
    // actual implementations are still compatible. Neither source is repaired.
    const auto oldClass = files.at("analog.fclass");
    auto staleChild = definitions.at("analog");
    auto &staleMethod = staleChild.methods.front();
    const auto dataPort = std::find_if(staleMethod.ports.begin(), staleMethod.ports.end(),
        [](const auto &p){ return p.kind == ClassPortKind::Data; });
    check(dataPort != staleMethod.ports.end(), "Missing data slot in the actual override fixture");
    dataPort->input = !dataPort->input;
    const auto staleBytes = writeClassDefinition(staleChild);
    files["analog.fclass"] = staleBytes;
    sourceReads = 0;
    const auto repaired = captureClassProgram(roots, counted);
    check(repaired.accepted() && sourceReads == 6 && files.at("analog.fclass") == staleBytes &&
        files.at("analog.measure.frog") == saved, "A stale override projection defeated the actual pane");
    const auto *actualChild = repaired.classes.hierarchy->findMethod(member);
    check(actualChild && std::any_of(actualChild->ports.begin(), actualChild->ports.end(), [&](const auto &p) {
        return p.publicPortId == dataPort->publicPortId && p.slot == dataPort->slot && p.input != dataPort->input;
    }), "The override slot was rebound by caption or its stale direction");
    files["analog.fclass"] = oldClass;
    std::cout << "CLASS_CONNECTOR_CAPTURE metadata_reads=0 actual_reads=6 stale_override=accepted files_unchanged=1\n";

    const auto &hierarchy=*capture.classes.hierarchy;
    const auto analog=TypeRef::object("analog"),digital=TypeRef::object("digital"),parent=TypeRef::object("sensor");
    check(binding::parseType(analog.canonical()).type==analog,"Nominal object type did not round trip");
    check(hierarchy.connectObjects(analog,parent).accepted(),"Captured hierarchy refused a valid upcast");
    check(!hierarchy.connectObjects(parent,analog).accepted(),"Captured hierarchy admitted an implicit downcast");
    check(!hierarchy.connectObjects(analog,digital).accepted(),"Different child classes became structurally interchangeable");
    check(!binding::connect(analog,parent).accepted(),"Structural resolver invented inheritance without a captured hierarchy");
    const std::array selected{analog,digital};
    check(hierarchy.commonObjectType(selected)==parent,"Select did not find the declared common parent");
    check(!hierarchy.connectObjects(hierarchy.recordLayout("sensor")->schema,parent).accepted(),"A forged Record became an object");

    FrogDraftData source;source.properties.classSource.classes={{"analog","analog.fclass",1}};
    DiagramNode node;node.id="object";node.kind="frog_call";
    node.classOperation=ClassSourceOperation{ClassOperationKind::Default,{"analog","analog.fclass",1},{}};
    source.diagramNodes.push_back(node);
    const auto sourceCopy=readFrogDraftData(serializeFrogDraftData(source));
    check(sourceCopy&&sourceCopy->properties.classSource==source.properties.classSource&&
        sourceCopy->diagramNodes.front().classOperation==node.classOperation,"Object declaration did not survive Save/Open");

    auto &sensor = definitions.at("sensor");
    auto &base = sensor.methods.front();
    base.descendantsMustOverride = true;
    files["Capteur.fclass"] = writeClassDefinition(sensor);
    const auto abstract = captureClassProgram(roots, resolve);
    check(!abstract.accepted() && abstract.issues.size() == 1 &&
        abstract.issues.front().code == "class.override_required" && abstract.issues.front().classId == "inherited" &&
        abstract.issues.front().sourceUri == "fixture:/inherited.fclass" &&
        captureClassProgram(roots, resolve, ClassCapturePurpose::Authoring).accepted(),
        "A required override must block execution at the incomplete class, with authoring available");

    base.descendantsMustOverride = false;
    base.overridesMustCallParent = true;
    files["Capteur.fclass"] = writeClassDefinition(sensor);
    assertRefused("class.parent_call_required");
    for (const auto id : {"analog", "digital"}) {
        const auto &owner = definitions.at(id);
        const auto &implementation = owner.methods.front();
        const auto draft = makeClassMemberDraft(owner, implementation.id, {id, owner.id + ".fclass", 1}, true);
        check(draft.document.has_value(), "Unable to author an override forwarding to its parent");
        files[implementation.implementation.path] = serializeFrogDraftData(*draft.document);
    }
    const auto forwarded = captureClassProgram(roots, resolve);
    for (const auto &problem : forwarded.issues)
        std::cerr << problem.code << " " << problem.message << '\n';
    for (const auto &problem : forwarded.classes.issues)
        std::cerr << problem.code << " " << problem.message << '\n';
    check(forwarded.accepted() && forwarded.classes.hierarchy->requiresParentCall(member),
        "The authenticated member's parent call did not satisfy the obligation");
    const auto *forwardedMember = forwarded.findMember(member);
    check(forwardedMember != nullptr, "Lost the overriding implementation after adding a parent call");
    const auto &forwardedSource = forwardedMember->source;
    const auto projection = projectDraftClassOperations(*forwardedMember->document, value(*forwardedSource.bytes),
        forwarded, forwardedSource.canonicalUri, forwardedSource.sha256, resolve);
    check(projection.accepted() && projection.memberCalls.contains("call-parent") &&
        projection.memberCalls.at("call-parent") == ClassCallTarget{"sensor", "measure"} &&
        std::any_of(projection.document.diagramEdges.begin(), projection.document.diagramEdges.end(), [](const auto &edge) {
            return edge.to.nodeId == "call-parent" && edge.to.portId == "sensor.self";
        }), "The projected parent call did not target the ancestor body and translate connector IDs");

    base.overridesMustCallParent = false;
    auto &helper = sensor.methods.back();
    helper.visibility = ClassVisibility::Community;
    sensor.friends = {{"analog", "analog.fclass", 1}};
    files["Capteur.fclass"] = writeClassDefinition(sensor);
    const auto authorized = captureClassProgram(roots, resolve);
    check(authorized.accepted(), "The friend declaration could not capture the already loaded descendant");
    auto community = *forwardedMember->document;
    DiagramNode scopeCall;
    scopeCall.id = "scope-call";
    scopeCall.kind = "frog_call";
    scopeCall.type = "frog.studio.frog_call";
    scopeCall.classOperation = ClassSourceOperation{ClassOperationKind::StaticCall, {"sensor", "Capteur.fclass", 1}, helper.id};
    scopeCall.callPorts = *classOperationPorts(*scopeCall.classOperation, authorized);
    community.diagramNodes.push_back(std::move(scopeCall));
    DiagramEdge scopeWire;
    scopeWire.id = "scope-call-receiver";
    scopeWire.from = {"terminal.analog.self", "value"};
    scopeWire.to = {"scope-call", "sensor.self"};
    community.diagramEdges.push_back(std::move(scopeWire));
    files["analog.measure.frog"] = serializeFrogDraftData(community);
    const auto projectFriendMember = [&] {
        const auto captured = captureClassProgram(roots, resolve);
        check(captured.accepted(), "The class access fixture stopped capturing its members");
        const auto *callee = captured.findMember(member);
        check(callee != nullptr, "The class access fixture lost its authoring member");
        return projectDraftClassOperations(*callee->document, value(*callee->source.bytes), captured,
            callee->source.canonicalUri, callee->source.sha256, resolve);
    };
    const auto granted = projectFriendMember();
    check(granted.accepted() && granted.memberCalls.contains("scope-call") &&
        granted.memberCalls.at("scope-call") == ClassCallTarget{"sensor", helper.id},
        "A real member from a friend class could not call a Community member");
    sensor.friends.clear();
    files["Capteur.fclass"] = writeClassDefinition(sensor);
    const auto refused = projectFriendMember();
    check(!refused.accepted() && refused.issues.front().code == "class.method_access" &&
        refused.issues.front().sourceUri == "fixture:/analog.measure.frog",
        "Removing friendship failed to refuse the same sealed member call");
}

void checkExample(const std::filesystem::path &directory) {
    const auto load = [&](const DraftDependencyRequest &request) {
        DraftDependencyResult result;
        const auto path = directory / std::filesystem::u8path(request.authoredReference);
        std::ifstream input(path, std::ios::binary);
        if (input && (request.kind == DraftDependencyKind::ClassDefinition||request.kind==DraftDependencyKind::Source)) {
            result.state = DraftDependencyState::Present;
            result.canonicalUri = "fixture:/" + request.authoredReference;
            result.bytes = std::make_shared<const std::string>(std::istreambuf_iterator<char>(input), std::istreambuf_iterator<char>());
        }
        return result;
    };
    const std::vector<ClassDependencyRoot> roots{
        {"fixture:/Main.frog", "/classes/0", {"analog", "Analogique.fclass", 1}},
        {"fixture:/Main.frog", "/classes/1", {"digital", "Numerique.fclass", 1}},
        {"fixture:/Main.frog", "/classes/2", {"inherited", "Herite.fclass", 1}}};
    const auto capture = captureClassHierarchy(roots, load);
    check(capture.hierarchy && capture.definitions.size() == 4, "Redistributable sensor definitions rejected");
    const auto plan = capture.hierarchy->planDynamicCall("sensor", {"sensor", "measure"}, {}, "/diagram/nodes/0");
    check(plan && plan->arms.size() == 4 && plan->arms[0].implementation == ClassCallTarget{"analog", "measure-analog"} &&
        plan->arms[1].implementation == ClassCallTarget{"digital", "measure-digital"} &&
        plan->arms[2].implementation == ClassCallTarget{"sensor", "measure"}, "Redistributable sensor dispatch plan is incorrect");
    const auto program=captureClassProgram(roots,load);
    if(!program.accepted())throw std::runtime_error(program.issues.empty()?program.classes.issues.front().message:program.issues.front().message);
    check(program.methods.size()==6,"Actual redistributable member bodies are missing");
    std::ifstream main(directory/"Main.frog",std::ios::binary);
    const std::string bytes(std::istreambuf_iterator<char>(main),{});
    const auto prepared=prepareDraftFrontend(bytes,"fixture:/Main.frog",{},load);
    if(!prepared.accepted()) {
        std::string why;for(const auto &issue:prepared.diagnostics)why+=issue.code+" at "+issue.sourceUri+issue.sourcePath+": "+issue.message+"\n";
        throw std::runtime_error(why);
    }
    check(prepared.originalSourceSha256==hashing::sha256Hex(bytes)&&prepared.sourceRevision==10,
        "Class preparation lost exact authoring provenance/revision");
    check(prepared.subprogramDependencyFingerprint.size()==64&&prepared.dependencies.size()>=10,
        "Class definitions or actual methods escaped the frozen dependency seal");
    std::set<std::string> memberUris;
    for(const auto &identity:prepared.dependencyIdentities)memberUris.insert(identity.sourceUri);
    for(const auto &method:program.methods)check(memberUris.contains(method.source.canonicalUri),"A real member body lost its source correspondence");
    check(std::none_of(prepared.document->diagramNodes.begin(),prepared.document->diagramNodes.end(),[](const auto &n){return n.classOperation.has_value()||n.kind=="frog_call";}),
        "Class preparation left an opaque call or unlowered object operation");
    const auto source=readFrogDraftData(bytes);check(bool(source),"Actual class source is unreadable");
    const auto rejected=[&](std::string input,std::string_view code) {
        const auto before=hashing::sha256Hex(input);
        const auto result=prepareDraftFrontend(input,"fixture:/Main.frog",{},load);
        check(!result.accepted()&&result.originalSourceSha256==before&&*result.originalDraft==input,
            "A class refusal modified or discarded the editable original");
        if(std::none_of(result.diagnostics.begin(),result.diagnostics.end(),[&](const auto &i){return i.code==code&&!i.sourcePath.empty();})) {
            std::string why="Missing located refusal "+std::string(code)+": ";for(const auto &i:result.diagnostics)why+=i.code+":"+i.message+"; ";throw std::runtime_error(why);
        }
    };
    auto privateRead=*source;
    DiagramNode read;read.id="forbidden-private";read.kind="frog_call";read.type="frog.studio.frog_call";
    read.classOperation=ClassSourceOperation{ClassOperationKind::ReadField,{"sensor","Capteur.fclass",1},"offset"};
    read.callPorts=*classOperationPorts(*read.classOperation,program);privateRead.diagramNodes.push_back(read);
    rejected(serializeFrogDraftData(privateRead),"class.private_access");
    auto forged=*source;forged.properties.classSource.member=ClassMemberIdentity{"analog","measure-analog","analog.measure",1};
    rejected(serializeFrogDraftData(forged),"class.member_unattributed");
    auto downcast=*source;
    DiagramNode call;call.id="forbidden-downcast";call.kind="frog_call";call.type="frog.studio.frog_call";call.callDocumentPath="Mesurer Analogique.frog";
    const auto &analogMethod=capture.hierarchy->findClass("analog")->methods.front();
    for(const auto &p:analogMethod.ports)call.callPorts.push_back({p.publicPortId,p.publicPortId,{},p.slot,
        p.kind==ClassPortKind::Object?TypeRef::object("analog").canonical():p.dataType.canonical(),p.input,p.input?"required":"recommended"});
    downcast.diagramNodes.push_back(call);
    DiagramEdge edge;edge.id="parent-to-child";edge.from={"choose","result"};edge.to={call.id,"analog.self"};downcast.diagramEdges.push_back(edge);
    rejected(serializeFrogDraftData(downcast),"class.downcast_forbidden");
    auto bypass=*source;call.id="ordinary-member-bypass";call.callDocumentPath="Get Offset.frog";call.callPorts.clear();
    const auto *get=capture.hierarchy->findMethod({"sensor","get-offset"});
    for(const auto &p:get->ports)call.callPorts.push_back({p.publicPortId,p.publicPortId,{},p.slot,
        p.kind==ClassPortKind::Object?TypeRef::object("sensor").canonical():p.dataType.canonical(),p.input,p.input?"required":"recommended"});
    bypass.diagramNodes.push_back(call);edge.id="bypass-wire";edge.to={call.id,"get.self"};bypass.diagramEdges.push_back(edge);
    rejected(serializeFrogDraftData(bypass),"class.member_call_required");
    auto unknown=bytes;const auto at=unknown.find("\"class_operation\"");check(at!=std::string::npos,"No actual class operation in the fixture");
    unknown.insert(at,"\"undeclared_class_effect\":true,");rejected(std::move(unknown),"class.source_unknown_field");
}
}

int main(int argc, char **argv) {
    try {
        run();
        emptyObjectControlDefault();
        actualMembers();
        if (argc == 2) checkExample(argv[1]);
        std::cout << "Class codec, nominal hierarchy, member contract and immutable transport: PASS\n";
        return 0;
    } catch (const std::exception &e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
}
