#pragma once
#include "frog_native_engine/FrogDraftData.hpp"
#include "frog_native_engine/FunctionPortIdentities.hpp"
#include "frog_native_engine/CanonicalNumericAggregate.hpp"
namespace frog::native_engine {
inline bool isExpandableArrayPalette(const DiagramNode &node) {
    return node.kind=="primitive" && arrayPaletteKind(node.type)!=ArrayPaletteKind::None;
}
inline unsigned arrayPaletteMaximum(const DiagramNode &node) { return arrayPaletteMaximum(node.type); }
inline unsigned arrayPaletteCount(const DiagramNode &node) { return arrayPaletteCount(node.type,node.arrayFunctionTerminals); }
inline std::vector<ArrayPalettePort> arrayPaletteSemanticPorts(const DiagramNode &node) {
    return arrayPalettePorts(node.type,node.arrayFunctionTerminals);
}
inline std::optional<ArrayPalettePort> arrayPaletteSemanticPort(const DiagramNode &node,std::string_view id) {
    auto port=arrayPaletteDeclaredPort(node.type,id);
    return port&&port->group<arrayPaletteCount(node)?port:std::nullopt;
}
inline constexpr unsigned kMaximumTensorResultRank = 16;
inline std::optional<std::pair<unsigned, unsigned>> tensorResultRankRange(const DiagramNode &node) {
    if (node.kind != "primitive") return std::nullopt;
    constexpr std::pair allRanks{0U, kMaximumTensorResultRank};
    if (tensorDequantizePacked(node.type)) return {{1U, kMaximumTensorResultRank}};
    if (arrayPaletteKind(node.type) == ArrayPaletteKind::Einsum || tensorRandomExplicitShape(node.type) ||
        tensorShapeIdentity(node.type))
        return allRanks;
    if (const auto *operation = tensorMath(node.type)) {
        if (operation->reduction || operation->catalog == "array.tensor.constant-of-shape" ||
            operation->catalog == "array.tensor.gather-nd" ||
            operation->catalog == "array.tensor.sequence-at" ||
            operation->catalog == "array.tensor.sequence-concat") return allRanks;
        if (const auto *axis = axisIndex::find(operation->catalog); axis && axis->extreme())
            return allRanks;
        if (const auto *geometry = geometryRule::find(operation->catalog)) {
            if (geometry->kind == geometryRule::Kind::affineGrid) return {{4U, 5U}};
            if (geometry->kind == geometryRule::Kind::col2im) return {{3U, kMaximumTensorResultRank}};
        }
    }
    if (const auto *view = tensorView(node.type)) {
        if (view->catalog == "array.tensor.expand" || view->catalog == "array.tensor.squeeze")
            return allRanks;
    }
    return std::nullopt;
}
inline bool hasConfigurableTensorResultRank(const DiagramNode &node) {
    return tensorResultRankRange(node).has_value();
}
inline bool setTensorResultRank(DiagramNode &node, unsigned rank) {
    const auto ranks = tensorResultRankRange(node);
    if (!ranks || rank < ranks->first || rank > ranks->second) return false;
    node.reshapeArrayDimensions = rank;
    return true;
}
// Keep the existing entry point and its Einsum-only contract.
inline bool setEinsumResultRank(DiagramNode &node, unsigned rank) {
    return arrayPaletteKind(node.type) == ArrayPaletteKind::Einsum && setTensorResultRank(node, rank);
}
inline constexpr unsigned kMaximumEinsumResultRank = kMaximumTensorResultRank;
inline bool arrayToClusterFunction(const DiagramNode &node) {
    const auto id=arrayPaletteId(node.type);
    return id=="array.conversion.array_to_cluster" || id=="cluster.conversion.array_to_cluster";
}
}
