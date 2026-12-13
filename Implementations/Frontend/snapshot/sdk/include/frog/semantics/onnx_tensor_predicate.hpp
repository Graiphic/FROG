// SPDX-License-Identifier: Apache-2.0
#pragma once
#include <string_view>

namespace frog::semantics::onnx_predicate {
enum class Kind { Equal, Greater, Less, GreaterOrEqual, LessOrEqual, Where, BitShift, BitwiseAnd, BitwiseOr, BitwiseXor, BitwiseNot, Mod, IsNaN, IsInf, And, Or, Xor, Not, Identity };
struct Spec {
    Kind kind;
    std::string_view catalog, types;
    unsigned operands;
    bool booleanResult;
    bool accepts(std::string_view type) const noexcept {
        if (type.empty()) return false;
        auto list=types.substr(1);
        while (!list.empty()) {
            const auto bar=list.find('|');
            if (list.substr(0,bar)==type) return true;
            list.remove_prefix(bar+1);
        }
        return false;
    }
    bool operand(std::string_view id) const noexcept {
        return id=="data" || (operands>=2 && id=="other") || (kind==Kind::Where && id=="condition");
    }
    std::string_view setting(std::string_view id) const noexcept {
        if (kind==Kind::BitShift && id=="direction") return "string";
        if ((kind==Kind::IsInf && (id=="detect_negative" || id=="detect_positive")) ||
            (kind==Kind::Mod && id=="fmod")) return "bool";
        return {};
    }
};
inline constexpr Spec operations[]{
    {Kind::Equal, "array.tensor.equal", "|f32|u8|i8|u16|i16|i32|i64|string|bool|f16|f64|u32|u64|bf16|", 2, true},
    {Kind::Greater, "array.tensor.greater", "|f32|u8|i8|u16|i16|i32|i64|f16|f64|u32|u64|bf16|", 2, true},
    {Kind::Less, "array.tensor.less", "|f32|u8|i8|u16|i16|i32|i64|f16|f64|u32|u64|bf16|", 2, true},
    {Kind::GreaterOrEqual, "array.tensor.greater-or-equal", "|f32|u8|i8|u16|i16|i32|i64|f16|f64|u32|u64|bf16|", 2, true},
    {Kind::LessOrEqual, "array.tensor.less-or-equal", "|f32|u8|i8|u16|i16|i32|i64|f16|f64|u32|u64|bf16|", 2, true},
    {Kind::Where, "array.tensor.where", "|f32|u8|i8|u16|i16|i32|i64|string|bool|f16|f64|u32|u64|bf16|c32|c64|", 3, false},
    {Kind::BitShift, "array.tensor.bit-shift", "|u8|i8|u16|i16|i32|i64|u32|u64|", 2, false},
    {Kind::And, "array.tensor.logical-and", "|bool|", 2, true},
    {Kind::Or, "array.tensor.logical-or", "|bool|", 2, true},
    {Kind::Xor, "array.tensor.logical-xor", "|bool|", 2, true},
    {Kind::Not, "array.tensor.logical-not", "|bool|", 1, true},
    {Kind::Identity, "array.tensor.identity", "|bool|string|c32|c64|f32|f64|i8|i16|i32|i64|u8|u16|u32|u64|f16|bf16|f8e4m3fn|f8e4m3fnuz|f8e5m2|f8e5m2fnuz|f8e8m0|f4e2m1|i2|u2|i4|u4|", 1, false},
    {Kind::BitwiseAnd, "array.tensor.bitwise-and", "|u8|i8|u16|i16|i32|i64|u32|u64|", 2, false},
    {Kind::BitwiseOr, "array.tensor.bitwise-or", "|u8|i8|u16|i16|i32|i64|u32|u64|", 2, false},
    {Kind::BitwiseXor, "array.tensor.bitwise-xor", "|u8|i8|u16|i16|i32|i64|u32|u64|", 2, false},
    {Kind::BitwiseNot, "array.tensor.bitwise-not", "|u8|i8|u16|i16|i32|i64|u32|u64|", 1, false},
    {Kind::Mod, "array.tensor.mod", "|f32|u8|i8|u16|i16|i32|i64|f16|f64|u32|u64|bf16|", 2, false},
    {Kind::IsNaN, "array.tensor.is-nan", "|f32|f16|f64|bf16|f8e4m3fn|f8e4m3fnuz|f8e5m2|f8e5m2fnuz|", 1, true},
    {Kind::IsInf, "array.tensor.is-inf", "|f32|f16|f64|bf16|f8e4m3fn|f8e4m3fnuz|f8e5m2|f8e5m2fnuz|", 1, true},
};
inline constexpr const Spec* find(std::string_view name) noexcept {
    for (const auto& spec:operations) if (spec.catalog==name) return &spec;
    return nullptr;
}
}
