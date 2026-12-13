#include "frog/sdk/runtime_contract.hpp"
#include "frog/sdk/runtime_contract_codec.hpp"
#include "frog/sdk/runtime_array_value.hpp"

#include <cmath>
#include <limits>
#include <iostream>
#include <stdexcept>

int main() try {
    using namespace frog::sdk::runtime;
    const auto require=[](bool condition,const char *message){if(!condition)throw std::runtime_error(message);};
    const auto nan=std::numeric_limits<double>::quiet_NaN();
    const auto inf=std::numeric_limits<double>::infinity();
    for(const auto name:{"f32","f64"}) {
        const auto type=valueTypeFromCanonicalName(name);
        require(runtimeValueRepresentable(RuntimeValue{nan},type),"IEEE NaN lost its physical real carrier");
        require(runtimeValueRepresentable(RuntimeValue{inf},type) && runtimeValueRepresentable(RuntimeValue{-inf},type),"IEEE infinity lost its sign/real carrier");
    }
    require(!runtimeValueRepresentable(RuntimeValue{0.1},valueTypeFromCanonicalName("f32")),"Finite F64 was silently narrowed to F32");
    require(!runtimeValueRepresentable(RuntimeValue{nan},valueTypeFromCanonicalName("i64")),"An IEEE real impersonated an integer");
    const RuntimeValueOwner ieeeOwner{"xy-ieee",std::string(64,'a'),1,2,3};
    {
        const auto type = valueTypeFromCanonicalName("f80");
        const auto h = makeRuntimeFloat80(0x3f90, UINT64_C(0xdc305ef011888998));
        const auto adjacent = makeRuntimeFloat80(0x3f90, UINT64_C(0xdc305ef011888999));
        require(h && adjacent && runtimeValueValidForOwner(*h, type, ieeeOwner), "Expected native F80 payload");
        require(!runtimeValuesEqual(*h, *adjacent), "Distinct F80 low bits compared equal");
        require(!runtimeValueRepresentable(RuntimeValue{1.0}, type), "Double impersonated F80");
        require(!runtimeValueRepresentable(*h, valueTypeFromCanonicalName("f64")), "F80 impersonated Double");
        require(!makeRuntimeFloat80(0, UINT64_C(1) << 63) && !makeRuntimeFloat80(1, 0), "Noncanonical x87 form accepted");
        codec_detail::Writer writer(true);
        writer.runtimeValue(*h);
        const auto bytes = std::move(writer).finish();
        codec_detail::Reader reader(bytes);
        RuntimeValue roundtrip;
        require(reader.typed(true) && reader.runtimeValue(roundtrip) && reader.finished() &&
                runtimeValuesEqual(roundtrip, *h), "Typed F80 transport lost a bit");
        codec_detail::Reader legacy(bytes);
        require(!legacy.runtimeValue(roundtrip), "Legacy reader accepted typed F80");

        const auto arrayType = valueTypeFromCanonicalName("array<f80>");
        require(arrayType.category == ValueCategory::Array && arrayType.rank == 1 && arrayType.elementType == "f80",
            "The owned F80 Array lost its structural descriptor");
        require(!structural_detail::TypeSyntax("cluster<\"x\":f80>").transport(),
            "An owned F80 leaf widened the legacy transport grammar");
        const auto empty = makeRuntimeArray(type,{0},{},ieeeOwner);
        const auto populated = makeRuntimeArray(type,{2},{*h,*adjacent},ieeeOwner);
        require(empty && populated && runtimeValueValidForOwner(*empty,arrayType,ieeeOwner) &&
            runtimeValueValidForOwner(*populated,arrayType,ieeeOwner), "F80 Array construction lost its shape or owner");
        require(!makeRuntimeArray(type,{1},{RuntimeValue{1.0}},ieeeOwner), "Double impersonated an F80 Array cell");
        codec_detail::Writer arrayWriter(true,false,&ieeeOwner);
        arrayWriter.runtimeValue(*populated);
        const auto arrayBytes = std::move(arrayWriter).finish();
        codec_detail::Reader arrayReader(arrayBytes);
        require(arrayReader.typed(true), "F80 Array typed reader unavailable");
        arrayReader.arrayOwner(ieeeOwner);
        require(arrayReader.runtimeValue(roundtrip) && arrayReader.finished(), "F80 Array did not survive its SDK transport");
        const auto values = runtimeArray(roundtrip);
        require(values && values->shape().size() == 1 && values->shape()[0] == 2 && values->elements().size() == 2 &&
            runtimeValuesEqual(values->elements()[0],*h) && runtimeValuesEqual(values->elements()[1],*adjacent),
            "F80 Array transport lost cell bits or dimensions");
    }
    const auto array=makeRuntimeArray(valueTypeFromCanonicalName("f64"),{3},{RuntimeValue{nan},RuntimeValue{inf},RuntimeValue{-inf}},ieeeOwner);
    const auto arrayType=valueTypeFromCanonicalName("array<f64>");
    require(array && runtimeValueValidForOwner(*array,arrayType,ieeeOwner),"Owned XY IEEE Array was rejected");
    auto foreignOwner=ieeeOwner;++foreignOwner.epoch;
    require(!runtimeValueValidForOwner(*array,arrayType,foreignOwner),"IEEE transport weakened Array ownership");
    {
        const auto type=valueTypeFromCanonicalName("i32");
        const std::array<std::int64_t,4> cells{INT32_MIN,-7,0,INT32_MAX};
        const auto packed=readRuntimePackedI32Array(type,static_cast<std::uint32_t>(cells.size()),ieeeOwner,
            [&](std::uint32_t i){return std::optional{cells[i]};});
        require(packed.has_value(),"Direct I32 Array construction failed");
        require(!readRuntimePackedI32Array(type,1,ieeeOwner,[](std::uint32_t){
            return std::optional{std::int64_t(INT32_MAX)+1};
        }),"Out-of-range integer entered an I32 Array");
        validation_metrics::Counts counters;
        auto *previousMetrics=validation_metrics::active;
        validation_metrics::active=&counters;
        codec_detail::Writer writer(true,false,&ieeeOwner);
        writer.runtimeValue(*packed);
        const auto bytes=std::move(writer).finish();
        codec_detail::Writer legacy(true,false,&ieeeOwner);
        legacy.enumeration(std::uint8_t{8});
        legacy.valueType(type);
        legacy.unsignedInteger(std::uint32_t{1});
        legacy.unsignedInteger(static_cast<std::uint32_t>(cells.size()));
        legacy.unsignedInteger(static_cast<std::uint32_t>(cells.size()));
        for(const auto cell:cells)legacy.runtimeValue(RuntimeValue{cell});
        require(bytes==std::move(legacy).finish(),"Packed I32 changed the historical tag8 bytes");
        codec_detail::Reader reader(bytes);
        require(reader.typed(true),"Typed I32 Array reader initialization failed");
        reader.arrayOwner(ieeeOwner);
        RuntimeValue roundtrip;
        require(reader.runtimeValue(roundtrip)&&reader.finished(),"Packed I32 Array could not be read");
        const auto *decoded=runtimeArray(roundtrip);
        require(decoded&&decoded->packedI32()&&decoded->elementType()==type&&
            std::equal(cells.begin(),cells.end(),decoded->i32Elements().begin(),decoded->i32Elements().end()),
            "Packed I32 Array lost signed cell bits");
        const std::array<RuntimeValue,1> tail{RuntimeValue{std::int64_t{-99}}};
        const auto extended=appendRuntimePrimitiveArray(*decoded,tail,ieeeOwner,4096,nullptr);
        require(extended&&runtimeArray(*extended)->i32Elements().back()==-99&&decoded->i32Elements().back()==INT32_MAX,
            "Extending an I32 Array changed its immutable prefix or lost the new value");
        validation_metrics::active=previousMetrics;
        require(counters.materializations==0,"I32 transport or append opened the generic cell view");
    }
    for(const auto name: {"f32","f64"}) {
        const auto type=valueTypeFromCanonicalName(name);
        const std::array<double,4> cells{-0.0,1.25,-8.0,0.0};
        const auto packed=readRuntimePackedRealArray(type,static_cast<std::uint32_t>(cells.size()),ieeeOwner,
            [&](std::uint32_t i){return std::optional{cells[i]};});
        require(packed.has_value(),"Direct packed Array construction failed");
        validation_metrics::Counts counters;
        {
            auto *previousMetrics=validation_metrics::active;
            validation_metrics::active=&counters;
            codec_detail::Writer writer(true,false,&ieeeOwner);
            writer.runtimeValue(*packed);
            const auto bytes=std::move(writer).finish();

            codec_detail::Writer legacy(true,false,&ieeeOwner);
            legacy.enumeration(std::uint8_t{8});
            legacy.valueType(type);
            legacy.unsignedInteger(std::uint32_t{1});
            legacy.unsignedInteger(static_cast<std::uint32_t>(cells.size()));
            legacy.unsignedInteger(static_cast<std::uint32_t>(cells.size()));
            for(const auto cell:cells)legacy.runtimeValue(RuntimeValue{cell});
            require(bytes==std::move(legacy).finish(),"Packed real Array changed the historical tag8 wire format");
            const auto cellBytes=cells.size()*9;
            const auto ordinaryBytes=bytes.size()-cellBytes;
            codec_detail::Writer bounded(true,false,&ieeeOwner,{ordinaryBytes,cellBytes});
            bounded.runtimeValue(*packed);
            require(std::move(bounded).finish()==bytes,"Separate packed Array budget changed or truncated accepted bytes");
            for(const auto &limits:{codec_detail::ArtifactEncodingLimits{ordinaryBytes-1,cellBytes},
                                   codec_detail::ArtifactEncodingLimits{ordinaryBytes,cellBytes-1}}){
                codec_detail::Writer rejected(true,false,&ieeeOwner,limits);
                rejected.runtimeValue(*packed);
                require(std::move(rejected).finish().empty(),"Truncated budget produced a partial packed artifact");
            }

            codec_detail::Reader reader(bytes);
            require(reader.typed(true),"Typed Array reader initialization failed");
            reader.arrayOwner(ieeeOwner);
            RuntimeValue roundtrip;
            require(reader.runtimeValue(roundtrip)&&reader.finished(),"Packed real Array could not be read");
            const auto *decoded=runtimeArray(roundtrip);
            require(decoded&&decoded->packedNumeric()&&decoded->finiteNumericElements()&&decoded->elementType()==type&&
                decoded->elementCount()==cells.size(),"Packed real Array roundtrip lost its receipt or count");
            for(std::size_t i=0;i<cells.size();++i) {
                const auto actual=decoded->packedF32()?double(decoded->f32Data()[i]):decoded->f64Elements()[i];
                require(std::bit_cast<std::uint64_t>(actual)==std::bit_cast<std::uint64_t>(cells[i]),"Packed real Array lost IEEE bits");
            }

            auto corrupted=bytes;
            corrupted[corrupted.size()-9]=3;
            codec_detail::Reader malformed(corrupted);
            require(malformed.typed(true),"Malformed real Array test could not initialize");
            malformed.arrayOwner(ieeeOwner);
            require(!malformed.runtimeValue(roundtrip),"Real Array accepted an integer tag as a double");
            validation_metrics::active=previousMetrics;
        }
        require(counters.materializations==0,"The real Array transport opened the generic cell view");
    }
    for(const auto name: {"f32","f64"}) {
        const auto type=valueTypeFromCanonicalName(name);
        const auto quietNaN=std::bit_cast<double>(std::uint64_t{0x7ff8000000000025});
        const auto ieee=makeRuntimeArray(type,{3},{RuntimeValue{quietNaN},RuntimeValue{inf},RuntimeValue{-inf}},ieeeOwner);
        require(ieee.has_value(),"Exceptional real Array construction failed");
        codec_detail::Writer writer(true,false,&ieeeOwner);
        writer.runtimeValue(*ieee);
        const auto bytes=std::move(writer).finish();
        codec_detail::Reader reader(bytes);
        require(reader.typed(true),"Exceptional Array reader initialization failed");
        reader.arrayOwner(ieeeOwner);
        RuntimeValue roundtrip;
        require(reader.runtimeValue(roundtrip)&&reader.finished(),"Exceptional Array transport failed");
        const auto *actual=runtimeArray(roundtrip);
        require(actual && !actual->finiteNumericElements() && actual->packedF64()==(type.bitWidth==64),"Exceptional Array acquired the wrong storage policy");
        require(std::bit_cast<std::uint64_t>(std::get<double>(actual->elements()[0]))==std::bit_cast<std::uint64_t>(quietNaN),"Exceptional Array changed the NaN payload");
    }
    for(const auto name:{"c32","c64"}) {
        const auto type=valueTypeFromCanonicalName(name);const auto value=makeRuntimeComplex(type,nan,-inf);
        const auto parts=value?readRuntimeComplex(*value,type):std::nullopt;
        require(parts && std::isnan(parts->real) && std::isinf(parts->imaginary) && parts->imaginary<0,"Complex IEEE coordinates were lost");
        require(runtimeValueRepresentable(*value,type),"Complex IEEE aggregate is not representable");
    }
    require(!makeRuntimeComplex(valueTypeFromCanonicalName("c32"),0.1,0),"Finite complex components were silently narrowed");
    require(!makeRuntimeComplex(valueTypeFromCanonicalName("c32"),(std::numeric_limits<double>::max)(),0),"Finite complex overflow became infinity implicitly");

    // Additive empty-Variant capability: no fabricated Boolean payload;
    // existing typed tag9 bytes, exact I64 and attribute ownership stay intact.
    const auto variantType=valueTypeFromCanonicalName("variant");
    const auto emptyVariant=makeRuntimeEmptyVariant({},ieeeOwner);
    require(emptyVariant&&runtimeVariant(*emptyVariant)->isEmptyVariant()&&
        runtimeVariant(*emptyVariant)->elements().empty()&&!runtimeVariant(*emptyVariant)->payloadType().known()&&
        runtimeVariant(*emptyVariant)->payloadSchemaJson().empty(),"An empty Variant fabricated a typed payload");
    bool checkedPayload=false;try{(void)runtimeVariant(*emptyVariant)->payload();}catch(const std::out_of_range&){checkedPayload=true;}
    require(checkedPayload,"Empty Variant payload access must remain checked");
    require(runtimeValueValidForOwner(*emptyVariant,variantType,ieeeOwner)&&
        !runtimeValueValidForOwner(*emptyVariant,variantType,foreignOwner),"Empty Variant ownership was relaxed");
    const auto i64Type=valueTypeFromCanonicalName("i64");
    constexpr std::int64_t exactInteger=9007199254740993LL;
    const std::string retainedSchema="exact-i64-test-schema";
    const auto typedVariant=makeRuntimeVariant(i64Type,RuntimeValue{exactInteger},{},ieeeOwner,retainedSchema);
    const auto falseVariant=makeRuntimeVariant(valueTypeFromCanonicalName("bool"),RuntimeValue{false},{},ieeeOwner);
    require(typedVariant&&falseVariant&&!runtimeVariant(*typedVariant)->isEmptyVariant()&&
        !runtimeValuesEqual(*emptyVariant,*falseVariant),"Empty and Boolean False Variants became equivalent");
    const auto attributedEmpty=makeRuntimeEmptyVariant({{"exact",variantType,*typedVariant},{"empty",variantType,*emptyVariant}},ieeeOwner);
    require(attributedEmpty&&runtimeVariant(*attributedEmpty)->isEmptyVariant()&&runtimeVariant(*attributedEmpty)->attributes().size()==2,
        "Empty Variant attributes were dropped or converted into payload data");
    require(!makeRuntimeEmptyVariant({{"foreign",variantType,*typedVariant}},foreignOwner),"An empty Variant accepted a foreign-owned attribute");
    require(!makeRuntimeEmptyVariant({{"duplicate",variantType,*emptyVariant},{"duplicate",variantType,*emptyVariant}},ieeeOwner),
        "Empty Variant duplicate attribute identities were accepted");
    require(!makeRuntimeEmptyVariant({{"not-variant",valueTypeFromCanonicalName("bool"),false}},ieeeOwner),
        "Empty Variant attributes lost their Variant type contract");
    for(const auto &value:{*emptyVariant,*attributedEmpty,*typedVariant,*falseVariant}) {
        codec_detail::Writer writer(true,false,&ieeeOwner);writer.runtimeValue(value);
        const auto encodedValue=std::move(writer).finish();require(!encodedValue.empty(),"A valid empty/typed Variant did not encode");
        const bool isEmpty=runtimeVariant(value)->isEmptyVariant();require(encodedValue.front()==(isEmpty?14:9),"Empty Variant did not use its distinct additive codec tag");
        codec_detail::Reader reader(encodedValue);require(reader.typed(true),"Typed Variant reader initialization failed");reader.arrayOwner(ieeeOwner);
        RuntimeValue roundtrip;require(reader.runtimeValue(roundtrip)&&reader.finished()&&runtimeValuesEqual(roundtrip,value),"Variant binary roundtrip lost empty/typed data or attributes");
        require(runtimeValueValidForOwner(roundtrip,variantType,ieeeOwner),"Decoded Variant lost the declared receiving owner");
    }
    codec_detail::Writer typedWriter(true,false,&ieeeOwner);typedWriter.runtimeValue(*typedVariant);
    auto typedBytes=std::move(typedWriter).finish();
    codec_detail::Writer legacyLayout(true,false,&ieeeOwner);legacyLayout.enumeration(std::uint8_t{9});
    legacyLayout.valueType(i64Type);legacyLayout.string(retainedSchema);legacyLayout.runtimeValue(RuntimeValue{exactInteger},1);
    legacyLayout.unsignedInteger(std::uint32_t{0});
    require(typedBytes==std::move(legacyLayout).finish(),"The existing typed Variant tag9 wire layout changed");
    codec_detail::Writer foreignWriter(true,false,&foreignOwner);foreignWriter.runtimeValue(*attributedEmpty);
    require(std::move(foreignWriter).finish().empty(),"The Variant writer accepted a mismatched source owner");
    const std::array<std::uint8_t,1> unknownTag{255};codec_detail::Reader unknownReader(unknownTag);require(unknownReader.typed(true),"Unknown-tag fixture could not initialize");unknownReader.arrayOwner(ieeeOwner);
    RuntimeValue unknownValue;require(!unknownReader.runtimeValue(unknownValue),"An unknown typed value tag was silently admitted");
    const auto malformedVariant=[&](ValueType payload,std::vector<RuntimeValue> values,std::vector<std::uint32_t> shape,std::string schema){
        return sealRuntimeIpeValue(std::make_shared<const RuntimeIpeValue>(RuntimeIpeValue::Kind::Variant,"variant",ieeeOwner,
            std::move(payload),ValueType{},std::move(shape),std::move(values),std::vector<RuntimeNamedField>{},
            std::vector<std::pair<RuntimeValue,RuntimeValue>>{},0,0,std::move(schema)));
    };
    require(!malformedVariant(valueTypeFromCanonicalName("bool"),{}, {},{}),"A zero-payload Variant claimed a known payload type");
    require(!malformedVariant({}, {},{},"payload-schema-without-payload"),"An empty Variant retained a fictitious payload schema");
    require(!malformedVariant({}, {},{0},{}),"An empty Variant acquired an Array shape");
    require(!malformedVariant({}, {RuntimeValue{false}},{},{}),"A typed Variant payload had no declared type");

    for(const auto spelling:{"ref<\"frog.sync.queue\",f64>","ref<\"frog.sync.queue\",string>","ref<\"frog.sync.queue\",cluster<\"x\":f64,\"name\":string>>"}) {
        const auto null=makeRuntimeNullReference(spelling,ieeeOwner);
        require(null&&runtimeNullReferenceOwner(*null),"A typed NULL reference acquired a live authority");
        require(!makeRuntimeNullReference(spelling,{}),"NULL reference accepted an invalid owner");
        const auto record=makeRuntimeRecord({{"queue",valueTypeFromCanonicalName(spelling),*null},{"large",i64Type,RuntimeValue{exactInteger}}});
        require(bool(record),"A Queue NULL could not be a real record field");
        codec_detail::Writer writer(true,false,&ieeeOwner);writer.runtimeValue(*record);const auto bytes=std::move(writer).finish();
        require(!bytes.empty(),"A record with intrinsic NULL cannot be encoded");
        codec_detail::Reader reader(bytes);require(reader.typed(true),"NULL reader profile failed");reader.arrayOwner(ieeeOwner);
        RuntimeValue decodedNull;require(reader.runtimeValue(decodedNull)&&reader.finished()&&runtimeValuesEqual(*record,decodedNull),"NULL record roundtrip lost type, exact I64 or ownership");
        codec_detail::Writer foreign(true,false,&foreignOwner);foreign.runtimeValue(*null);require(std::move(foreign).finish().empty(),"NULL writer accepted a foreign owner");
        codec_detail::Writer old;old.runtimeValue(*null);require(std::move(old).finish().empty(),"NULL reference entered the legacy scalar profile");
        auto truncatedNull=bytes;truncatedNull.pop_back();codec_detail::Reader shortReader(truncatedNull);require(shortReader.typed(true),"Truncated NULL fixture profile failed");shortReader.arrayOwner(ieeeOwner);RuntimeValue invalidNull;require(!shortReader.runtimeValue(invalidNull),"Truncated NULL record was accepted");
    }
    require(!makeRuntimeNullReference("f64",ieeeOwner)&&!makeRuntimeNullReference(std::string(65537,'x'),ieeeOwner),"NULL factory admitted a non-reference or oversized type");
    struct LiveReference final:RuntimeReferenceAuthority {
        std::string_view canonicalType()const noexcept override{return "ref<\"frog.sync.queue\",f64>";}
        bool validForOwner(const RuntimeValueOwner &owner)const noexcept override{return runtimeValueOwnerValid(owner);}
    };
    const auto live=makeRuntimeReference(std::make_shared<LiveReference>(),ieeeOwner);require(bool(live),"Live negative fixture did not seal");
    codec_detail::Writer liveWriter(true,false,&ieeeOwner);liveWriter.runtimeValue(*live);require(std::move(liveWriter).finish().empty(),"A live reference handle was serialized");
    std::cout<<"INTRINSIC_NULL_CODEC_PASS types=3 nested_record exact_i64 owner foreign truncated legacy active_ref_refused\n";

    const auto symbolType=valueTypeFromCanonicalName("ref<\"frog.widgets.boolean_control\",bool>");
    const auto firstSymbol=makeRuntimeWidgetReferenceSymbol(symbolType.canonicalName,"widget-A",ieeeOwner);
    const auto secondSymbol=makeRuntimeWidgetReferenceSymbol(symbolType.canonicalName,"widget-B",ieeeOwner);
    require(firstSymbol&&secondSymbol&&runtimeWidgetReferenceSymbol(*firstSymbol)=="widget-A"&&
        runtimeWidgetReferenceSymbol(*secondSymbol)=="widget-B","Distinct widget symbols lost their identity");
    require(!makeRuntimeWidgetReferenceSymbol("bool","widget-A",ieeeOwner)&&
        !makeRuntimeWidgetReferenceSymbol(symbolType.canonicalName,"",ieeeOwner)&&
        !makeRuntimeWidgetReferenceSymbol(symbolType.canonicalName,std::string(1025,'x'),ieeeOwner)&&
        !makeRuntimeWidgetReferenceSymbol(symbolType.canonicalName,"widget-A",{}),"The symbol admitted an invalid type, ID or owner");
    const auto symbols=makeRuntimeArray(symbolType,{1,2},{*secondSymbol,*firstSymbol},ieeeOwner);
    require(bool(symbols),"The typed Array rejected symbolic widget references");
    codec_detail::Writer symbolicWriter(true,false,&ieeeOwner);
    symbolicWriter.runtimeValue(*symbols);
    const auto symbolicBytes=std::move(symbolicWriter).finish();
    codec_detail::Reader symbolicReader(symbolicBytes);
    require(symbolicReader.typed(true),"Symbol reader profile failed");
    symbolicReader.arrayOwner(ieeeOwner);
    RuntimeValue decodedSymbols;
    require(symbolicReader.runtimeValue(decodedSymbols)&&symbolicReader.finished(),"The local symbol Array could not be decoded");
    const auto *decodedSymbolArray=runtimeArray(decodedSymbols);
    const std::array<std::uint32_t,2> expectedSymbolShape{1,2};
    require(decodedSymbolArray&&decodedSymbolArray->elementType()==symbolType&&
        std::equal(decodedSymbolArray->shape().begin(),decodedSymbolArray->shape().end(),
            expectedSymbolShape.begin(),expectedSymbolShape.end())&&
        decodedSymbolArray->elementCount()==2&&decodedSymbolArray->owner()==ieeeOwner&&
        runtimeWidgetReferenceSymbol(decodedSymbolArray->elements()[0])=="widget-B"&&
        runtimeWidgetReferenceSymbol(decodedSymbolArray->elements()[1])=="widget-A",
        "Symbol Array roundtrip lost type, dimensions, identity or order");
    codec_detail::Writer wrongOwner(true,false,&foreignOwner);
    wrongOwner.runtimeValue(*firstSymbol);
    require(std::move(wrongOwner).finish().empty(),"A local symbol from another owner was encoded");
    codec_detail::Writer legacySymbol;
    legacySymbol.runtimeValue(*firstSymbol);
    require(std::move(legacySymbol).finish().empty(),"A local symbol entered the legacy scalar codec");
    auto shortSymbols=symbolicBytes;shortSymbols.pop_back();
    codec_detail::Reader shortSymbolReader(shortSymbols);
    require(shortSymbolReader.typed(true),"Truncated symbol profile failed");
    shortSymbolReader.arrayOwner(ieeeOwner);
    RuntimeValue invalidSymbol;
    require(!shortSymbolReader.runtimeValue(invalidSymbol),"The codec admitted a truncated widget symbol");
    std::cout<<"WIDGET_REFERENCE_SYMBOL_CODEC_PASS shape=1x2 distinct_ids=2 foreign_owner legacy truncated\n";

    ProgramArtifact artifact;
    artifact.artifactId = ArtifactId{ "artifact-1" };
    artifact.sourceDocumentId = DocumentId{ "document-1" };
    artifact.revision = ArtifactRevision{ 2U, 3U, 4U };

    RuntimeNode control;
    control.id = NodeId{ "control" };
    control.kind = NodeKind::Control;
    control.operationId = "frog.ui.numeric.control";
    control.ports.push_back(RuntimePort{
        PortId{ "value" }, "value", PortDirection::Output,
        valueTypeFromCanonicalName("f64") });
    artifact.nodes.push_back(control);

    RuntimeNode indicator;
    indicator.id = NodeId{ "indicator" };
    indicator.kind = NodeKind::Indicator;
    indicator.operationId = "frog.ui.numeric.indicator";
    indicator.ports.push_back(RuntimePort{
        PortId{ "value" }, "value", PortDirection::Input,
        valueTypeFromCanonicalName("f64") });
    artifact.nodes.push_back(indicator);

    artifact.edges.push_back(RuntimeEdge{
        EdgeId{ "edge" },
        RuntimeEndpoint{ NodeId{ "control" }, PortId{ "value" } },
        RuntimeEndpoint{ NodeId{ "indicator" }, PortId{ "value" } }
    });
    artifact.uiBindings.push_back(UiBinding{
        WidgetId{ "control-widget" },
        RuntimeEndpoint{ NodeId{ "control" }, PortId{ "value" } },
        UiBindingDirection::ControlToRuntime,
        valueTypeFromCanonicalName("f64"),
        RuntimeValue{ 1.5 }
    });
    artifact.uiBindings.push_back(UiBinding{
        WidgetId{ "indicator-widget" },
        RuntimeEndpoint{ NodeId{ "indicator" }, PortId{ "value" } },
        UiBindingDirection::RuntimeToIndicator,
        valueTypeFromCanonicalName("f64"),
        RuntimeValue{ 0.0 }
    });

    require(validateProgramArtifact(artifact).empty(), "Valid program artifact failed validation");

    RuntimeCapabilities capabilities;
    capabilities.targetId = "frog.runtime.test";
    capabilities.valueTypes = { "f64" };
    require(validateRuntimeCapabilities(artifact, capabilities).empty(), "Runtime rejected the required f64 capabilities");

    const auto encoded = encodeProgramArtifact(artifact);
    const auto decoded = decodeProgramArtifact(encoded);
    require(decoded.diagnostics.empty(), "Decoding the valid program produced diagnostics");
    require(decoded.artifact.has_value(), "Decoding the valid program returned no artifact");
    require(decoded.artifact->artifactId == artifact.artifactId, "Round-trip changed the artifact ID");
    require(decoded.artifact->revision == artifact.revision, "Round-trip changed the revision");
    require(decoded.artifact->nodes == artifact.nodes, "Round-trip changed the nodes");
    require(decoded.artifact->edges == artifact.edges, "Round-trip changed the edges");
    require(decoded.artifact->uiBindings == artifact.uiBindings, "Round-trip changed the UI bindings");

    {
        auto paths = artifact;
        paths.schemaVersion = kTypedArtifactSchemaVersion;
        paths.valueOwner = ieeeOwner;
        const auto pathType = valueTypeFromCanonicalName("path");
        const auto invalid = makeRuntimeNotAPath();
        require(runtimeValueValidForOwner(invalid,pathType,ieeeOwner), "Valid owner rejected Not A Path");
        for (const auto name : {"string", "path"}) {
            const auto type = valueTypeFromCanonicalName(name);
            const RuntimeValue text = std::string{"example"};
            require(runtimeValueValidForOwner(text, type, ieeeOwner), "Canonical text descriptor was rejected");
            auto invalidType = type;
            invalidType.category = type.category == ValueCategory::String ? ValueCategory::Path : ValueCategory::String;
            require(!runtimeValueValidForOwner(text, invalidType, ieeeOwner), "Text accepted a different category");
            invalidType = type;
            invalidType.bitWidth = 8;
            require(!runtimeValueValidForOwner(text, invalidType, ieeeOwner), "Text accepted a numeric width");
            invalidType = type;
            invalidType.rank = 1;
            require(!runtimeValueValidForOwner(text, invalidType, ieeeOwner), "Text accepted a collection rank");
            invalidType = type;
            invalidType.elementType = "i32";
            require(!runtimeValueValidForOwner(text, invalidType, ieeeOwner), "Text accepted a collection element");
        }
        require(!runtimeValueRepresentable(invalid,valueTypeFromCanonicalName("string")), "Not A Path became a String");
        require(!runtimeValuesEqual(invalid,std::string{}), "Not A Path became the empty absolute Path");
        require(!runtimeValuesEqual(invalid,std::string{"<Not A Path>"}), "Display text acquired the Path marker");
        for (auto &node : paths.nodes) node.ports.front().valueType = pathType;
        for (auto &binding : paths.uiBindings) binding.valueType = pathType;
        paths.uiBindings.front().initialValue = invalid;
        paths.uiBindings.back().initialValue = std::string{};
        const auto read = decodeProgramArtifact(encodeProgramArtifact(paths));
        require(read.artifact && runtimeIsNotAPath(read.artifact->uiBindings.front().initialValue),
            "Typed artifact round-trip lost Not A Path");
        require(std::get<std::string>(read.artifact->uiBindings.back().initialValue).empty(),
            "Typed artifact round-trip lost the ordinary empty Path");
        codec_detail::Writer untyped;
        untyped.runtimeValue(invalid);
        require(std::move(untyped).finish().empty(), "Untyped transport accepted Not A Path");
    }

    auto nullArtifact=artifact;nullArtifact.schemaVersion=kTypedArtifactSchemaVersion;nullArtifact.valueOwner=ieeeOwner;
    const auto nullType=valueTypeFromCanonicalName("ref<\"frog.sync.queue\",string>");
    const auto nullValue=makeRuntimeNullReference(nullType.canonicalName,ieeeOwner);require(bool(nullValue),"NULL artifact fixture failed");
    for(auto &node:nullArtifact.nodes)node.ports.front().valueType=nullType;
    for(auto &binding:nullArtifact.uiBindings){binding.valueType=nullType;binding.initialValue=*nullValue;}
    const auto nullEncoding=encodeProgramArtifact(nullArtifact);const auto nullDecoded=decodeProgramArtifact(nullEncoding);
    require(!nullEncoding.empty()&&nullDecoded.artifact&&runtimeValuesEqual(nullDecoded.artifact->uiBindings.front().initialValue,*nullValue),"A complete artifact lost its intrinsic NULL binding");

    auto truncated = encoded;
    truncated.pop_back();
    const auto rejected = decodeProgramArtifact(truncated);
    require(!rejected.artifact.has_value(), "Truncated program was accepted");
    require(!rejected.diagnostics.empty(), "Truncated program was rejected without diagnostics");
    require(valueTypeFromCanonicalName("u8").bitWidth == 8U, "u8 does not have eight bits");
    require(valueTypeFromCanonicalName("array:bool").rank == 1U, "array:bool is not a rank-one array");
    require(runtimeValueMatches(RuntimeValue{ true }, valueTypeFromCanonicalName("bool")), "Boolean value did not match bool");
    require(!runtimeValueMatches(RuntimeValue{ true }, valueTypeFromCanonicalName("f64")), "Boolean value matched f64");

    artifact.edges.front().source.portId = PortId{ "missing" };
    const auto diagnostics = validateProgramArtifact(artifact);
    require(!diagnostics.empty(), "Missing source port produced no diagnostic");
    require(diagnostics.front().blocksRun, "Missing source port did not block Run");
    return 0;
} catch (const std::exception &error) {
    std::cerr << error.what() << '\n';
    return 1;
}
