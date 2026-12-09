// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "frog/semantics/onnx_numeric_cast.hpp"
#include <algorithm>
#include <map>
#include <optional>
#include <span>
#include <string>
#include <string_view>

namespace frog::semantics::onnx_quantization {
enum class Kind { QuantizeLinear, DequantizeLinear, DynamicQuantizeLinear, MatMulInteger, ConvInteger, QLinearMatMul, QLinearConv };
struct Port { std::string_view id, type; bool required, output; };
struct Operand {
    std::string leaf;
    unsigned rank{};
    bool operator==(const Operand &) const = default;
};
using Types=std::map<std::string,Operand,std::less<>>;
inline bool productCell(numeric_cast::Type type, bool allowFloat8) {
    using numeric_cast::Type;
    if (type==Type::i8 || type==Type::u8) return true;
    if (!allowFloat8) return false;
    return type==Type::e4m3fn || type==Type::e4m3fnuz || type==Type::e5m2 || type==Type::e5m2fnuz;
}
inline bool productCell(std::string_view leaf, bool allowFloat8) {
    const auto *format=numeric_cast::find(leaf);
    return format && productCell(format->type,allowFloat8);
}
inline bool fp(std::string_view t) { return t=="f32" || t=="f16" || t=="bf16"; }
inline bool quant(std::string_view t) {
    auto f=numeric_cast::find(t);
    return f && (f->real() ? f->width<16 && t!="f8e8m0" : f->width<=16 && t!="bool");
}
struct Spec {
    Kind kind;
    std::string_view catalog;
    std::span<const Port> ports;
    const Port *find(std::string_view name) const {
        for(auto &p:ports) if(p.id==name) return &p;
        return nullptr;
    }
    bool linear() const { return kind==Kind::QuantizeLinear || kind==Kind::DequantizeLinear; }
    bool conv() const { return kind==Kind::ConvInteger || kind==Kind::QLinearConv; }
    std::optional<Operand> infer(std::string_view output,const Types &inputs) const {
        const auto *out=find(output);
        if (!out || !out->output) return {};
        for(auto &p:ports) if(!p.output && p.required && !inputs.contains(p.id)) return {};
        for(const auto &[id,v]:inputs) if(v.leaf.empty() || v.rank>16) return {};
        const auto &x=inputs.at("data");
        if(kind==Kind::DynamicQuantizeLinear) {
            if(x.leaf!="f32") return {};
            if(output=="result") return Operand{"u8",x.rank};
            return Operand{output=="scale_out"?"f32":"u8",0};
        }
        if(linear()) {
            const bool dequant=kind==Kind::DequantizeLinear;
            const auto &scale=inputs.at("scale");
            if(!(fp(scale.leaf) || scale.leaf=="f8e8m0" || (!dequant && scale.leaf=="i32"))) return {};
            if(!(dequant?quant(x.leaf)||x.leaf=="i32":fp(x.leaf)||x.leaf=="i32")) return {};
            std::string leaf=dequant?scale.leaf:"u8";
            auto z=inputs.find("zero_point");
            if(z!=inputs.end()) {
                if(z->second.rank!=scale.rank && (z->second.rank>1 || scale.rank>1)) return {};
                if(dequant && z->second.leaf!=x.leaf) return {};
                if(!dequant) leaf=z->second.leaf;
            }
            if(auto proto=inputs.find("prototype");proto!=inputs.end()) {
                if(proto->second.rank || (!dequant && z!=inputs.end() && z->second.leaf!=proto->second.leaf)) return {};
                leaf=proto->second.leaf;
            }
            if(dequant ? !fp(leaf) : !quant(leaf)) return {};
            return Operand{leaf,x.rank};
        }
        const auto &w=inputs.at("weights");
        const bool allowFloat8=kind==Kind::QLinearMatMul;
        if(!productCell(x.leaf,allowFloat8) || !productCell(w.leaf,allowFloat8) || !x.rank || !w.rank ||
           (conv() && (x.rank<3 || x.rank!=w.rank))) return {};
        if(inputs.contains("a_zero") && inputs.at("a_zero").leaf!=x.leaf) return {};
        if(inputs.contains("b_zero") && inputs.at("b_zero").leaf!=w.leaf) return {};
        if(inputs.contains("bias") && inputs.at("bias")!=Operand{"i32",1}) return {};
        std::string leaf="i32";
        if(inputs.contains("a_scale")) {
            const auto &scale=inputs.at("a_scale").leaf;
            if((conv()?scale!="f32":!fp(scale)) || scale!=inputs.at("b_scale").leaf ||
               scale!=inputs.at("y_scale").leaf || !productCell(inputs.at("y_zero").leaf,allowFloat8)) return {};
            leaf=inputs.at("y_zero").leaf;
        }
        const auto rank=conv()?x.rank:(std::max)({2u,x.rank,w.rank})-(x.rank==1)-(w.rank==1);
        return Operand{leaf,rank};
    }
};
inline constexpr Port QuantizeLinearPorts[]{{"data","T:any",true,false},{"scale","T:any",true,false},{"zero_point","T:any",false,false},{"prototype","T:any",false,false},{"axis","i64",false,false},{"block_size","i64",false,false},{"precision","i64",false,false},{"saturate","bool",false,false},{"result","T:any",true,true}};
inline constexpr Port DequantizeLinearPorts[]{{"data","T:any",true,false},{"scale","T:any",true,false},{"zero_point","T:any",false,false},{"prototype","T:any",false,false},{"axis","i64",false,false},{"block_size","i64",false,false},{"result","T:any",true,true}};
inline constexpr Port DynamicQuantizeLinearPorts[]{{"data","T:any",true,false},{"result","T:any",true,true},{"scale_out","T:any",false,true},{"zero_out","T:any",false,true}};
inline constexpr Port MatMulIntegerPorts[]{{"data","T:any",true,false},{"weights","T:any",true,false},{"a_zero","T:any",false,false},{"b_zero","T:any",false,false},{"result","T:any",true,true}};
inline constexpr Port ConvIntegerPorts[]{{"data","T:any",true,false},{"weights","T:any",true,false},{"a_zero","T:any",false,false},{"b_zero","T:any",false,false},{"padding_mode","i64",false,false},{"group","i64",false,false},{"strides","array<i64>",false,false},{"dilations","array<i64>",false,false},{"kernel_shape","array<i64>",false,false},{"pads","array<i64>",false,false},{"result","T:any",true,true}};
inline constexpr Port QLinearMatMulPorts[]{{"data","T:any",true,false},{"a_scale","T:any",true,false},{"a_zero","T:any",true,false},{"weights","T:any",true,false},{"b_scale","T:any",true,false},{"b_zero","T:any",true,false},{"y_scale","T:any",true,false},{"y_zero","T:any",true,false},{"result","T:any",true,true}};
inline constexpr Port QLinearConvPorts[]{{"data","T:any",true,false},{"a_scale","T:any",true,false},{"a_zero","T:any",true,false},{"weights","T:any",true,false},{"b_scale","T:any",true,false},{"b_zero","T:any",true,false},{"y_scale","T:any",true,false},{"y_zero","T:any",true,false},{"bias","T:any",false,false},{"padding_mode","i64",false,false},{"group","i64",false,false},{"strides","array<i64>",false,false},{"dilations","array<i64>",false,false},{"kernel_shape","array<i64>",false,false},{"pads","array<i64>",false,false},{"result","T:any",true,true}};
inline constexpr Spec operations[]{
    {Kind::QuantizeLinear,"array.tensor.quantize-linear",QuantizeLinearPorts},
    {Kind::DequantizeLinear,"array.tensor.dequantize-linear",DequantizeLinearPorts},
    {Kind::DynamicQuantizeLinear,"array.tensor.dynamic-quantize-linear",DynamicQuantizeLinearPorts},
    {Kind::MatMulInteger,"array.tensor.matmul-integer",MatMulIntegerPorts},
    {Kind::ConvInteger,"array.tensor.conv-integer",ConvIntegerPorts},
    {Kind::QLinearMatMul,"array.tensor.qlinear-matmul",QLinearMatMulPorts},
    {Kind::QLinearConv,"array.tensor.qlinear-conv",QLinearConvPorts},
};
inline const Spec* find(std::string_view id) {
    for(const auto &spec:operations) if(spec.catalog==id) return &spec;
    return nullptr;
}
}
