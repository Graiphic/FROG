#pragma once
#include "frog/semantics/onnx_quantization.hpp"
#include "frog/semantics/onnx_attention.hpp"
#include "frog/semantics/onnx_resampling.hpp"
#include "frog/semantics/onnx_spectral.hpp"
#include "frog/semantics/onnx_geometry.hpp"
#include "frog/semantics/onnx_selection.hpp"
#include "frog/semantics/onnx_indexed.hpp"
#include "frog/semantics/onnx_loss.hpp"
#include "frog/semantics/onnx_normalization_activation.hpp"
#include "frog/semantics/onnx_tensor_composed.hpp"
#include "frog/semantics/onnx_tensor_axis_index.hpp"
#include "frog/semantics/onnx_tensor_predicate.hpp"
#include "frog/semantics/onnx_numeric_cast.hpp"
#include "frog_native_engine/BindingType.hpp"
#include <optional>
#include <span>

namespace frog::native_engine {
inline bool isQuotientRemainderNodeType(std::string_view type) noexcept {
    return type=="frog.studio.numeric.quotient_remainder" || type=="numeric.quotient_remainder";
}
inline bool isQuotientRemainderRepresentation(std::string_view type) noexcept {
    return type=="i32" || type=="u32";
}
inline constexpr std::string_view canonicalNumericAggregateProfile="frog.studio.numeric.aggregate-left-fold@1";
inline constexpr std::string_view canonicalNumericAggregateAddId="frog.studio.numeric.add.owned-promote.v1";
// Both the palette and the importer resolve to the same executable identity.
struct TensorBinaryIdentity { std::string_view catalog, operation; };
inline constexpr TensorBinaryIdentity tensorBinaryOperations[]{
    {"numeric.add.onnx-multidirectional", "frog.core.add.onnx-multidirectional.v1"},
    {"numeric.sub.onnx-multidirectional", "frog.core.sub.onnx-multidirectional.v1"},
    {"numeric.mul.onnx-multidirectional", "frog.core.mul.onnx-multidirectional.v1"},
};
inline constexpr std::string_view tensorBinaryIdentity(std::string_view id) noexcept {
    for (const auto &entry : tensorBinaryOperations)
        if (id == entry.catalog || id == entry.operation) return entry.operation;
    return {};
}
[[nodiscard]] std::optional<binding::TypeRef> tensorBinaryResultType(const binding::TypeRef &left,
    const binding::TypeRef &right);
struct TensorMathDefinition {std::string_view catalog,operation;bool reduction,variadic;};
inline constexpr TensorMathDefinition tensorMathOps[]{
    {"array.tensor.resize", "frog.core.tensor.resize.v1", false, false},
    {"array.tensor.bit-cast", "frog.core.tensor.bit-cast.v1", false, false},
    {"array.tensor.pack", "frog.core.tensor.pack.v1", false, false},
    {"array.tensor.unpack", "frog.core.tensor.unpack.v1", false, false},
    {"array.tensor.dequantize-packed", "frog.core.tensor.dequantize-packed.v1", false, false},
    {"array.tensor.geglu", "frog.core.tensor.geglu.v1", false, false},
    {"array.tensor.grouped-mat-mul", "frog.core.tensor.grouped-mat-mul.v1", false, false},
    {"array.tensor.log-cum-sum-exp", "frog.core.tensor.log-cum-sum-exp.v1", false, false},
    {"array.tensor.compress", "frog.core.tensor.compress.v1", false, false},
    {"array.tensor.nonzero", "frog.core.tensor.nonzero.v1", false, false},
    {"array.tensor.one-hot", "frog.core.tensor.one-hot.v1", false, false},
    {"array.tensor.range", "frog.core.tensor.range.v1", false, false},
    {"array.tensor.unique", "frog.core.tensor.unique.v1", false, false},
    {"array.tensor.dropout", "frog.core.tensor.dropout.v1", false, false},
    {"array.tensor.causal-conv-with-state", "frog.core.tensor.causal-conv-with-state.v1", false, false},
    {"array.tensor.linear-attention", "frog.core.tensor.linear-attention.v1", false, false},
    {"array.tensor.rnn", "frog.core.tensor.rnn.v1", false, false},
    {"array.tensor.gru", "frog.core.tensor.gru.v1", false, false},
    {"array.tensor.lstm", "frog.core.tensor.lstm.v1", false, false},
    {"array.tensor.random-uniform", "frog.core.tensor.random-uniform.v1", false, false},
    {"array.tensor.random-normal", "frog.core.tensor.random-normal.v1", false, false},
    {"array.tensor.random-uniform-like", "frog.core.tensor.random-uniform-like.v1", false, false},
    {"array.tensor.random-normal-like", "frog.core.tensor.random-normal-like.v1", false, false},
    {"array.tensor.bernoulli", "frog.core.tensor.bernoulli.v1", false, false},
    {"array.tensor.multinomial", "frog.core.tensor.multinomial.v1", false, false},
    {"array.tensor.ml-label-encoder", "frog.core.tensor.ml-label-encoder.v1", false, false},
    {"array.tensor.ml-category-mapper", "frog.core.tensor.ml-category-mapper.v1", false, false},
    {"array.tensor.ml-one-hot-encoder", "frog.core.tensor.ml-one-hot-encoder.v1", false, false},
    {"array.tensor.ml-linear-regressor", "frog.core.tensor.ml-linear-regressor.v1", false, false},
    {"array.tensor.ml-linear-classifier", "frog.core.tensor.ml-linear-classifier.v1", false, false},
    {"array.tensor.ml-feature-vectorizer", "frog.core.tensor.ml-feature-vectorizer.v1", false, true},
    {"array.tensor.ml-tree-ensemble", "frog.core.tensor.ml-tree-ensemble.v1", false, false},
    {"array.tensor.ml-tree-ensemble-regressor", "frog.core.tensor.ml-tree-ensemble-regressor.v1", false, false},
    {"array.tensor.ml-tree-ensemble-classifier", "frog.core.tensor.ml-tree-ensemble-classifier.v1", false, false},
    {"array.tensor.training-adagrad", "frog.core.tensor.training-adagrad.v1", false, false},
    {"array.tensor.training-adam", "frog.core.tensor.training-adam.v1", false, false},
    {"array.tensor.training-momentum", "frog.core.tensor.training-momentum.v1", false, false},
    {"array.tensor.ml-svm-regressor", "frog.core.tensor.ml-svm-regressor.v1", false, false},
    {"array.tensor.ml-svm-classifier", "frog.core.tensor.ml-svm-classifier.v1", false, false},
    {"array.tensor.ml-binarizer", "frog.core.tensor.ml-binarizer.v1", false, false},
    {"array.tensor.ml-normalizer", "frog.core.tensor.ml-normalizer.v1", false, false},
    {"array.tensor.ml-scaler", "frog.core.tensor.ml-scaler.v1", false, false},
    {"array.tensor.ml-imputer", "frog.core.tensor.ml-imputer.v1", false, false},
    {"array.tensor.ml-array-feature-extractor", "frog.core.tensor.ml-array-feature-extractor.v1", false, false},
    {"array.tensor.tf-idf-vectorizer", "frog.core.tensor.tf-idf-vectorizer.v1", false, false},
    {"array.tensor.non-max-suppression", "frog.core.tensor.non-max-suppression.v1", false, false},
    {"array.tensor.deform-conv", "frog.core.tensor.deform-conv.v1", false, false},
    {"array.tensor.affine-grid", "frog.core.tensor.affine-grid.v1", false, false},
    {"array.tensor.center-crop-pad", "frog.core.tensor.center-crop-pad.v1", false, false},
    {"array.tensor.col2im", "frog.core.tensor.col2im.v1", false, false},
    {"array.tensor.max-unpool", "frog.core.tensor.max-unpool.v1", false, false},
    {"array.tensor.roi-align", "frog.core.tensor.roi-align.v1", false, false},
    {"array.tensor.upsample", "frog.core.tensor.upsample.v1", false, false},
    {"array.tensor.det", "frog.core.tensor.det.v1", false, false},
    {"array.tensor.lrn", "frog.core.tensor.lrn.v1", false, false},
    {"array.tensor.max-roi-pool", "frog.core.tensor.max-roi-pool.v1", false, false},
    {"array.tensor.tensor-scatter", "frog.core.tensor.tensor-scatter.v1", false, false},
    {"array.tensor.rotary-embedding", "frog.core.tensor.rotary-embedding.v1", false, false},
    {"array.tensor.mel-weight-matrix", "frog.core.tensor.mel-weight-matrix.v1", false, false},
    {"array.tensor.einsum", "frog.core.tensor.einsum.v1", false, true},
    {"array.tensor.dft", "frog.core.tensor.dft.v1", false, false},
    {"array.tensor.stft", "frog.core.tensor.stft.v1", false, false},
    {"array.tensor.blackman-window", "frog.core.tensor.blackman-window.v1", false, false},
    {"array.tensor.hamming-window", "frog.core.tensor.hamming-window.v1", false, false},
    {"array.tensor.hann-window", "frog.core.tensor.hann-window.v1", false, false},
    {"array.tensor.grid-sample", "frog.core.tensor.grid-sample.v1", false, false},
    {"array.tensor.attention", "frog.core.tensor.attention.v1", false, false},
    {"array.tensor.quantize-linear","frog.core.tensor.quantize-linear.v1",false,false},
    {"array.tensor.dequantize-linear","frog.core.tensor.dequantize-linear.v1",false,false},
    {"array.tensor.dynamic-quantize-linear","frog.core.tensor.dynamic-quantize-linear.v1",false,false},
    {"array.tensor.matmul-integer","frog.core.tensor.matmul-integer.v1",false,false},
    {"array.tensor.conv-integer","frog.core.tensor.conv-integer.v1",false,false},
    {"array.tensor.qlinear-matmul","frog.core.tensor.qlinear-matmul.v1",false,false},
    {"array.tensor.qlinear-conv","frog.core.tensor.qlinear-conv.v1",false,false},
    {"array.tensor.gather-elements","frog.core.tensor.gather-elements.v1",false,false},
    {"array.tensor.gather-nd","frog.core.tensor.gather-nd.v1",false,false},
    {"array.tensor.scatter","frog.core.tensor.scatter.v1",false,false},
    {"array.tensor.scatter-elements","frog.core.tensor.scatter-elements.v1",false,false},
    {"array.tensor.scatter-nd","frog.core.tensor.scatter-nd.v1",false,false},
    {"array.tensor.softmax-cross-entropy-loss","frog.core.tensor.softmax-cross-entropy-loss.v1",false,false},
    {"array.tensor.negative-log-likelihood-loss","frog.core.tensor.negative-log-likelihood-loss.v1",false,false},
    {"array.tensor.erf","frog.core.tensor.erf.v1",false,false},
    {"array.tensor.reciprocal","frog.core.tensor.reciprocal.v1",false,false},
    {"array.tensor.hard-swish","frog.core.tensor.hard-swish.v1",false,false},
    {"array.tensor.gelu","frog.core.tensor.gelu.v1",false,false},
    {"array.tensor.swiglu","frog.core.tensor.swiglu.v1",false,false},
    {"array.tensor.lp-normalization","frog.core.tensor.lp-normalization.v1",false,false},
    {"array.tensor.layer-normalization","frog.core.tensor.layer-normalization.v1",false,false},
    {"array.tensor.rms-normalization","frog.core.tensor.rms-normalization.v1",false,false},
    {"array.tensor.group-normalization","frog.core.tensor.group-normalization.v1",false,false},
    {"array.tensor.celu","frog.core.tensor.celu.v1",false,false},
    {"array.tensor.hard-sigmoid","frog.core.tensor.hard-sigmoid.v1",false,false},
    {"array.tensor.mish","frog.core.tensor.mish.v1",false,false},
    {"array.tensor.swish","frog.core.tensor.swish.v1",false,false},
    {"array.tensor.mean-variance-normalization","frog.core.tensor.mean-variance-normalization.v1",false,false},
    {"array.tensor.arg-max","frog.core.tensor.arg-max.v1",false,false},
    {"array.tensor.arg-min","frog.core.tensor.arg-min.v1",false,false},
    {"array.tensor.cum-sum","frog.core.tensor.cum-sum.v1",false,false},
    {"array.tensor.cum-prod","frog.core.tensor.cum-prod.v1",false,false},
    {"array.tensor.trilu","frog.core.tensor.trilu.v1",false,false},
    {"array.tensor.top-k","frog.core.tensor.top-k.v1",false,false},
    {"array.tensor.reverse-sequence","frog.core.tensor.reverse-sequence.v1",false,false},
    {"array.tensor.equal","frog.core.tensor.equal.v1",false,false},
    {"array.tensor.greater","frog.core.tensor.greater.v1",false,false},
    {"array.tensor.less","frog.core.tensor.less.v1",false,false},
    {"array.tensor.greater-or-equal","frog.core.tensor.greater-or-equal.v1",false,false},
    {"array.tensor.less-or-equal","frog.core.tensor.less-or-equal.v1",false,false},
    {"array.tensor.where","frog.core.tensor.where.v1",false,false},
    {"array.tensor.bit-shift","frog.core.tensor.bit-shift.v1",false,false},
    {"array.tensor.logical-and","frog.core.tensor.logical-and.v1",false,false},
    {"array.tensor.logical-or","frog.core.tensor.logical-or.v1",false,false},
    {"array.tensor.logical-xor","frog.core.tensor.logical-xor.v1",false,false},
    {"array.tensor.logical-not","frog.core.tensor.logical-not.v1",false,false},
    {"array.tensor.identity","frog.core.tensor.identity.v1",false,false},
    {"array.tensor.bitwise-and","frog.core.tensor.bitwise-and.v1",false,false},
    {"array.tensor.bitwise-or","frog.core.tensor.bitwise-or.v1",false,false},
    {"array.tensor.bitwise-xor","frog.core.tensor.bitwise-xor.v1",false,false},
    {"array.tensor.bitwise-not","frog.core.tensor.bitwise-not.v1",false,false},
    {"array.tensor.mod","frog.core.tensor.mod.v1",false,false},
    {"array.tensor.is-nan","frog.core.tensor.is-nan.v1",false,false},
    {"array.tensor.is-inf","frog.core.tensor.is-inf.v1",false,false},
    {"array.tensor.constant-of-shape","frog.core.tensor.constant-of-shape.v1",false,false},
    {"array.tensor.eye-like","frog.core.tensor.eye-like.v1",false,false},
    {"array.tensor.shape-of","frog.core.tensor.shape-of.v1",false,false},
    {"array.tensor.size-of","frog.core.tensor.size-of.v1",false,false},
    {"array.tensor.slice","frog.core.tensor.slice.v1",false,false},
    {"array.tensor.shrink","frog.core.tensor.shrink.v1",false,false},
    {"array.tensor.instance-normalization","frog.core.tensor.instance-normalization.v1",false,false},
    {"array.tensor.tile","frog.core.tensor.tile.v1",false,false},
    {"array.tensor.space-to-depth","frog.core.tensor.space-to-depth.v1",false,false},
    {"array.tensor.depth-to-space","frog.core.tensor.depth-to-space.v1",false,false},
    {"array.tensor.conv-transpose","frog.core.tensor.conv-transpose.v1",false,false},
    {"array.tensor.cast","frog.core.tensor.cast.v1",false,false},
    {"array.tensor.cast-like","frog.core.tensor.cast-like.v1",false,false},
    {"array.tensor.string-normalize","frog.core.tensor.string-normalize.v1",false,false},
    {"array.tensor.string-concat","frog.core.tensor.string-concat.v1",false,false},
    {"array.tensor.string-split","frog.core.tensor.string-split.v1",false,false},
    {"array.tensor.regex-full-match","frog.core.tensor.regex-full-match.v1",false,false},
    {"array.tensor.image-decoder","frog.core.tensor.image-decoder.v1",false,false},
    {"array.tensor.sequence-empty","frog.core.tensor.sequence-empty.v1",false,false},
    {"array.tensor.sequence-construct","frog.core.tensor.sequence-construct.v1",false,true},
    {"array.tensor.sequence-length","frog.core.tensor.sequence-length.v1",false,false},
    {"array.tensor.sequence-at","frog.core.tensor.sequence-at.v1",false,false},
    {"array.tensor.sequence-insert","frog.core.tensor.sequence-insert.v1",false,false},
    {"array.tensor.sequence-erase","frog.core.tensor.sequence-erase.v1",false,false},
    {"array.tensor.sequence-split","frog.core.tensor.sequence-split.v1",false,false},
    {"array.tensor.sequence-concat","frog.core.tensor.sequence-concat.v1",false,false},
    {"array.tensor.optional-get","frog.core.tensor.optional-get.v1",false,false},
    {"array.tensor.optional-has","frog.core.tensor.optional-has.v1",false,false},
    {"array.tensor.gemm","frog.core.tensor.gemm.v1",false,false},
    {"array.tensor.matmul","frog.core.tensor.matmul.v1",false,false},
    {"array.tensor.reducesum","frog.core.tensor.reducesum.v1",true,false},
    {"array.tensor.reducemean","frog.core.tensor.reducemean.v1",true,false},
    {"array.tensor.reduceprod","frog.core.tensor.reduceprod.v1",true,false},
    {"array.tensor.reducemin","frog.core.tensor.reducemin.v1",true,false},
    {"array.tensor.reducemax","frog.core.tensor.reducemax.v1",true,false},
    {"array.tensor.reducel1","frog.core.tensor.reducel1.v1",true,false},
    {"array.tensor.reducel2","frog.core.tensor.reducel2.v1",true,false},
    {"array.tensor.reducelogsum","frog.core.tensor.reducelogsum.v1",true,false},
    {"array.tensor.reducelogsumexp","frog.core.tensor.reducelogsumexp.v1",true,false},
    {"array.tensor.reducesumsquare","frog.core.tensor.reducesumsquare.v1",true,false},
    {"array.tensor.div","frog.core.tensor.div.v1",false,false},
    {"array.tensor.pow","frog.core.tensor.pow.v1",false,false},
    {"array.tensor.min","frog.core.tensor.min.v1",false,true},
    {"array.tensor.max","frog.core.tensor.max.v1",false,true},
    {"array.tensor.sum","frog.core.tensor.sum.v1",false,true},
    {"array.tensor.mean","frog.core.tensor.mean.v1",false,true},
    {"array.tensor.clip","frog.core.tensor.clip.v1",false,false},
    {"array.tensor.selu","frog.core.tensor.selu.v1",false,false},
};
inline constexpr const TensorMathDefinition *tensorMath(std::string_view id) noexcept {
    if (id.starts_with("frog.studio.")) id.remove_prefix(12);
    for (const auto &op:tensorMathOps) if (op.catalog==id || op.operation==id) return &op;
    return nullptr;
}
inline bool tensorDequantizePacked(std::string_view id) {
    const auto *operation = tensorMath(id);
    return operation && operation->catalog == "array.tensor.dequantize-packed";
}

inline bool tensorRandomExplicitShape(std::string_view id) {
    const auto *operation = tensorMath(id);
    const auto *spec = operation ? frog::semantics::onnx_selection::find(operation->catalog) : nullptr;
    return spec && frog::semantics::onnx_selection::hasExplicitRandomShape(spec->kind);
}

inline constexpr bool tensorTextOp(std::string_view catalog) {
    return catalog=="array.tensor.string-normalize" || catalog=="array.tensor.string-concat" || catalog=="array.tensor.string-split" || catalog=="array.tensor.regex-full-match";
}
inline bool textTensor(const binding::TypeRef &t) {
    auto leaf=binding::TypeRef::primitive("string");
    return t.rank<=16 && t.canonical()==(t.rank?binding::TypeRef::array(leaf,t.rank):leaf).canonical();
}
inline binding::TypeRef textResultType(std::string_view leaf,unsigned rank) {
    auto t=binding::TypeRef::primitive(std::string(leaf));
    return rank?binding::TypeRef::array(t,rank):t;
}

inline bool tensorCast(std::string_view catalog) {
    return catalog=="array.tensor.cast" || catalog=="array.tensor.cast-like";
}
inline std::string castLeaf(const binding::TypeRef &type) {
    if (type.rank>16 || (type.rank && type.children.size()!=1)) return {};
    auto leaf=type.rank ? type.children.front().canonical() : type.canonical();
    if (leaf!="string" && !frog::semantics::numeric_cast::find(leaf)) return {};
    return type.canonical()==textResultType(leaf,type.rank).canonical() ? leaf : std::string{};
}

inline std::string tensorTransportLeaf(const binding::TypeRef &type) {
    if (type.rank<=16) {
        for (const auto leaf : {"c32", "c64"})
            if (binding::fullTypeEqual(type, textResultType(leaf, type.rank))) return leaf;
    }
    return castLeaf(type);
}

inline constexpr bool tensorSequenceOp(std::string_view catalog) {
    return catalog.starts_with("array.tensor.sequence-");
}
inline bool sequenceSupportedLeaf(std::string_view name) {
    return name == "string" || name == "c32" || name == "c64" || frog::semantics::numeric_cast::find(name);
}
inline binding::TypeRef sequenceType(const binding::TypeRef &leaf) {
    using T=binding::TypeRef;
    return T::array(T::cluster({"shape","data"},{T::array(T::primitive("u32"),1),T::array(leaf,1)}),1);
}
inline std::optional<binding::TypeRef> sequenceLeaf(const binding::TypeRef &t) {
    if (t.rank!=1 || t.children.size()!=1 || t.children[0].children.size()!=2) return {};
    const auto &flat=t.children[0].children[1];
    if (flat.children.size()!=1) return {};
    const auto &leaf=flat.children[0];
    if (!sequenceSupportedLeaf(leaf.name) || t.canonical()!=sequenceType(leaf).canonical()) return {};
    return leaf;
}

inline const binding::TypeRef *optionalPayloadType(const binding::TypeRef &source) {
    using namespace binding;
    const TypeRef *payload = &source;
    if (source.kind == TypeKind::Cluster) {
        if (source.fieldIds.size() != 2 || source.fieldIds[0] != "element1" || source.fieldIds[1] != "element2" ||
            source.children.size() != 2 || source.children[0] != TypeRef::primitive("bool")) return nullptr;
        payload = &source.children[1];
    }
    return sequenceLeaf(*payload) || payload->canonical() == "bool" ||
           (payload->rank && payload->canonical() == textResultType("bool", payload->rank).canonical()) ||
           !tensorTransportLeaf(*payload).empty() ? payload : nullptr;
}
inline std::optional<binding::TypeRef> seqTensorElement(const binding::TypeRef &t) {
    const auto &leaf=(t.rank && t.children.size()==1)?t.children[0]:t;
    if (!sequenceSupportedLeaf(leaf.name) || t.rank>16) return {};
    auto scalar=binding::TypeRef::primitive(leaf.name);
    if (t.canonical()!=(t.rank?binding::TypeRef::array(scalar,t.rank):scalar).canonical()) return {};
    return scalar;
}

inline constexpr bool tensorMatrixProduct(std::string_view op) {
    return op=="array.tensor.matmul" || op=="array.tensor.gemm";
}
inline constexpr unsigned tensorProductRank(unsigned left,unsigned right) {
    return (std::max)({left,right,2U})-unsigned(left==1)-unsigned(right==1);
}

inline constexpr bool compactTensorFloat(std::string_view type) noexcept {
    return type == "f16" || type == "bf16";
}
inline constexpr bool tensorMathLeaf(std::string_view op,std::string_view t) {
    if (compactTensorFloat(t)) return tensorMatrixProduct(op) || op == "array.tensor.reducemax" ||
        op == "array.tensor.reducemin" || op == "array.tensor.clip" || op == "array.tensor.div" ||
        op == "array.tensor.reducelogsum" || op == "array.tensor.reducelogsumexp" ||
        op == "array.tensor.reducesum" ||
        op == "array.tensor.reducel1" || op == "array.tensor.reducel2" ||
        op == "array.tensor.reduceprod" || op == "array.tensor.reducemean" ||
        op == "array.tensor.reducesumsquare" ||
        op=="array.tensor.min" || op=="array.tensor.max" || op=="array.tensor.pow" ||
        op=="array.tensor.sum" || op=="array.tensor.mean" || op=="array.tensor.selu";
    const bool real=t=="f32" || t=="f64";
    const bool integral=t=="u8" || t=="i8" || t=="u16" || t=="i16" || t=="u32" || t=="i32" || t=="u64" || t=="i64";
    if (tensorMatrixProduct(op)) return real || t=="i32" || t=="i64" || t=="u32" || t=="u64";
    if (op == "array.tensor.reducelogsumexp") return real || t == "i32" || t == "i64" || t == "u32" || t == "u64";
    if (op == "array.tensor.reducelogsum") return real || t == "i32" || t == "i64" || t == "u32" || t == "u64";
    if (op.ends_with(".selu") ||
        op.ends_with(".mean") || op.ends_with(".sum")) return real;
    if (op.ends_with(".reducemin") || op.ends_with(".reducemax"))
        return real || t=="bool" || (integral && t!="u16" && t!="i16");
    if (op.find(".reduce")!=std::string_view::npos) return real || t=="u32" || t=="i32" || t=="u64" || t=="i64";
    if (op.ends_with(".pow")) return real || t=="i32" || t=="i64";
    return real || integral;
}

struct TensorViewDefinition {std::string_view catalog,operation;};
inline constexpr TensorViewDefinition tensorViews[]{
    {"array.tensor.expand","frog.core.tensor.expand.v1"},
    {"array.tensor.flatten","frog.core.tensor.flatten.v1"},
    {"array.tensor.transpose","frog.core.tensor.transpose.v1"},
    {"array.tensor.squeeze","frog.core.tensor.squeeze.v1"},
    {"array.tensor.gather","frog.core.tensor.gather.v1"},
    {"array.tensor.concat","frog.core.tensor.concat.v1"},
    {"array.tensor.split","frog.core.tensor.split.v1"},
};
inline constexpr const TensorViewDefinition *tensorView(std::string_view id) noexcept {
    if (id.starts_with("frog.studio.")) id.remove_prefix(12);
    for (const auto &op:tensorViews) if (op.catalog==id || op.operation==id) return &op;
    return nullptr;
}
struct AxisNormalizationDefinition {std::string_view catalog,operation;};
inline constexpr AxisNormalizationDefinition axisNormalizations[]{
    {"array.tensor.softmax","frog.core.tensor.softmax.v1"},
    {"array.tensor.log-softmax","frog.core.tensor.log-softmax.v1"},
    {"array.tensor.hardmax","frog.core.tensor.hardmax.v1"},
};
inline constexpr const AxisNormalizationDefinition *axisNormalization(std::string_view id) noexcept {
    if (id.starts_with("frog.studio.")) id.remove_prefix(12);
    for (const auto &op:axisNormalizations) if (op.catalog==id || op.operation==id) return &op;
    return nullptr;
}
struct TensorPadBatch {std::string_view catalog,operation; bool pad;};
inline constexpr TensorPadBatch padBatchOperations[]{
    {"array.tensor.pad","frog.core.tensor.pad.v1",true},
    {"array.tensor.batch-normalization","frog.core.tensor.batch-normalization.v1",false},
};
inline constexpr const TensorPadBatch *tensorPadBatch(std::string_view id) noexcept {
    if (id.starts_with("frog.studio.")) id.remove_prefix(12);
    for (const auto &op:padBatchOperations) if (op.catalog==id || op.operation==id) return &op;
    return nullptr;
}
inline bool padBatchRequired(const TensorPadBatch &op,std::string_view k) {
    return k=="data" || (op.pad?k=="pads":(k=="scale" || k=="bias" || k=="mean" || k=="variance"));
}
struct ElementwiseDefinition {std::string_view catalog,operation; bool parameter;};
inline constexpr ElementwiseDefinition elementwiseOperations[]{
    {"array.tensor.abs","frog.core.tensor.abs.v1",false},
    {"array.tensor.neg","frog.core.tensor.neg.v1",false},
    {"array.tensor.ceil","frog.core.tensor.ceil.v1",false},
    {"array.tensor.floor","frog.core.tensor.floor.v1",false},
    {"array.tensor.round","frog.core.tensor.round.v1",false},
    {"array.tensor.sign","frog.core.tensor.sign.v1",false},
    {"array.tensor.exp","frog.core.tensor.exp.v1",false},
    {"array.tensor.expm1","frog.core.tensor.expm1.v1",false},
    {"array.tensor.log1p","frog.core.tensor.log1p.v1",false},
    {"array.tensor.log","frog.core.tensor.log.v1",false},
    {"array.tensor.tanh","frog.core.tensor.tanh.v1",false},
    {"array.tensor.sinh","frog.core.tensor.sinh.v1",false},
    {"array.tensor.cosh","frog.core.tensor.cosh.v1",false},
    {"array.tensor.asinh","frog.core.tensor.asinh.v1",false},
    {"array.tensor.acosh","frog.core.tensor.acosh.v1",false},
    {"array.tensor.atanh","frog.core.tensor.atanh.v1",false},
    {"array.tensor.sin","frog.core.tensor.sin.v1",false},
    {"array.tensor.cos","frog.core.tensor.cos.v1",false},
    {"array.tensor.tan","frog.core.tensor.tan.v1",false},
    {"array.tensor.asin","frog.core.tensor.asin.v1",false},
    {"array.tensor.acos","frog.core.tensor.acos.v1",false},
    {"array.tensor.atan","frog.core.tensor.atan.v1",false},
    {"array.tensor.sqrt","frog.core.tensor.sqrt.v1",false},
    {"array.tensor.prelu","frog.core.tensor.prelu.v1",true},
    {"array.tensor.relu","frog.core.tensor.relu.v1",false},
    {"array.tensor.elu","frog.core.tensor.elu.v1",true},
    {"array.tensor.thresholdedrelu","frog.core.tensor.thresholdedrelu.v1",true},
    {"array.tensor.sigmoid","frog.core.tensor.sigmoid.v1",false},
    {"array.tensor.softplus","frog.core.tensor.softplus.v1",false},
    {"array.tensor.softsign","frog.core.tensor.softsign.v1",false},
};
inline constexpr const ElementwiseDefinition *elementwiseDefinition(std::string_view id) noexcept {
    if (id.starts_with("frog.studio.")) id.remove_prefix(12);
    for (const auto &op:elementwiseOperations) if (op.catalog==id || op.operation==id) return &op;
    return nullptr;
}
bool elementwiseType(const binding::TypeRef &type);
bool elementwiseType(const ElementwiseDefinition &operation, const binding::TypeRef &type);
bool elementwiseParameter(const ElementwiseDefinition &operation, const binding::TypeRef &data,
                          const binding::TypeRef &parameter);
struct TensorPoolDefinition { std::string_view catalog, operation; bool global, indices, lp = false; };
inline constexpr TensorPoolDefinition tensorPools[]{
    {"array.tensor.lp-pool","frog.core.tensor.lp-pool.v1",false,false,true},
    {"array.tensor.global-lp-pool","frog.core.tensor.global-lp-pool.v1",true,false,true},
    {"array.tensor.max-pool","frog.core.tensor.max-pool.v1",false,true},
    {"array.tensor.average-pool","frog.core.tensor.average-pool.v1",false,false},
    {"array.tensor.global-max-pool","frog.core.tensor.global-max-pool.v1",true,false},
    {"array.tensor.global-average-pool","frog.core.tensor.global-average-pool.v1",true,false},
};
inline constexpr const TensorPoolDefinition *tensorPool(std::string_view id) noexcept {
    if (id.starts_with("frog.studio.")) id.remove_prefix(12);
    for (const auto &pool:tensorPools) if (id==pool.catalog || id==pool.operation) return &pool;
    return nullptr;
}
std::optional<binding::TypeRef> tensorPoolPort(const TensorPoolDefinition &,std::string_view,
                                               const binding::TypeRef &,const binding::TypeRef &connectedType = {});
inline constexpr std::string_view tensorConvId="frog.core.tensor.conv.v1";
inline bool isTensorConv(std::string_view id) noexcept {
    return id==tensorConvId || id=="array.tensor.conv" || id=="frog.studio.array.tensor.conv";
}
[[nodiscard]] std::optional<binding::TypeRef> tensorConvPortType(std::string_view port,const binding::TypeRef &data,bool transpose=false);
inline constexpr bool tensorRearrangement(std::string_view cat) noexcept {
    return cat=="array.tensor.tile" || cat=="array.tensor.depth-to-space" ||
           cat=="array.tensor.space-to-depth" || cat=="array.tensor.conv-transpose";
}
inline bool geometryDataType(std::string_view catalog,const binding::TypeRef& data) {
    if (catalog=="array.tensor.conv-transpose") return tensorConvPortType("data",data,true).has_value();
    return !tensorTransportLeaf(data).empty() && (catalog=="array.tensor.tile" || data.rank==4);
}
inline std::optional<binding::TypeRef> geometrySetting(std::string_view cat,std::string_view port) {
    using binding::TypeRef;
    const auto i64=TypeRef::primitive("i64");
    if (cat=="array.tensor.tile") {
        if (port=="repeats") return TypeRef::array(i64,1);
    } else if (cat=="array.tensor.conv-transpose") {
        return tensorConvPortType(port,TypeRef{},true);
    } else if (port=="blocksize" || port=="channel_first") return i64;
    return {};
}


inline constexpr bool tensorSliceOrNormalize(std::string_view cat) noexcept {
    return cat=="array.tensor.slice" || cat=="array.tensor.shrink" || cat=="array.tensor.instance-normalization";
}
inline bool sliceDataType(std::string_view cat,const binding::TypeRef& type) {
    const auto leaf=castLeaf(type);
    if (cat=="array.tensor.slice") return type.rank>=1 && !tensorTransportLeaf(type).empty();
    if (cat=="array.tensor.instance-normalization")
        return type.rank>=3 && (leaf=="f32" || leaf=="f64" || compactTensorFloat(leaf));
    return cat=="array.tensor.shrink" &&
        (leaf=="f16" || leaf=="f32" || leaf=="f64" ||
         leaf=="i8" || leaf=="i16" || leaf=="i32" || leaf=="i64" ||
         leaf=="u8" || leaf=="u16" || leaf=="u32" || leaf=="u64");
}
inline bool sliceIndexType(const binding::TypeRef& type) {
    return type.rank==1 && (castLeaf(type)=="i32" || castLeaf(type)=="i64");
}
inline std::optional<binding::TypeRef> sliceParamType(std::string_view cat,std::string_view port,const binding::TypeRef& data) {
    if (port=="result" || port=="data") return data;
    if (cat=="array.tensor.shrink" && (port=="bias" || port=="lambd")) return binding::TypeRef::primitive("f64");
    if (cat=="array.tensor.instance-normalization") {
        if (port=="epsilon") return binding::TypeRef::primitive("f64");
        if (port=="bias" || port=="scale") return binding::TypeRef::array(binding::TypeRef::primitive(castLeaf(data)),1);
    }
    return {};
}

inline constexpr bool tensorCreation(std::string_view cat) noexcept {
    return cat=="array.tensor.constant-of-shape" || cat=="array.tensor.eye-like" ||
           cat=="array.tensor.shape-of" || cat=="array.tensor.size-of";
}
inline bool creationNumeric(const binding::TypeRef& type) {
    const auto leaf=castLeaf(type);
    return !leaf.empty() && leaf!="string";
}

namespace predicate = frog::semantics::onnx_predicate;

namespace axisIndex = frog::semantics::onnx_axis_index;

inline std::string axisDataLeaf(const axisIndex::Spec &spec, const binding::TypeRef &type) {
    if ((spec.kind == axisIndex::Kind::ReverseSequence || spec.kind == axisIndex::Kind::Trilu) && type.rank >= 2 && type.rank <= 16) {
        for (const auto leaf : {"c32", "c64"})
            if (binding::fullTypeEqual(type, textResultType(leaf, type.rank))) return leaf;
    }
    return castLeaf(type);
}

namespace composedTensor = frog::semantics::onnx_composed;

namespace normalizeActivation = frog::semantics::onnx_normalization_activation;

namespace lossRule = frog::semantics::onnx_loss;

namespace indexedRule = frog::semantics::onnx_indexed;

namespace quantRule = frog::semantics::onnx_quantization;
namespace attentionRule = frog::semantics::onnx_attention;
namespace resamplingRule = frog::semantics::onnx_resampling;
namespace spectralRule = frog::semantics::onnx_spectral;
namespace geometryRule = frog::semantics::onnx_geometry;
namespace selectionRule = frog::semantics::onnx_selection;

struct TensorShapeIdentity { std::string_view catalog, operation, parameter; };
inline constexpr TensorShapeIdentity tensorShapeOperations[]{
    {"array.tensor.reshape", "frog.core.tensor.reshape.v1", "shape"},
    {"array.tensor.reshape-literal-zero", "frog.core.tensor.reshape-literal-zero.v1", "shape"},
    {"array.tensor.unsqueeze", "frog.core.tensor.unsqueeze.v1", "axes"},
};
inline constexpr const TensorShapeIdentity *tensorShapeIdentity(std::string_view id) noexcept {
    if (id.starts_with("frog.studio.")) id.remove_prefix(12);
    for (const auto &entry : tensorShapeOperations)
        if (id == entry.catalog || id == entry.operation) return &entry;
    return nullptr;
}
[[nodiscard]] std::optional<binding::TypeRef> tensorShapeResultType(const binding::TypeRef &data, unsigned rank);
[[nodiscard]] std::optional<binding::TypeRef> tensorViewResultType(const binding::TypeRef &data, unsigned rank);
inline constexpr std::string_view canonicalNumericCoercionId="frog.studio.numeric.coerce.ieee-even-modulo.v1";
inline constexpr std::string_view canonicalNumericCoercionProfile="frog.studio.numeric.coercion.ieee-even-modulo@1";
inline constexpr std::string_view canonicalNumericExactAbsId="frog.studio.numeric.absolute.exact-width.v1";
struct CanonicalNumericAggregatePort {std::string id;binding::TypeRef type;bool input=false,connected=true;};
// Scalar-only connector adaptation. This says nothing about a receiver's
// policy: its real NumericImplicit contract must also be checked by the caller.
[[nodiscard]] bool canonicalNumericScalarCoercionSupported(const binding::TypeRef &source,
    const binding::TypeRef &target) noexcept;
// Lossless scalar join at a multi-region output. A false result keeps
// the ordinary exact contract (including nominal schemas and aggregates).
[[nodiscard]] bool numericTunnelWidening(const binding::TypeRef &source,
    const binding::TypeRef &target) noexcept;
struct CanonicalNumericCoercionRecipe {std::string_view operationId,inputPort;};
// A derived Array receiver can reuse an existing typed conversion tree when
// its complete result is exactly the receiver schema. Nominal types, arbitrary
// shape changes and unqualified Complex projections are never erased here.
[[nodiscard]] std::optional<CanonicalNumericCoercionRecipe> canonicalNumericTreeCoercionRecipe(
    const binding::TypeRef &source,const binding::TypeRef &target) noexcept;
// Nonempty only for an authored explicit conversion with a fixed destination.
[[nodiscard]] std::string_view canonicalNumericConversionTarget(std::string_view) noexcept;
[[nodiscard]] std::string_view canonicalNumericAggregateMigrationIdentity(std::string_view catalog) noexcept;
[[nodiscard]] bool canonicalNumericAggregateOperationSupported(std::string_view) noexcept;
// The scalar coercion/exact-Abs contracts use ordered in/result connectors.
// Add retains actual driven a,b,input_3..16 and finite primitives/Arrays.
// Nominal types/Records/complex/fixed-point stay outside these contracts.
[[nodiscard]] bool canonicalNumericAggregateSignatureValid(std::string_view,
    std::span<const CanonicalNumericAggregatePort>,std::string *message=nullptr,std::string *port=nullptr) noexcept;
// Keep the exact same-type i32/u32/i64/u64/f64 intrinsic and IEEE slots.
// Only admitted mixed/narrow/Array signatures require the owned service.
[[nodiscard]] bool canonicalNumericAggregateShouldUse(std::span<const CanonicalNumericAggregatePort>) noexcept;
}
