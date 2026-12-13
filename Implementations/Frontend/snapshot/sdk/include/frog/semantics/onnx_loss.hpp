// SPDX-License-Identifier: Apache-2.0
#pragma once
#include <string_view>

namespace frog::semantics::onnx_loss {
enum class Kind { SoftmaxCrossEntropyLoss, NegativeLogLikelihoodLoss };
struct Spec {
    Kind kind;
    std::string_view catalog;
    constexpr bool operand(std::string_view id) const {
        return id=="data" || id=="targets" || id=="weights";
    }
    constexpr bool required(std::string_view id) const {return id=="data" || id=="targets";}
    constexpr bool result(std::string_view id) const {
        return id=="result" || (kind==Kind::SoftmaxCrossEntropyLoss && id=="log_prob");
    }
    constexpr std::string_view setting(std::string_view id) const {
        if(id=="ignore_index") return "i64";
        if(id=="reduction") return "string";
        return {};
    }
    constexpr bool valid(std::string_view id, std::string_view sourceLeaf, unsigned sourceRank,
                         std::string_view leaf, unsigned rank) const {
        if (sourceRank < 2 || sourceRank > 16 ||
            (sourceLeaf != "f16" && sourceLeaf != "bf16" && sourceLeaf != "f32" && sourceLeaf != "f64"))
            return false;
        if (id == "targets") return (leaf == "i64" || leaf == "i32") && rank + 1 == sourceRank;
        if (leaf != sourceLeaf) return false;
        if(id=="result") return rank==0 || rank+1==sourceRank;
        if(id=="weights") return rank==1;
        return (id=="data" || (result(id) && id=="log_prob")) && rank==sourceRank;
    }
};
inline constexpr Spec operations[]{
    {Kind::SoftmaxCrossEntropyLoss,"array.tensor.softmax-cross-entropy-loss"},
    {Kind::NegativeLogLikelihoodLoss,"array.tensor.negative-log-likelihood-loss"},
};
inline constexpr const Spec* find(std::string_view catalog) {
    for(const auto& item:operations) if(item.catalog==catalog) return &item;
    return nullptr;
}
}
