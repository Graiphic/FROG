#pragma once

#include <array>
#include <string>
#include <string_view>

namespace frog::semantics::onnx_ml_map {

inline constexpr std::string_view castId = "frog.collection.onnx.cast_map";
inline constexpr std::string_view dictId = "frog.collection.onnx.dict_vectorizer";
inline constexpr std::string_view zipId = "frog.collection.onnx.zip_map";
inline constexpr std::array operations{castId, dictId, zipId};

inline std::string_view operationId(std::string_view id) {
    if (id.starts_with("frog.studio.")) id.remove_prefix(12);
    for (const auto operation : operations) {
        if (id == operation || id == operation.substr(5)) return operation;
    }
    return {};
}

inline bool supportedRank(std::size_t rank) {
    return rank == 1 || rank == 2;
}

inline bool castMapType(std::string_view key, std::string_view leaf) {
    return key == "i64" && (leaf == "f32" || leaf == "string");
}

inline bool castTargetType(std::string_view leaf) {
    return leaf == "f32" || leaf == "i64" || leaf == "string";
}

inline bool dictMapType(std::string_view key, std::string_view leaf) {
    if (key == "i64") return leaf == "f32" || leaf == "f64" || leaf == "string";
    return key == "string" && (leaf == "f32" || leaf == "f64" || leaf == "i64");
}

inline bool mapKeyType(std::string_view key) {
    return key == "i64" || key == "string";
}

struct Type {
    std::string canonical;
    std::string leaf;
    std::size_t rank = 0;
    bool operator==(const Type &) const = default;
};

inline bool vectorType(const Type &type, std::string_view leaf, std::size_t rank) {
    return type.canonical.starts_with("array<") && type.rank == rank && type.leaf == leaf;
}

inline bool castSignature(const Type &data, const Type &prototype, const Type &width, const Type &result) {
    return (data.canonical == "map<i64,f32>" || data.canonical == "map<i64,string>") &&
        width.canonical == "i64" && result == prototype && supportedRank(prototype.rank) &&
        vectorType(prototype, prototype.leaf, prototype.rank) && castTargetType(prototype.leaf);
}

inline bool dictSignature(const Type &data, const Type &vocabulary, const Type &prototype, const Type &result) {
    return dictMapType(vocabulary.leaf, prototype.leaf) &&
        data.canonical == "map<" + vocabulary.leaf + "," + prototype.leaf + ">" &&
        vectorType(vocabulary, vocabulary.leaf, 1) &&
        result == prototype && supportedRank(prototype.rank) &&
        vectorType(prototype, prototype.leaf, prototype.rank);
}

inline bool zipSignature(const Type &data, const Type &labels, const Type &result) {
    return supportedRank(data.rank) && vectorType(data, "f32", data.rank) &&
        vectorType(labels, labels.leaf, 1) && mapKeyType(labels.leaf) &&
        vectorType(result, "map<" + labels.leaf + ",f32>", 1);
}
}
