#pragma once
#include "frog_native_engine/FrogDraftData.hpp"
#include <algorithm>
namespace frog::native_engine {
inline constexpr std::string_view kTypeSpecializationNodeType = "frog.studio.structures.type_specialization_structure";
inline bool isTypeSpecializationStructure(const DiagramNode &node) noexcept {
    return node.type == kTypeSpecializationNodeType;
}
inline bool isInsideTypeSpecialization(std::span<const DiagramNode> nodes, const DiagramNode &node) {
    auto owner = node.diagramOwnerStructureId;
    for (std::size_t depth = 0; !owner.empty() && depth < nodes.size(); ++depth) {
        const auto parent = std::find_if(nodes.begin(), nodes.end(),
            [&](const auto &candidate) { return candidate.id == owner; });
        if (parent == nodes.end()) break;
        if (isTypeSpecializationStructure(*parent)) return true;
        owner = parent->diagramOwnerStructureId;
    }
    return false;
}

inline std::span<const DiagramDisabledRegion> disabledStructureRegions(const DiagramNode &node) {
    static const DiagramDisabledRegion legacy[]{{"enabled", true}, {"disabled", false}};
    return node.disabledStructureRegions.empty() ? std::span<const DiagramDisabledRegion>(legacy) : node.disabledStructureRegions;
}
inline std::string_view disabledStructureVisibleRegionId(const DiagramNode &node) {
    const auto regions = disabledStructureRegions(node);
    const auto requested = node.disabledStructureVisibleRegionId.empty() ?
        (node.disabledStructureEnabledVisible ? kDisabledStructureEnabledRegionId : kDisabledStructureDisabledRegionId) :
        std::string_view(node.disabledStructureVisibleRegionId);
    for (const auto &region : regions) if (region.id == requested) return region.id;
    return regions.front().id;
}
inline bool disabledStructureVisibleRegionEnabled(const DiagramNode &node) {
    const auto id = disabledStructureVisibleRegionId(node);
    for (const auto &region : disabledStructureRegions(node)) if (region.id == id) return region.enabled;
    return false;
}
}
