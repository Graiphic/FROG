// SPDX-License-Identifier: Apache-2.0
#pragma once
#include <bit>
#include <cstdint>
#include <optional>
#include <string_view>

namespace frog::semantics::numeric_cast {
// Values follow TensorProto.DataType. This header has no protobuf dependency.
enum class Type : unsigned {
    f32=1, u8=2, i8=3, u16=4, i16=5, i32=6, i64=7, boolean=9,
    f16=10, f64=11, u32=12, u64=13, bf16=16, e4m3fn=17, e4m3fnuz=18,
    e5m2=19, e5m2fnuz=20, u4=21, i4=22, e2m1=23, e8m0=24, u2=25, i2=26,
    e2m3=27, e3m2=28
};
enum class Encoding { ieee, finiteNan, unsignedZero, finite, exponent, signedInt, unsignedInt, boolean };
struct Format {
    Type type;
    std::string_view name;
    unsigned width, fraction;
    int bias;
    Encoding encoding;
    constexpr bool real() const { return encoding<=Encoding::exponent; }
};
inline constexpr Format formats[]{
    {Type::boolean,"bool",1,0,0,Encoding::boolean},
    {Type::u2,"u2",2,0,0,Encoding::unsignedInt},{Type::i2,"i2",2,0,0,Encoding::signedInt},
    {Type::u4,"u4",4,0,0,Encoding::unsignedInt},{Type::i4,"i4",4,0,0,Encoding::signedInt},
    {Type::u8,"u8",8,0,0,Encoding::unsignedInt},{Type::i8,"i8",8,0,0,Encoding::signedInt},
    {Type::u16,"u16",16,0,0,Encoding::unsignedInt},{Type::i16,"i16",16,0,0,Encoding::signedInt},
    {Type::u32,"u32",32,0,0,Encoding::unsignedInt},{Type::i32,"i32",32,0,0,Encoding::signedInt},
    {Type::u64,"u64",64,0,0,Encoding::unsignedInt},{Type::i64,"i64",64,0,0,Encoding::signedInt},
    {Type::f64,"f64",64,52,1023,Encoding::ieee},{Type::f32,"f32",32,23,127,Encoding::ieee},
    {Type::f16,"f16",16,10,15,Encoding::ieee},{Type::bf16,"bf16",16,7,127,Encoding::ieee},
    {Type::e4m3fn,"f8e4m3fn",8,3,7,Encoding::finiteNan},
    {Type::e4m3fnuz,"f8e4m3fnuz",8,3,8,Encoding::unsignedZero},
    {Type::e5m2,"f8e5m2",8,2,15,Encoding::ieee},
    {Type::e5m2fnuz,"f8e5m2fnuz",8,2,16,Encoding::unsignedZero},
    {Type::e2m1,"f4e2m1",4,1,1,Encoding::finite},
    {Type::e2m3,"f6e2m3",6,3,1,Encoding::finite},
    {Type::e3m2,"f6e3m2",6,2,3,Encoding::finite},
    {Type::e8m0,"f8e8m0",8,0,127,Encoding::exponent}
};
constexpr const Format *find(Type t) {
    for (auto &f:formats) if (f.type==t) return &f;
    return nullptr;
}
constexpr const Format *find(std::string_view name) {
    for (auto &f:formats) if (f.name==name) return &f;
    return nullptr;
}
constexpr std::uint64_t mask(unsigned width) {return width==64 ? UINT64_MAX : (UINT64_C(1)<<width)-1;}
enum class Class { finite, infinity, nan };
// A finite magnitude is exactly mantissa * 2^power, also for 64-bit integers.
struct Number { bool negative; std::uint64_t mantissa; int power; Class category=Class::finite; };
constexpr Number decode(const Format &f,std::uint64_t code) {
    auto sign=UINT64_C(1)<<(f.width-1);
    if (!f.real()) {
        bool negative=f.encoding==Encoding::signedInt && (code&sign);
        return {negative, negative ? ((0-code)&mask(f.width)) : code,0};
    }
    if (f.encoding==Encoding::exponent) {
        if (code==255) return {false,0,0,Class::nan};
        return {false,1,static_cast<int>(code)-127};
    }
    bool negative=(code&sign)!=0;
    auto magnitude=code&(sign-1);
    auto fraction=magnitude&mask(f.fraction);
    auto exponent=magnitude>>f.fraction;
    auto last=(sign-1)>>f.fraction;
    if (f.encoding==Encoding::ieee && exponent==last)
        return {negative,0,0,fraction ? Class::nan : Class::infinity};
    if ((f.encoding==Encoding::unsignedZero && code==sign) ||
        (f.encoding==Encoding::finiteNan && magnitude==sign-1))
        return {negative,0,0,Class::nan};
    if (!exponent) return {negative,fraction,1-f.bias-static_cast<int>(f.fraction)};
    return {negative,(UINT64_C(1)<<f.fraction)|fraction,static_cast<int>(exponent)-f.bias-static_cast<int>(f.fraction)};
}
// Round to a multiple of 2^shift, ties to even. Never shift a 64-bit word by 64.
constexpr std::uint64_t rounded(std::uint64_t value,int shift) {
    if (shift<=0) return value<<(-shift);
    if (shift>64) return 0;
    const auto half=UINT64_C(1)<<(shift-1);
    const auto high=shift==64 ? 0 : value>>shift;
    const auto discarded=value&mask(shift);
    return high+(discarded>half || (discarded==half && (high&1)));
}
enum class Round { up, down, nearest };
struct Options { bool saturate=true; Round round=Round::up; };

constexpr std::uint64_t exponentCode(Number n,Options opt) {
    if (n.category==Class::nan || (n.negative && n.mantissa)) return 255;
    if (n.category==Class::infinity) return opt.saturate && !n.negative ? 254 : 255;
    if (!n.mantissa) return opt.saturate ? 0 : 255;
    const int top=static_cast<int>(std::bit_width(n.mantissa))-1;
    const int exponent=top+n.power;
    if (exponent< -127) return opt.saturate ? 0 : 255;
    const auto unit=UINT64_C(1)<<top;
    const auto remainder=n.mantissa-unit;
    if (exponent>127 || (exponent==127 && remainder)) return opt.saturate ? 254 : 255;
    const bool increment=opt.round==Round::up ? remainder!=0 :
        (opt.round==Round::nearest && top && remainder>=unit/2);
    return static_cast<unsigned>(exponent+127+increment);
}

constexpr std::uint64_t encodeReal(const Format &f,Number n,Options options) {
    if (f.encoding==Encoding::exponent) return exponentCode(n,options);
    const auto signBit=UINT64_C(1)<<(f.width-1);
    const auto sign=n.negative ? signBit : 0;
    const auto hidden=UINT64_C(1)<<f.fraction;
    const auto positiveMask=signBit-1;
    const auto infinity=positiveMask&~(hidden-1);
    auto nan=[&]()->std::uint64_t {
        if (f.encoding==Encoding::unsignedZero) return signBit;
        if (f.encoding==Encoding::finiteNan) return sign|positiveMask;
        if (f.encoding==Encoding::finite) return n.negative ? 0 : signBit;
        return sign|infinity|(hidden>>1);
    };
    const auto maxFinite=f.encoding==Encoding::ieee ? infinity-1 :
        positiveMask-static_cast<unsigned>(f.encoding==Encoding::finiteNan);
    auto overflow=[&](){
        if (f.encoding==Encoding::finite || (f.width==8 && options.saturate)) return sign|maxFinite;
        return f.encoding==Encoding::ieee ? (sign|infinity) : nan();
    };
    if (n.category==Class::nan) return nan();
    if (n.category==Class::infinity) return overflow();
    if (!n.mantissa) return f.encoding==Encoding::unsignedZero ? 0 : sign;
    int exponent=static_cast<int>(std::bit_width(n.mantissa))-1+n.power;
    const int minNormal=1-f.bias;
    if (exponent<minNormal) exponent=minNormal;
    auto significand=rounded(n.mantissa,exponent-static_cast<int>(f.fraction)-n.power);
    if (significand==2*hidden) {++exponent;significand=hidden;}
    const auto biased=static_cast<unsigned>(exponent+f.bias);
    if (biased>(positiveMask>>f.fraction)) return overflow();
    auto magnitude=significand<hidden ? significand :
        ((std::uint64_t{biased}<<f.fraction)|(significand-hidden));
    if (magnitude>maxFinite) return overflow();
    if (!magnitude && f.encoding==Encoding::unsignedZero) return 0;
    return sign|magnitude;
}

constexpr std::uint64_t encodeInteger(const Format &to,Number n,bool floatSource) {
    if (to.encoding==Encoding::boolean) return n.category!=Class::finite || n.mantissa!=0;
    // Out-of-range float-to-integer is unspecified by ONNX. Use zero, as in its low-bit fixtures.
    if (n.category!=Class::finite || !n.mantissa) return 0;
    if (n.power>0 && n.power>64-static_cast<int>(std::bit_width(n.mantissa))) return 0;
    auto whole=n.power>=0 ? n.mantissa<<n.power : n.power<=-64 ? 0 : n.mantissa>>(-n.power);
    if (floatSource) {
        auto limit=mask(to.width);
        if (to.encoding==Encoding::signedInt) limit=(limit>>1)+n.negative;
        if (whole>limit || (to.encoding==Encoding::unsignedInt && n.negative)) return 0;
    }
    return (n.negative ? 0-whole : whole)&mask(to.width);
}
constexpr std::optional<std::uint64_t> convert(const Format &from,const Format &to,std::uint64_t bits,Options options={}) {
    if (bits>mask(from.width)) return {};
    if (from.type==to.type) return bits;
    auto n=decode(from,bits);
    return to.real() ? encodeReal(to,n,options) : encodeInteger(to,n,from.real());
}
constexpr bool reducedReal(const Format &f) { return f.real() && f.width<32; }
constexpr double widen(const Format &f,std::uint64_t code) {
    return std::bit_cast<double>(encodeReal(*find(Type::f64),decode(f,code),{}));
}
constexpr std::uint64_t narrow(const Format &f,double value,Options options={}) {
    return encodeReal(f,decode(*find(Type::f64),std::bit_cast<std::uint64_t>(value)),options);
}
constexpr bool exactlyRepresents(const Format &f,double value) {
    auto wideBits=std::bit_cast<std::uint64_t>(value);
    const auto &binary64=*find(Type::f64);
    const auto encoded=narrow(f,value,{false,Round::nearest});
    if (decode(binary64,wideBits).category==Class::nan)
        return decode(f,encoded).category==Class::nan;
    return std::bit_cast<std::uint64_t>(widen(f,encoded))==wideBits;
}
} // namespace frog::semantics::numeric_cast
