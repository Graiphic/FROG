// SPDX-License-Identifier: Apache-2.0
#pragma once

#include "frog/semantics/onnx_arity.hpp"
#include "frog/semantics/onnx_selection.hpp"

namespace frog::semantics::onnx_geometry {

using onnx_resampling::Operand;
using onnx_resampling::Types;
enum class Kind { affineGrid, centerCropPad, col2im, maxUnpool, roiAlign, upsample, det, lrn, maxRoiPool, tensorScatter, rotaryEmbedding, melWeightMatrix, einsum };

struct Port { std::string_view id, type; bool required, output; };

inline constexpr std::size_t maxEinsumOperands = onnx_arity::maximumTensorArity;

inline std::optional<std::size_t> einsumOperand(std::string_view id) {
    if (id == "data") return 1;
    if (!id.starts_with("data_")) return {};
    id.remove_prefix(5);
    if (id.empty() || id.size() > 2 || id.front() == '0') return {};
    std::size_t ordinal = 0;
    for (const char digit : id) {
        if (digit < '0' || digit > '9') return {};
        ordinal = ordinal * 10 + static_cast<std::size_t>(digit - '0');
    }
    return ordinal >= 2 && ordinal <= maxEinsumOperands ? std::optional{ordinal} : std::nullopt;
}

inline constexpr Port additionalEinsumInput{"data", "T:any", false, false};

struct Spec {
    Kind kind;
    std::string_view catalog, definition;
    std::span<const Port> ports;

    const Port *find(std::string_view id) const {
        for (const auto &port : ports) if (port.id == id) return &port;
        if (kind == Kind::einsum && einsumOperand(id)) return &additionalEinsumInput;
        return nullptr;
    }
};

inline constexpr Port affineGridPorts[]{
    {"data", "T:any", true, false},
    {"size", "array<i64>", true, false},
    {"align_corners", "bool", false, false},
    {"result", "T:any", true, true},
};
inline constexpr Port centerCropPadPorts[]{
    {"data", "T:any", true, false},
    {"shape", "T:any", true, false},
    {"axes", "array<i64>", false, false},
    {"result", "T:any", true, true},
};
inline constexpr Port col2imPorts[]{
    {"data", "T:any", true, false},
    {"image_shape", "array<i64>", true, false},
    {"block_shape", "array<i64>", true, false},
    {"strides", "array<i64>", false, false},
    {"dilations", "array<i64>", false, false},
    {"pads", "array<i64>", false, false},
    {"result", "T:any", true, true},
};
inline constexpr Port maxUnpoolPorts[]{
    {"data", "T:any", true, false},
    {"indices", "T:any", true, false},
    {"kernel_shape", "array<i64>", true, false},
    {"output_shape", "array<i64>", false, false},
    {"strides", "array<i64>", false, false},
    {"pads", "array<i64>", false, false},
    {"result", "T:any", true, true},
};
inline constexpr Port roiAlignPorts[]{
    {"data", "T:any", true, false},
    {"rois", "T:any", true, false},
    {"batch_indices", "array<i64>", true, false},
    {"output_height", "i64", false, false},
    {"output_width", "i64", false, false},
    {"sampling_ratio", "i64", false, false},
    {"spatial_scale", "f32", false, false},
    {"half_pixel", "bool", false, false},
    {"maximum", "bool", false, false},
    {"result", "T:any", true, true},
};
inline constexpr Port upsamplePorts[]{
    {"data", "T:any", true, false},
    {"scales", "array<f32>", true, false},
    {"linear", "bool", false, false},
    {"result", "T:any", true, true},
};
inline constexpr Port detPorts[]{
    {"data", "T:any", true, false},
    {"result", "T:any", true, true},
};
inline constexpr Port lrnPorts[]{
    {"data", "T:any", true, false},
    {"size", "i64", true, false},
    {"alpha", "f32", false, false},
    {"beta", "f32", false, false},
    {"bias", "f32", false, false},
    {"result", "T:any", true, true},
};
inline constexpr Port maxRoiPoolPorts[]{
    {"data", "T:any", true, false},
    {"rois", "T:any", true, false},
    {"pooled_shape", "array<i64>", true, false},
    {"spatial_scale", "f32", false, false},
    {"result", "T:any", true, true},
};
inline constexpr Port tensorScatterPorts[]{
    {"data", "T:any", true, false},
    {"update", "T:any", true, false},
    {"write_indices", "array<i64>", false, false},
    {"axis", "i64", false, false},
    {"circular", "bool", false, false},
    {"result", "T:any", true, true},
};
inline constexpr Port rotaryEmbeddingPorts[]{
    {"data", "T:any", true, false},
    {"cos_cache", "T:any", true, false},
    {"sin_cache", "T:any", true, false},
    {"position_ids", "T:any", false, false},
    {"num_heads", "i64", false, false},
    {"rotary_embedding_dim", "i64", false, false},
    {"interleaved", "bool", false, false},
    {"result", "T:any", true, true},
};
inline constexpr Port melWeightMatrixPorts[]{
    {"num_mel_bins", "T:any", true, false},
    {"dft_length", "T:any", true, false},
    {"sample_rate", "T:any", true, false},
    {"lower_edge_hertz", "T:any", true, false},
    {"upper_edge_hertz", "T:any", true, false},
    {"type_model", "T:any", false, false},
    {"result", "T:any", true, true},
};
inline constexpr Port einsumPorts[]{
    {"data", "T:any", true, false},
    {"equation", "string", true, false},
    {"result", "T:any", true, true},
};

inline constexpr Spec specs[]{
    {Kind::einsum, "array.tensor.einsum", "frog.core.tensor.einsum.v1", einsumPorts},
    {Kind::rotaryEmbedding, "array.tensor.rotary-embedding", "frog.core.tensor.rotary-embedding.v1", rotaryEmbeddingPorts},
    {Kind::melWeightMatrix, "array.tensor.mel-weight-matrix", "frog.core.tensor.mel-weight-matrix.v1", melWeightMatrixPorts},
    {Kind::det, "array.tensor.det", "frog.core.tensor.det.v1", detPorts},
    {Kind::lrn, "array.tensor.lrn", "frog.core.tensor.lrn.v1", lrnPorts},
    {Kind::maxRoiPool, "array.tensor.max-roi-pool", "frog.core.tensor.max-roi-pool.v1", maxRoiPoolPorts},
    {Kind::tensorScatter, "array.tensor.tensor-scatter", "frog.core.tensor.tensor-scatter.v1", tensorScatterPorts},
    {Kind::affineGrid, "array.tensor.affine-grid", "frog.core.tensor.affine-grid.v1", affineGridPorts},
    {Kind::centerCropPad, "array.tensor.center-crop-pad", "frog.core.tensor.center-crop-pad.v1", centerCropPadPorts},
    {Kind::col2im, "array.tensor.col2im", "frog.core.tensor.col2im.v1", col2imPorts},
    {Kind::maxUnpool, "array.tensor.max-unpool", "frog.core.tensor.max-unpool.v1", maxUnpoolPorts},
    {Kind::roiAlign, "array.tensor.roi-align", "frog.core.tensor.roi-align.v1", roiAlignPorts},
    {Kind::upsample, "array.tensor.upsample", "frog.core.tensor.upsample.v1", upsamplePorts},
};

inline const Spec *find(std::string_view catalog) {
    for (const auto &spec : specs) if (spec.catalog == catalog) return &spec;
    return nullptr;
}

inline bool real(std::string_view type) {
    const auto *format = numeric_cast::find(type);
    return format && format->real() && format->width >= 16;
}

inline bool accepts(Kind kind, std::string_view id, const Operand &operand) {
    const auto &leaf = operand.leaf;
    const auto rank = operand.rank;
    const bool transportType = onnx_selection::supportedDense(leaf) || leaf == "c32" || leaf == "c64";
    switch (kind) {
    case Kind::affineGrid: return rank == 3 && real(leaf);
    case Kind::centerCropPad:
        if (id == "shape") return rank == 1 && (leaf == "i32" || leaf == "i64");
        return rank <= 16 && transportType;
    case Kind::col2im:
        return rank == 3 && transportType;
    case Kind::maxUnpool:
        return rank >= 3 && rank <= 16 && (id == "indices" ? leaf == "i64" : real(leaf));
    case Kind::roiAlign: return rank == (id == "rois" ? 2u : 4u) && real(leaf);
    case Kind::det:
    case Kind::lrn: return rank >= 2 && rank <= 16 && real(leaf);
    case Kind::maxRoiPool: return rank == (id == "rois" ? 2u : 4u) && real(leaf);
    case Kind::tensorScatter:
        // Cache updates copy typed cells and do not apply numeric arithmetic.
        return rank >= 2 && rank <= 16 && (transportType || numeric_cast::find(leaf));
    case Kind::rotaryEmbedding:
        if (id == "position_ids") return leaf == "i64" && rank == 2;
        if (leaf != "f32" && leaf != "f16" && leaf != "bf16") return false;
        return id == "data" ? rank == 3 || rank == 4 : rank == 2 || rank == 3;
    case Kind::melWeightMatrix:
        if (rank != 0) return false;
        if (id == "lower_edge_hertz" || id == "upper_edge_hertz") return real(leaf);
        if (id == "type_model") return leaf != "bool" && leaf != "string" && onnx_selection::supportedDense(leaf);
        return leaf == "i32" || leaf == "i64";
    case Kind::einsum:
        return rank <= 16 && leaf != "bool" && leaf != "string" && onnx_selection::supportedDense(leaf);
    case Kind::upsample: return rank >= 1 && rank <= 16 && transportType;
    }
    return false;
}

inline std::optional<Operand> infer(const Spec &spec, const Types &args) {
    for (const auto &port : spec.ports) {
        if (port.output) continue;
        const auto actual = args.find(port.id);
        if (actual == args.end()) {
            if (port.required) return {};
        } else if (port.type == "T:any" && !accepts(spec.kind, port.id, actual->second)) return {};
    }
    if (spec.kind == Kind::melWeightMatrix) {
        const auto &bins = args.at("num_mel_bins");
        if (bins.leaf != args.at("dft_length").leaf || bins.leaf != args.at("sample_rate").leaf ||
            args.at("lower_edge_hertz").leaf != args.at("upper_edge_hertz").leaf) return {};
        const auto target = args.find("type_model");
        return Operand{target == args.end() ? "f32" : target->second.leaf, 2};
    }
    const auto &data = args.at("data");
    if (spec.kind == Kind::einsum) {
        std::size_t count = 0, highest = 0;
        for (const auto &[id, operand] : args) {
            const auto ordinal = einsumOperand(id);
            if (!ordinal) continue;
            if (operand.leaf != data.leaf || !accepts(spec.kind, id, operand)) return {};
            highest = (std::max)(highest, *ordinal);
            ++count;
        }
        if (count != highest) return {};
    }
    if (spec.kind == Kind::rotaryEmbedding) {
        const auto &cosine = args.at("cos_cache");
        const auto &sine = args.at("sin_cache");
        if (cosine.leaf != data.leaf || sine.leaf != data.leaf ||
            cosine.rank != sine.rank || cosine.rank != (args.contains("position_ids") ? 2 : 3)) return {};
    }
    // Size and image shape are tensors. Their value determines the result rank.
    // Studio persists the declared result rank with the node.
    if (spec.kind == Kind::maxUnpool && data.rank != args.at("indices").rank) return {};
    if ((spec.kind == Kind::roiAlign || spec.kind == Kind::maxRoiPool) &&
        data.leaf != args.at("rois").leaf) return {};
    if (spec.kind == Kind::tensorScatter) {
        const auto &update = args.at("update");
        if (data.rank != update.rank || data.leaf != update.leaf) return {};
    }
    if (spec.kind == Kind::det) return Operand{data.leaf, data.rank-2};
    return data;
}

inline bool validResult(const Spec &spec, const Types &args, const Operand &result) {
    const auto input = infer(spec,args);
    if (!input || input->leaf != result.leaf) return false;
    switch (spec.kind) {
    case Kind::affineGrid: return result.rank == 4 || result.rank == 5;
    case Kind::col2im: return result.rank >= 3 && result.rank <= 16;
    case Kind::einsum: return result.rank <= 16;
    default: return input->rank == result.rank;
    }
}

} // namespace frog::semantics::onnx_geometry