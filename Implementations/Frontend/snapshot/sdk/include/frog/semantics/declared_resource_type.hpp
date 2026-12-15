#pragma once
#include <string_view>

// Frozen by the resource provider from registered Source descriptors. Lookup
// never instantiates the external resource or confers a device capability.
// This profile is limited to declarations with explicitly void user data.
namespace frog::semantics::declared_resource {
struct Type {
    std::string_view canonical;
    std::string_view className;
    std::string_view typeName;
    unsigned tag;
    constexpr bool userTag()const noexcept{return tag==5;}
    constexpr bool refnum()const noexcept{return tag==0;}
};
inline constexpr Type declarations[] = {
    {"ref<\"frog.ni.resource.v1.11ec857037451c7e568d918e3168479771bd018634e6dacf7827c1c522857de6\">", "nisysapiHardware", "nisysapi", 0},
    {"ref<\"frog.ni.resource.v1.560bf2495fff840c9990621fd32084391bd0e3b8794d8877a489fb16e2d50043\">", "", "", 13},
    {"ref<\"frog.ni.resource.v1.5ce73689204034a4872fdf0d5b10471432d5ae3cec3ee553b01015a2d6acb2d2\">", "Query", "lvDataFinder", 0},
    {"ref<\"frog.ni.resource.v1.77e6d075e060bf30d59a43948ab1d1e5339927c5c9cf57612f8d3fd599f21e1a\">", "", "", 14},
    {"ref<\"frog.ni.resource.v1.7b16efb9ac250b358dc6f164fbd39d8f2384bcb5a3f9571305d539b4553f352c\">", "", "", 10},
    {"ref<\"frog.ni.resource.v1.80bd164f0da78f92ae4a9288c3d6bea739b2d09954353f1eb61318db53a79d7f\">", "", "", 4},
    {"ref<\"frog.ni.resource.v1.9810fb9b19b559abb088d5135a2edfa300e2ada6d788a52161b8f34e07b7e610\">", "niSkylineMessage", "", 5},
    {"ref<\"frog.ni.resource.v1.b65609c78acf897a95f7f10178da409e7e11b6f8b71e5c7e2fb4b7bdf021e2ce\">", "niSkylineFileIngestion", "", 5},
    {"ref<\"frog.ni.resource.v1.c23d3fdcf9e584c635a2d44bb3796ae09fb2457aebb7dc223d3e97cc811351f8\">", "", "", 11},
    {"ref<\"frog.ni.resource.v1.c24b0e89594103136b8320d6b51c4f01e1343f4ce006de68e0b2bbe14ff14749\">", "niTag", "", 5},
    {"ref<\"frog.ni.resource.v1.d8f1e7574f678237c710637a5008212c8e65c60595abee1b81af50d706fe72ea\">", "", "", 9},
    {"ref<\"frog.ni.resource.v1.dd13849763f8dfc84cb1956d84a5e03366fb89cac0d17a2fa82a52648ab07324\">", "SearchResult", "lvDataFinder", 0},

};
inline constexpr const Type *find(std::string_view canonical) noexcept {
    if (!canonical.starts_with("ref<\"frog.ni.resource.v1.")) return nullptr;
    for(const auto &record : declarations)
        if(record.canonical==canonical) return &record;
    return nullptr;
}
}
