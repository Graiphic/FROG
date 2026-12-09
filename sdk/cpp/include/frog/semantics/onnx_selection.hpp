// SPDX-License-Identifier: Apache-2.0
#pragma once

#include "frog/semantics/onnx_arity.hpp"
#include "frog/semantics/onnx_bitcast.hpp"
#include "frog/semantics/onnx_resampling.hpp"

#include <charconv>

namespace frog::semantics::onnx_selection {

using onnx_resampling::Operand;
using onnx_resampling::Types;
namespace numeric = numeric_cast;
enum class Kind { bitCast, compress, nonzero, oneHot, range, unique, dropout, causalConvWithState, linearAttention, rnn, gru, lstm, randomUniform, randomNormal, randomUniformLike, randomNormalLike, bernoulli, multinomial, nonMaxSuppression, deformConv, tfIdfVectorizer, mlBinarizer, mlNormalizer, mlScaler, mlImputer, mlArrayFeatureExtractor, mlLabelEncoder, mlCategoryMapper, mlOneHotEncoder, mlLinearRegressor, mlLinearClassifier, mlFeatureVectorizer, mlTreeEnsemble, mlTreeEnsembleRegressor, mlTreeEnsembleClassifier, mlSVMRegressor, trainingAdagrad, trainingAdam, trainingMomentum, mlSVMClassifier, pack, unpack, dequantizePacked, geGlu, groupedMatMul, logCumSumExp };
struct Port { std::string_view id, type; bool required, output; };

inline constexpr Port packPorts[]{
    {"data","T:any",true,false},
    {"bits","i64",false,false},
    {"radix","i64",false,false},
    {"group_size","i64",false,false},
    {"axis","i64",false,false},
    {"prototype","T:any",false,false},
    {"result","T:any",true,true}
};
inline constexpr Port unpackPorts[]{
    {"data","T:any",true,false},
    {"count","i64",true,false},
    {"bits","i64",false,false},
    {"radix","i64",false,false},
    {"group_size","i64",false,false},
    {"axis","i64",false,false},
    {"result","T:any",true,true}
};
inline constexpr Port dequantizePackedPorts[]{
    {"data","T:any",true,false}, {"format","string",true,false}, {"shape","array<i64>",true,false},
    {"prototype","T:any",false,false}, {"result","T:any",true,true}
};
inline constexpr Port geGluPorts[]{
    {"data","T:any",true,false},
    {"other","T:any",true,false},
    {"approximate","string",false,false},
    {"result","T:any",true,true},
};
inline constexpr Port groupedMatMulPorts[]{
    {"data","T:any",true,false},
    {"weights","T:any",true,false},
    {"group_indices","T:any",true,false},
    {"bias","T:any",false,false},
    {"trans_b","i64",false,false},
    {"result","T:any",true,true},
};
inline constexpr Port logCumSumExpPorts[]{
    {"data","T:any",true,false},
    {"axis","i64",false,false},
    {"result","T:any",true,true},
};
inline constexpr Port bitCastPorts[]{
    {"data","T:any",true,false}, {"prototype","T:any",true,false}, {"result","T:any",true,true}
};
inline constexpr Port compressPorts[]{
    {"data","T:any",true,false}, {"condition","array<bool>",true,false},
    {"axis","i64",false,false}, {"result","T:any",true,true}
};
inline constexpr Port nonzeroPorts[]{
    {"data","T:any",true,false}, {"result","array<i64,rank=2>",true,true}
};
inline constexpr Port oneHotPorts[]{
    {"indices","T:any",true,false}, {"depth","T:any",true,false}, {"values","T:any",true,false},
    {"axis","i64",false,false}, {"allow_negative","bool",false,false}, {"result","T:any",true,true}
};
inline constexpr Port rangePorts[]{
    {"start","T:any",true,false}, {"limit","T:any",true,false}, {"delta","T:any",true,false},
    {"stash_type","i64",false,false}, {"result","T:any",true,true}
};
inline constexpr Port uniquePorts[]{
    {"data","T:any",true,false}, {"axis","i64",false,false}, {"sorted","bool",false,false},
    {"result","T:any",true,true}, {"indices","array<i64>",false,true},
    {"inverse_indices","array<i64>",false,true}, {"counts","array<i64>",false,true}
};

inline constexpr Port dropoutPorts[]{
    {"data","T:any",true,false}, {"ratio","T:any",false,false},
    {"training_mode","bool",false,false}, {"seed","i64",false,false},
    {"result","T:any",true,true}, {"mask","T:any",false,true},
    {"legacy_mask","T:any",false,true},
};

inline constexpr Port causalConvWithStatePorts[]{
    {"data","T:any",true,false}, {"weight","T:any",true,false},
    {"bias","T:any",false,false}, {"past_state","T:any",false,false},
    {"activation","string",false,false}, {"dilation","i64",false,false},
    {"result","T:any",true,true}, {"present_state","T:any",false,true},
};

inline constexpr Port linearAttentionPorts[]{
    {"query","T:any",true,false}, {"key","T:any",true,false}, {"value","T:any",true,false},
    {"past_state","T:any",false,false}, {"decay","T:any",false,false}, {"beta","T:any",false,false},
    {"q_num_heads","i64",true,false}, {"kv_num_heads","i64",true,false},
    {"update_rule","string",false,false}, {"scale","f32",false,false}, {"chunk_size","i64",false,false},
    {"v_num_heads","i64",false,false},
    {"result","T:any",true,true}, {"present_state","T:any",false,true}, {"states","T:any",false,true},
};

inline constexpr Port rnnPorts[]{
    {"data","T:any",true,false},
    {"weight","T:any",true,false},
    {"recurrent_weight","T:any",true,false},
    {"bias","T:any",false,false},
    {"sequence_lens","array<i32>",false,false},
    {"initial_hidden","T:any",false,false},
    {"hidden_size","i64",false,false},
    {"direction","string",false,false},
    {"layout","i64",false,false},
    {"activations","array<string>",false,false},
    {"activation_alpha","array<f32>",false,false},
    {"activation_beta","array<f32>",false,false},
    {"clip","f32",false,false},
    {"result","T:any",false,true},
    {"hidden_state","T:any",false,true},
};

inline constexpr Port gruPorts[]{
    {"data","T:any",true,false},
    {"weight","T:any",true,false},
    {"recurrent_weight","T:any",true,false},
    {"bias","T:any",false,false},
    {"sequence_lens","array<i32>",false,false},
    {"initial_hidden","T:any",false,false},
    {"hidden_size","i64",false,false},
    {"direction","string",false,false},
    {"layout","i64",false,false},
    {"activations","array<string>",false,false},
    {"activation_alpha","array<f32>",false,false},
    {"activation_beta","array<f32>",false,false},
    {"clip","f32",false,false},
    {"linear_before_reset","i64",false,false},
    {"result","T:any",false,true},
    {"hidden_state","T:any",false,true},
};

inline constexpr Port lstmPorts[]{
    {"data","T:any",true,false},
    {"weight","T:any",true,false},
    {"recurrent_weight","T:any",true,false},
    {"bias","T:any",false,false},
    {"sequence_lens","array<i32>",false,false},
    {"initial_hidden","T:any",false,false},
    {"initial_cell","T:any",false,false},
    {"peepholes","T:any",false,false},
    {"hidden_size","i64",false,false},
    {"direction","string",false,false},
    {"layout","i64",false,false},
    {"activations","array<string>",false,false},
    {"activation_alpha","array<f32>",false,false},
    {"activation_beta","array<f32>",false,false},
    {"clip","f32",false,false},
    {"input_forget","i64",false,false},
    {"result","T:any",false,true},
    {"hidden_state","T:any",false,true},
    {"cell_state","T:any",false,true},
};

constexpr bool isRecurrent(Kind kind) {
    return kind == Kind::rnn || kind == Kind::gru || kind == Kind::lstm;
}

inline constexpr Port randomUniformPorts[]{
    {"shape","array<i64>",true,false},
    {"low","f32",false,false},
    {"high","f32",false,false},
    {"seed","f32",false,false},
    {"prototype","T:any",false,false},
    {"result","T:any",true,true},
};

inline constexpr Port randomNormalPorts[]{
    {"shape","array<i64>",true,false},
    {"mean","f32",false,false},
    {"scale","f32",false,false},
    {"seed","f32",false,false},
    {"prototype","T:any",false,false},
    {"result","T:any",true,true},
};

inline constexpr Port randomUniformLikePorts[]{
    {"data","T:any",true,false},
    {"low","f32",false,false},
    {"high","f32",false,false},
    {"seed","f32",false,false},
    {"prototype","T:any",false,false},
    {"result","T:any",true,true},
};

inline constexpr Port randomNormalLikePorts[]{
    {"data","T:any",true,false},
    {"mean","f32",false,false},
    {"scale","f32",false,false},
    {"seed","f32",false,false},
    {"prototype","T:any",false,false},
    {"result","T:any",true,true},
};

inline constexpr Port bernoulliPorts[]{
    {"data","T:any",true,false},
    {"seed","f32",false,false},
    {"prototype","T:any",false,false},
    {"result","T:any",true,true},
};

inline constexpr Port multinomialPorts[]{
    {"data","T:any",true,false},
    {"sample_size","i64",false,false},
    {"seed","f32",false,false},
    {"prototype","T:any",false,false},
    {"result","T:any",true,true},
};

constexpr bool hasExplicitRandomShape(Kind kind) {
    return kind == Kind::randomUniform || kind == Kind::randomNormal;
}

constexpr bool isRandomLike(Kind kind) {
    return kind == Kind::randomUniformLike || kind == Kind::randomNormalLike;
}

constexpr bool isRandom(Kind kind) {
    return hasExplicitRandomShape(kind) || isRandomLike(kind) ||
           kind == Kind::bernoulli || kind == Kind::multinomial;
}

inline constexpr Port nonMaxSuppressionPorts[]{
    {"boxes","array<f32,rank=3>",true,false},
    {"scores","array<f32,rank=3>",true,false},
    {"max_output_boxes_per_class","T:any",false,false},
    {"iou_threshold","T:any",false,false},
    {"score_threshold","T:any",false,false},
    {"center_point_box","bool",false,false},
    {"result","array<i64,rank=2>",true,true},
};

inline constexpr Port deformConvPorts[]{
    {"data","T:any",true,false},
    {"weight","T:any",true,false},
    {"offset","T:any",true,false},
    {"bias","T:any",false,false},
    {"mask","T:any",false,false},
    {"kernel_shape","array<i64>",false,false},
    {"dilations","array<i64>",false,false},
    {"strides","array<i64>",false,false},
    {"pads","array<i64>",false,false},
    {"group","i64",false,false},
    {"offset_group","i64",false,false},
    {"result","T:any",true,true},
};

inline constexpr Port tfIdfVectorizerPorts[]{
    {"data","T:any",true,false},
    {"mode","string",true,false},
    {"min_gram_length","i64",true,false},
    {"max_gram_length","i64",true,false},
    {"max_skip_count","i64",true,false},
    {"ngram_counts","array<i64>",true,false},
    {"ngram_indexes","array<i64>",true,false},
    {"pool_int64s","array<i64>",false,false},
    {"pool_strings","array<string>",false,false},
    {"weights","array<f32>",false,false},
    {"result","T:any",true,true},
};

inline constexpr Port mlBinarizerPorts[]{
    {"data","T:any",true,false},
    {"threshold","f32",false,false},
    {"result","T:any",true,true},
};

inline constexpr Port mlNormalizerPorts[]{
    {"data","T:any",true,false},
    {"norm","string",false,false},
    {"result","T:any",true,true},
};

inline constexpr Port mlScalerPorts[]{
    {"data","T:any",true,false},
    {"offset","array<f32>",true,false},
    {"scale","array<f32>",true,false},
    {"result","T:any",true,true},
};

inline constexpr Port mlImputerPorts[]{
    {"data","T:any",true,false},
    {"imputed_value_floats","array<f32>",false,false},
    {"imputed_value_int64s","array<i64>",false,false},
    {"replaced_value_float","f32",false,false},
    {"replaced_value_int64","i64",false,false},
    {"result","T:any",true,true},
};

inline constexpr Port mlArrayFeatureExtractorPorts[]{
    {"data","T:any",true,false},
    {"indices","T:any",true,false},
    {"result","T:any",true,true},
};

inline constexpr Port mlLabelEncoderPorts[]{
    {"data", "T:any", true, false},
    {"keys", "T:any", true, false},
    {"values", "T:any", true, false},
    {"fallback", "T:any", false, false},
    {"bitwise_keys", "bool", false, false},
    {"result", "T:any", true, true},
};

inline constexpr Port mlCategoryMapperPorts[]{
    {"data", "T:any", true, false},
    {"keys", "T:any", true, false},
    {"values", "T:any", true, false},
    {"fallback", "T:any", false, false},
    {"result", "T:any", true, true},
};

inline constexpr Port mlOneHotEncoderPorts[]{
    {"data", "T:any", true, false},
    {"categories", "T:any", true, false},
    {"zeros", "bool", false, false},
    {"result", "T:any", true, true},
};

inline constexpr Port mlLinearRegressorPorts[]{
    {"data", "T:any", true, false},
    {"coefficients", "array<f32>", true, false},
    {"intercepts", "array<f32>", false, false},
    {"targets", "i64", false, false},
    {"post_transform", "string", false, false},
    {"result", "T:any", true, true},
};

inline constexpr Port mlLinearClassifierPorts[]{
    {"data", "T:any", true, false},
    {"coefficients", "array<f32>", true, false},
    {"intercepts", "array<f32>", false, false},
    {"class_labels", "T:any", true, false},
    {"multi_class", "bool", false, false},
    {"post_transform", "string", false, false},
    {"labels", "T:any", false, true},
    {"result", "T:any", false, true},
};

inline constexpr unsigned maximumFeatureInputs = onnx_arity::maximumTensorArity;

inline std::optional<unsigned> featureInputIndex(std::string_view id) {
    if (id == "data") return 0;
    if (!id.starts_with("data_")) return {};
    id.remove_prefix(5);
    if (id.empty() || id.front() == '0') return {};
    unsigned ordinal{};
    const auto parsed = std::from_chars(id.data(), id.data() + id.size(), ordinal);
    if (parsed.ec != std::errc{} || parsed.ptr != id.data() + id.size() ||
        ordinal < 2 || ordinal > maximumFeatureInputs) return {};
    return ordinal - 1;
}

inline std::string featureInputId(unsigned index) {
    return index == 0 ? "data" : "data_" + std::to_string(index + 1);
}

inline constexpr Port mlFeatureVectorizerPorts[]{
    {"data", "T:any", true, false},
    {"widths", "array<i64>", true, false},
    {"result", "T:any", true, true},
};

inline constexpr Port mlTreePorts[]{
    {"data", "T:any", true, false},
    {"forest", "array<i64>", true, false},
    {"values", "array<f64>", true, false},
    {"result", "T:any", true, true},
};

inline constexpr Port mlTreeClassifierPorts[]{
    {"data", "T:any", true, false},
    {"forest", "array<i64>", true, false},
    {"values", "array<f64>", true, false},
    {"class_labels", "T:any", true, false},
    {"labels", "T:any", true, true},
    {"result", "T:any", true, true},
};

inline constexpr Port mlSvmPorts[]{
    {"data", "T:any", true, false},
    {"config", "array<i64>", true, false},
    {"values", "array<f64>", true, false},
    {"result", "T:any", true, true},
};

inline constexpr Port mlSvmClassifierPorts[]{
    {"data", "T:any", true, false},
    {"config", "array<i64>", true, false},
    {"values", "array<f64>", true, false},
    {"class_labels", "T:any", true, false},
    {"labels", "T:any", true, true},
    {"result", "T:any", true, true},
};

// SPDX-License-Identifier: Apache-2.0
inline constexpr Port trainingAdagradPorts[]{
    {"rate", "T:any", true, false},
    {"step", "i64", true, false},
    {"data", "T:any", true, false},
    {"gradient", "T:any", true, false},
    {"accumulator", "T:any", true, false},
    {"norm_coefficient", "f32", false, false},
    {"epsilon", "f32", false, false},
    {"decay_factor", "f32", false, false},
    {"result", "T:any", true, true},
    {"next_accumulator", "T:any", true, true},
};

inline constexpr Port trainingAdamPorts[]{
    {"rate", "T:any", true, false},
    {"step", "i64", true, false},
    {"data", "T:any", true, false},
    {"gradient", "T:any", true, false},
    {"momentum", "T:any", true, false},
    {"accumulator", "T:any", true, false},
    {"norm_coefficient", "f32", false, false},
    {"norm_coefficient_post", "f32", false, false},
    {"alpha", "f32", false, false},
    {"beta", "f32", false, false},
    {"epsilon", "f32", false, false},
    {"result", "T:any", true, true},
    {"next_momentum", "T:any", true, true},
    {"next_accumulator", "T:any", true, true},
};

inline constexpr Port trainingMomentumPorts[]{
    {"rate", "T:any", true, false},
    {"step", "i64", true, false},
    {"data", "T:any", true, false},
    {"gradient", "T:any", true, false},
    {"momentum", "T:any", true, false},
    {"norm_coefficient", "f32", true, false},
    {"alpha", "f32", true, false},
    {"beta", "f32", true, false},
    {"mode", "string", true, false},
    {"result", "T:any", true, true},
    {"next_momentum", "T:any", true, true},
};

struct Spec {
    Kind kind;
    std::string_view catalog, definition;
    std::span<const Port> ports;

    const Port *find(std::string_view id) const {
        for (const auto &port : ports) if (port.id == id) return &port;
        if (kind == Kind::mlFeatureVectorizer && featureInputIndex(id)) return &ports.front();
        return nullptr;
    }
};
inline constexpr Spec specs[]{
    {Kind::bitCast, "array.tensor.bit-cast", "frog.core.tensor.bit-cast.v1", bitCastPorts},
    {Kind::pack, "array.tensor.pack", "frog.core.tensor.pack.v1", packPorts},
    {Kind::unpack, "array.tensor.unpack", "frog.core.tensor.unpack.v1", unpackPorts},
    {Kind::dequantizePacked, "array.tensor.dequantize-packed", "frog.core.tensor.dequantize-packed.v1", dequantizePackedPorts},
    {Kind::geGlu, "array.tensor.geglu", "frog.core.tensor.geglu.v1", geGluPorts},
    {Kind::groupedMatMul, "array.tensor.grouped-mat-mul", "frog.core.tensor.grouped-mat-mul.v1", groupedMatMulPorts},
    {Kind::logCumSumExp, "array.tensor.log-cum-sum-exp", "frog.core.tensor.log-cum-sum-exp.v1", logCumSumExpPorts},
    {Kind::compress, "array.tensor.compress", "frog.core.tensor.compress.v1", compressPorts},
    {Kind::nonzero, "array.tensor.nonzero", "frog.core.tensor.nonzero.v1", nonzeroPorts},
    {Kind::oneHot, "array.tensor.one-hot", "frog.core.tensor.one-hot.v1", oneHotPorts},
    {Kind::range, "array.tensor.range", "frog.core.tensor.range.v1", rangePorts},
    {Kind::unique, "array.tensor.unique", "frog.core.tensor.unique.v1", uniquePorts},
    {Kind::dropout, "array.tensor.dropout", "frog.core.tensor.dropout.v1", dropoutPorts},
    {Kind::causalConvWithState, "array.tensor.causal-conv-with-state", "frog.core.tensor.causal-conv-with-state.v1", causalConvWithStatePorts},
    {Kind::linearAttention, "array.tensor.linear-attention", "frog.core.tensor.linear-attention.v1", linearAttentionPorts},
    {Kind::rnn, "array.tensor.rnn", "frog.core.tensor.rnn.v1", rnnPorts},
    {Kind::gru, "array.tensor.gru", "frog.core.tensor.gru.v1", gruPorts},
    {Kind::lstm, "array.tensor.lstm", "frog.core.tensor.lstm.v1", lstmPorts},
    {Kind::randomUniform, "array.tensor.random-uniform", "frog.core.tensor.random-uniform.v1", randomUniformPorts},
    {Kind::randomNormal, "array.tensor.random-normal", "frog.core.tensor.random-normal.v1", randomNormalPorts},
    {Kind::randomUniformLike, "array.tensor.random-uniform-like", "frog.core.tensor.random-uniform-like.v1", randomUniformLikePorts},
    {Kind::randomNormalLike, "array.tensor.random-normal-like", "frog.core.tensor.random-normal-like.v1", randomNormalLikePorts},
    {Kind::bernoulli, "array.tensor.bernoulli", "frog.core.tensor.bernoulli.v1", bernoulliPorts},
    {Kind::multinomial, "array.tensor.multinomial", "frog.core.tensor.multinomial.v1", multinomialPorts},
    {Kind::nonMaxSuppression, "array.tensor.non-max-suppression", "frog.core.tensor.non-max-suppression.v1", nonMaxSuppressionPorts},
    {Kind::deformConv, "array.tensor.deform-conv", "frog.core.tensor.deform-conv.v1", deformConvPorts},
    {Kind::tfIdfVectorizer, "array.tensor.tf-idf-vectorizer", "frog.core.tensor.tf-idf-vectorizer.v1", tfIdfVectorizerPorts},
    {Kind::mlLabelEncoder, "array.tensor.ml-label-encoder", "frog.core.tensor.ml-label-encoder.v1", mlLabelEncoderPorts},
    {Kind::mlCategoryMapper, "array.tensor.ml-category-mapper", "frog.core.tensor.ml-category-mapper.v1", mlCategoryMapperPorts},
    {Kind::mlOneHotEncoder, "array.tensor.ml-one-hot-encoder", "frog.core.tensor.ml-one-hot-encoder.v1", mlOneHotEncoderPorts},
    {Kind::mlLinearRegressor, "array.tensor.ml-linear-regressor", "frog.core.tensor.ml-linear-regressor.v1", mlLinearRegressorPorts},
    {Kind::mlLinearClassifier, "array.tensor.ml-linear-classifier", "frog.core.tensor.ml-linear-classifier.v1", mlLinearClassifierPorts},
    {Kind::mlFeatureVectorizer, "array.tensor.ml-feature-vectorizer", "frog.core.tensor.ml-feature-vectorizer.v1", mlFeatureVectorizerPorts},
    {Kind::mlTreeEnsemble, "array.tensor.ml-tree-ensemble", "frog.core.tensor.ml-tree-ensemble.v1", mlTreePorts},
    {Kind::mlTreeEnsembleRegressor, "array.tensor.ml-tree-ensemble-regressor", "frog.core.tensor.ml-tree-ensemble-regressor.v1", mlTreePorts},
    {Kind::mlTreeEnsembleClassifier, "array.tensor.ml-tree-ensemble-classifier", "frog.core.tensor.ml-tree-ensemble-classifier.v1", mlTreeClassifierPorts},
    {Kind::mlSVMRegressor, "array.tensor.ml-svm-regressor", "frog.core.tensor.ml-svm-regressor.v1", mlSvmPorts},
    {Kind::mlSVMClassifier, "array.tensor.ml-svm-classifier", "frog.core.tensor.ml-svm-classifier.v1", mlSvmClassifierPorts},
    {Kind::trainingAdagrad, "array.tensor.training-adagrad", "frog.core.tensor.training-adagrad.v1", trainingAdagradPorts},
    {Kind::trainingAdam, "array.tensor.training-adam", "frog.core.tensor.training-adam.v1", trainingAdamPorts},
    {Kind::trainingMomentum, "array.tensor.training-momentum", "frog.core.tensor.training-momentum.v1", trainingMomentumPorts},
    {Kind::mlBinarizer, "array.tensor.ml-binarizer", "frog.core.tensor.ml-binarizer.v1", mlBinarizerPorts},
    {Kind::mlNormalizer, "array.tensor.ml-normalizer", "frog.core.tensor.ml-normalizer.v1", mlNormalizerPorts},
    {Kind::mlScaler, "array.tensor.ml-scaler", "frog.core.tensor.ml-scaler.v1", mlScalerPorts},
    {Kind::mlImputer, "array.tensor.ml-imputer", "frog.core.tensor.ml-imputer.v1", mlImputerPorts},
    {Kind::mlArrayFeatureExtractor, "array.tensor.ml-array-feature-extractor", "frog.core.tensor.ml-array-feature-extractor.v1", mlArrayFeatureExtractorPorts}
};

inline const Spec *find(std::string_view catalog) {
    for (const auto &spec : specs) if (spec.catalog == catalog) return &spec;
    return nullptr;
}

inline bool supportedDense(std::string_view type) {
    const auto *format = numeric::find(type);
    return type == "string" || (format && (format->width >= 8 || type == "bool") &&
            (!format->real() || format->width >= 16));
}

inline unsigned bitCastWidth(std::string_view type) {
    if (type == "c32") return 64;
    if (type == "c64") return 128;
    const auto *format = numeric::find(type);
    return format ? onnx_bitcast::physicalWidth(*format) : 0;
}

inline bool floatingOutput(std::string_view type) {
    return type == "f16" || type == "bf16" || type == "f32" || type == "f64";
}

inline bool randomFloat(std::string_view type) {
    return floatingOutput(type);
}

inline bool randomResultType(Kind kind, std::string_view type) {
    if (kind == Kind::multinomial) return type == "i32" || type == "i64";
    if (kind == Kind::bernoulli) return type != "string" && supportedDense(type);
    return randomFloat(type);
}

inline bool isTreeEnsemble(Kind kind) {
    return kind == Kind::mlTreeEnsemble || kind == Kind::mlTreeEnsembleRegressor || kind == Kind::mlTreeEnsembleClassifier;
}

inline bool isSvm(Kind kind) {
    return kind == Kind::mlSVMRegressor || kind == Kind::mlSVMClassifier;
}

// SPDX-License-Identifier: Apache-2.0
inline bool optimizerReal(std::string_view leaf) {
    return leaf == "f32" || leaf == "f64";
}

inline bool isOptimizer(Kind kind) {
    return kind == Kind::trainingAdagrad || kind == Kind::trainingAdam || kind == Kind::trainingMomentum;
}

inline std::optional<Operand> optimizerOutput(Kind kind, const Types &args, std::string_view output) {
    const auto &data = args.at("data");
    const auto gradientRank = (std::max)(data.rank, args.at("gradient").rank);
    auto rank = gradientRank;
    if (kind != Kind::trainingAdagrad) {
        const auto &momentum = args.at("momentum");
        const auto momentumRank = (std::max)(gradientRank, momentum.rank);
        if (output == "next_momentum") return Operand{momentum.leaf, momentumRank};
        rank = (std::max)(rank, momentumRank);
    }
    if (kind != Kind::trainingMomentum) {
        const auto &accumulator = args.at("accumulator");
        const auto accumulatorRank = (std::max)(gradientRank, accumulator.rank);
        if (output == "next_accumulator") return Operand{accumulator.leaf, accumulatorRank};
        rank = (std::max)(rank, accumulatorRank);
    }
    if (output == "result") return Operand{data.leaf, rank};
    return {};
}

inline bool hasIndependentResults(Kind kind) {
    if (isOptimizer(kind)) return true;
    return isRecurrent(kind) || kind == Kind::mlLinearClassifier || kind == Kind::mlTreeEnsembleClassifier ||
           kind == Kind::mlSVMClassifier;
}

inline bool isMlTensor(Kind kind) {
    switch (kind) {
    case Kind::mlLabelEncoder:
    case Kind::mlCategoryMapper:
    case Kind::mlOneHotEncoder:
    case Kind::mlLinearRegressor:
    case Kind::mlLinearClassifier:
    case Kind::mlFeatureVectorizer:
    case Kind::mlTreeEnsemble:
    case Kind::mlTreeEnsembleRegressor:
    case Kind::mlTreeEnsembleClassifier:
    case Kind::mlSVMRegressor:
    case Kind::mlSVMClassifier:
    case Kind::mlBinarizer:
    case Kind::mlNormalizer:
    case Kind::mlScaler:
    case Kind::mlImputer:
    case Kind::mlArrayFeatureExtractor:
        return true;
    default: return false;
    }
}

inline bool accepts(Kind kind, std::string_view id, const Operand &operand) {
    if (isOptimizer(kind)) return optimizerReal(operand.leaf) &&
        (id == "rate" ? operand.rank == 0 : operand.rank <= 16);
    if (operand.rank > 16) return false;
    const auto &type = operand.leaf;
    if (kind == Kind::nonMaxSuppression) {
        if (id == "max_output_boxes_per_class") return operand.rank <= 1 && type == "i64";
        if (id == "iou_threshold" || id == "score_threshold") return operand.rank <= 1 && type == "f32";
        return false;
    }
    if (isMlTensor(kind)) {
        const bool numeric = type == "f32" || type == "f64" || type == "i32" || type == "i64";
        const bool category = type == "string" || type == "i64";
        const bool label = category || numeric || type == "i16";
        if (kind == Kind::mlLabelEncoder || kind == Kind::mlCategoryMapper) {
            const bool isLabel = kind == Kind::mlLabelEncoder;
            if (!(isLabel ? label : category)) return false;
            if (id == "data") return isLabel || (operand.rank >= 1 && operand.rank <= 2);
            return (id == "keys" || id == "values") ? operand.rank == 1 :
                   id == "fallback" && operand.rank == 0;
        }
        if (kind == Kind::mlOneHotEncoder)
            return id == "categories" ? operand.rank == 1 && category :
                   id == "data" && operand.rank < 16 && (numeric || type == "string");
        if (kind == Kind::mlLinearRegressor || kind == Kind::mlLinearClassifier) {
            if (id == "class_labels") return operand.rank == 1 && category;
            return id == "data" && operand.rank >= 1 && operand.rank <= 2 && numeric;
        }
        if (isSvm(kind)) {
            if (id == "class_labels") return kind == Kind::mlSVMClassifier && operand.rank == 1 && category;
            return id == "data" && (operand.rank == 1 || operand.rank == 2) && numeric;
        }
        if (isTreeEnsemble(kind)) {
            if (id == "class_labels") return kind == Kind::mlTreeEnsembleClassifier && operand.rank == 1 && category;
            const bool validLeaf = kind == Kind::mlTreeEnsemble ? type == "f16" || type == "f32" || type == "f64" : numeric;
            return id == "data" && operand.rank == 2 && validLeaf;
        }
        if (kind == Kind::mlFeatureVectorizer)
            return featureInputIndex(id).has_value() && operand.rank >= 1 && operand.rank <= 2 && numeric;
        if (kind == Kind::mlArrayFeatureExtractor)
            return id == "indices" ? type == "i64" : id == "data" && operand.rank != 0 && (numeric || type == "string");
        if (kind == Kind::mlNormalizer || kind == Kind::mlImputer)
            return id == "data" && operand.rank >= 1 && operand.rank <= 2 && numeric;
        return id == "data" && numeric;
    }
    if (kind == Kind::tfIdfVectorizer)
        return id == "data" && operand.rank <= 2 && (type == "string" || type == "i32" || type == "i64");
    if (kind == Kind::deformConv)
        return randomFloat(type) && (id == "bias" ? operand.rank == 1 : operand.rank >= 3);
    if (isRandom(kind)) {
        if (id == "prototype") return !operand.rank && randomResultType(kind, type);
        if (id != "data") return false;
        if (isRandomLike(kind)) return type == "string" || type == "c32" || type == "c64" || numeric::find(type);
        return (kind != Kind::multinomial || operand.rank == 2) && randomFloat(type);
    }
    if (isRecurrent(kind))
        return operand.rank == (id == "bias" || id == "peepholes" ? 2 : 3) &&
               (type == "f16" || type == "bf16" || type == "f32" || type == "f64");
    if (kind == Kind::linearAttention)
        return operand.rank == (id == "past_state" ? 4 : 3) && (type == "f16" || type == "bf16" || type == "f32");
    if (kind == Kind::causalConvWithState)
        return operand.rank == (id == "bias" ? 1 : 3) && (type == "f16" || type == "bf16" || type == "f32");
    if (kind == Kind::dropout) {
        const auto *format = numeric::find(type);
        return (id == "data" || !operand.rank) && format && format->real() &&
            (format->width >= 16 || type == "f8e4m3fn" || type == "f8e4m3fnuz" ||
             type == "f8e5m2" || type == "f8e5m2fnuz");
    }
    if (kind == Kind::geGlu)
        return (id == "data" || id == "other") && floatingOutput(type);
    if (kind == Kind::logCumSumExp)
        return id == "data" && operand.rank > 0 && floatingOutput(type);
    if (kind == Kind::groupedMatMul) {
        if (id == "group_indices") return operand.rank == 2 && (type == "i32" || type == "i64");
        return (id == "data" || id == "weights" || id == "bias") && floatingOutput(type) &&
            operand.rank == (id == "weights" ? 3 : 2);
    }
    if (kind == Kind::dequantizePacked)
        return id == "data" ? operand.rank == 1 && type == "u8" :
            id == "prototype" && !operand.rank && floatingOutput(type);
    if (kind == Kind::pack || kind == Kind::unpack) {
        const bool word = type == "u8" || type == "u32";
        if (id == "data") return operand.rank && (kind == Kind::pack ? type == "u8" : word);
        return id == "prototype" && kind == Kind::pack && !operand.rank && word;
    }
    if (kind == Kind::bitCast)
        return (id == "data" || !operand.rank) && bitCastWidth(type) != 0;
    if (kind == Kind::range)
        return !operand.rank && (type == "i16" || type == "i32" || type == "i64" ||
               type == "f16" || type == "bf16" || type == "f32" || type == "f64");
    const bool complex = type == "c32" || type == "c64";
    if (kind == Kind::oneHot) {
        if (id == "values") return operand.rank == 1 && (supportedDense(type) || complex);
        return (id == "indices" ? operand.rank < 16 : operand.rank <= 1) &&
            type != "string" && type != "bool" && type != "bf16" && supportedDense(type);
    }
    return supportedDense(type) || (complex && id == "data" &&
           (kind == Kind::compress || kind == Kind::nonzero || kind == Kind::unique));
}

inline bool completeInputs(const Spec &spec, const Types &args) {
    for (const auto &port : spec.ports) {
        if (port.output) continue;
        const auto actual = args.find(port.id);
        if (actual == args.end()) {
            if (port.required) return false;
        } else if (port.type == "T:any" && !accepts(spec.kind, port.id, actual->second)) return false;
    }
    return true;
}

inline std::optional<Operand> infer(const Spec &spec, const Types &args, std::string_view output = "result", std::optional<unsigned> declaredRank = {}) {
    if (!completeInputs(spec,args)) return {};
    if (spec.kind == Kind::geGlu || spec.kind == Kind::logCumSumExp || spec.kind == Kind::groupedMatMul) {
        if (output != "result") return {};
        const auto &data = args.at("data");
        if (spec.kind == Kind::geGlu && data != args.at("other")) return {};
        if (spec.kind == Kind::groupedMatMul) {
            const auto bias = args.find("bias");
            if (data.leaf != args.at("weights").leaf || (bias != args.end() && data.leaf != bias->second.leaf)) return {};
            return Operand{data.leaf, 3};
        }
        return data;
    }
    if (spec.kind == Kind::dequantizePacked) {
        if (output != "result" || !declaredRank || *declaredRank == 0 || *declaredRank > 16) return {};
        const auto prototype = args.find("prototype");
        return Operand{prototype == args.end() ? "f32" : prototype->second.leaf, *declaredRank};
    }
    if (isOptimizer(spec.kind)) return optimizerOutput(spec.kind, args, output);
    if (spec.kind == Kind::nonMaxSuppression)
        return output == "result" ? std::optional{Operand{"i64", 2}} : std::nullopt;
    if (spec.kind == Kind::mlLinearRegressor || spec.kind == Kind::mlLinearClassifier) {
        if (output == "result") return Operand{"f32", 2};
        if (output == "labels" && spec.kind == Kind::mlLinearClassifier)
            return Operand{args.at("class_labels").leaf, 1};
        return {};
    }
    if (isSvm(spec.kind)) {
        if (output == "result") return Operand{"f32", 2};
        if (output == "labels" && spec.kind == Kind::mlSVMClassifier) return Operand{args.at("class_labels").leaf, 1};
        return {};
    }
    if (isTreeEnsemble(spec.kind)) {
        if (output == "result")
            return Operand{spec.kind == Kind::mlTreeEnsemble ? args.at("data").leaf : "f32", 2};
        if (output == "labels" && spec.kind == Kind::mlTreeEnsembleClassifier)
            return Operand{args.at("class_labels").leaf, 1};
        return {};
    }
    if (isMlTensor(spec.kind)) {
        if (output != "result") return {};
        const auto &data = args.at("data");
        if (spec.kind == Kind::mlFeatureVectorizer) {
            if (args.at("widths") != Operand{"i64", 1}) return {};
            const auto count = args.size() - 1;
            if (count > maximumFeatureInputs) return {};
            for (unsigned index = 0; index < count; ++index) {
                const auto slot = args.find(featureInputId(index));
                if (slot == args.end() || slot->second.leaf != data.leaf ||
                    !accepts(spec.kind, slot->first, slot->second)) return {};
            }
            return Operand{"f32", 2};
        }
        if (spec.kind == Kind::mlLabelEncoder || spec.kind == Kind::mlCategoryMapper) {
            const auto &keys = args.at("keys").leaf;
            const auto &values = args.at("values").leaf;
            const auto fallback = args.find("fallback");
            if (data.leaf != keys || (fallback != args.end() && fallback->second.leaf != values) ||
                (spec.kind == Kind::mlCategoryMapper && keys == values)) return {};
            return Operand{values, data.rank};
        }
        if (spec.kind == Kind::mlOneHotEncoder) {
            if (args.at("categories").leaf != (data.leaf == "string" ? "string" : "i64")) return {};
            return Operand{"f32", data.rank + 1};
        }
        if (spec.kind == Kind::mlImputer) {
            const bool floating = data.leaf == "f32" || data.leaf == "f64";
            if (!args.contains(floating ? "imputed_value_floats" : "imputed_value_int64s") ||
                 args.contains(floating ? "imputed_value_int64s" : "imputed_value_floats") ||
                 args.contains(floating ? "replaced_value_int64" : "replaced_value_float")) return {};
        }
        if (spec.kind == Kind::mlArrayFeatureExtractor)
            return Operand{data.leaf, (std::max)(2u, data.rank)};
        if (spec.kind == Kind::mlNormalizer || spec.kind == Kind::mlScaler)
            return Operand{"f32", data.rank};
        return data;
    }
    if (spec.kind == Kind::tfIdfVectorizer) {
        if (output != "result") return {};
        const auto &data = args.at("data");
        const bool strings = args.contains("pool_strings");
        const bool integers = args.contains("pool_int64s");
        if (strings != (data.leaf == "string") || integers == strings) return {};
        return Operand{"f32", (std::max)(1u, data.rank)};
    }
    if (spec.kind == Kind::deformConv) {
        if (output != "result") return {};
        const auto &data = args.at("data");
        for (const auto *id : {"weight", "offset", "mask"}) {
            const auto operand = args.find(id);
            if (operand != args.end() && operand->second != data) return {};
        }
        const auto bias = args.find("bias");
        if (bias != args.end() && bias->second.leaf != data.leaf) return {};
        return data;
    }
    if (isRandom(spec.kind)) {
        if (output != "result") return {};
        const auto prototype = args.find("prototype");
        if (hasExplicitRandomShape(spec.kind)) {
            if (!declaredRank || *declaredRank > 16) return {};
            return Operand{prototype == args.end() ? "f32" : prototype->second.leaf, *declaredRank};
        }
        const auto &data = args.at("data");
        if (spec.kind == Kind::multinomial)
            return Operand{prototype == args.end() ? "i32" : prototype->second.leaf, 2};
        const auto &leaf = prototype == args.end() ? data.leaf : prototype->second.leaf;
        if (!randomResultType(spec.kind, leaf)) return {};
        return Operand{leaf, data.rank};
    }
    if (isRecurrent(spec.kind)) {
        const auto *port = spec.find(output);
        if (!port || !port->output) return {};
        const auto &data = args.at("data");
        for (const auto &input : spec.ports) {
            if (input.output || input.type != "T:any") continue;
            const auto actual = args.find(input.id);
            if (actual != args.end() && actual->second.leaf != data.leaf) return {};
        }
        return Operand{data.leaf, output == "result" ? 4U : 3U};
    }
    if (spec.kind == Kind::linearAttention) {
        const auto &query = args.at("query");
        for (const auto *id : {"key", "value", "decay", "beta"}) {
            const auto input = args.find(id);
            if (input != args.end() && input->second.leaf != query.leaf) return {};
        }
        if (output == "result") return query;
        if (output == "present_state" || output == "states") {
            const auto past = args.find("past_state");
            return Operand{past == args.end() ? query.leaf : past->second.leaf,
                           output == "states" ? 5U : 4U};
        }
        return {};
    }
    if (spec.kind == Kind::causalConvWithState) {
        const auto &data = args.at("data");
        for (const auto *id : {"weight", "bias", "past_state"}) {
            const auto input = args.find(id);
            if (input != args.end() && input->second.leaf != data.leaf) return {};
        }
        if (output == "result" || output == "present_state") return data;
        return {};
    }
    if (spec.kind == Kind::dropout) {
        const auto &data = args.at("data");
        if (output == "mask") return Operand{"bool", data.rank};
        if (output == "result" || output == "legacy_mask") return data;
        return {};
    }
    if (spec.kind == Kind::oneHot)
        return Operand{args.find("values")->second.leaf, args.find("indices")->second.rank + 1};
    if (spec.kind == Kind::range) {
        const auto &start = args.find("start")->second;
        if (start != args.find("limit")->second || start != args.find("delta")->second) return {};
        return Operand{start.leaf, 1};
    }
    const auto &data = args.find("data")->second;
    if (spec.kind == Kind::nonzero) return Operand{"i64", 2};
    if (spec.kind == Kind::pack || spec.kind == Kind::unpack) {
        const auto prototype = args.find("prototype");
        return Operand{prototype == args.end() ? "u8" : prototype->second.leaf, data.rank};
    }
    if (spec.kind == Kind::bitCast) {
        const auto &target = args.find("prototype")->second.leaf;
        if (bitCastWidth(data.leaf) != bitCastWidth(target)) return {};
        return Operand{target, data.rank};
    }
    if (args.contains("axis") && !data.rank) return {};
    return Operand{data.leaf, args.contains("axis") ? data.rank : 1};
}

} // namespace frog::semantics::onnx_selection
