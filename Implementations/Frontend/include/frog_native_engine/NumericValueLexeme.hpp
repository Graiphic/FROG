#pragma once
#include <array>
#include <bit>
#include <limits>
#include <charconv>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <string>
#include <string_view>

// Shared exact numeric lexical transport. This does not declare a language
// conversion, Data Entry policy, a public Source validator or a runtime value.
namespace frog::native_engine::numeric_value {
inline constexpr std::size_t maximumDecimalNumberBytes=64U*1024U*1024U;
// Exact decimal token scanning shared with the source JSON reader. This is
// lexical transport only: no widgets, document codec, geometry or execution.
inline std::optional<std::size_t> scanDecimalNumber(std::string_view text) {
    std::size_t index=0;
    const auto digit=[&] { return index<text.size() && text[index]>='0' && text[index]<='9'; };
    if(index<text.size() && text[index]=='-')++index;
    if(!digit())return {};
    if(text[index]=='0')++index;else while(digit())++index;
    if(digit())return {};
    if(index<text.size() && text[index]=='.') {
        ++index;if(!digit())return {};while(digit())++index;
    }
    if(index<text.size() && (text[index]=='e' || text[index]=='E')) {
        ++index;if(index<text.size() && (text[index]=='+' || text[index]=='-'))++index;
        if(!digit())return {};while(digit())++index;
    }
    return index;
}

inline std::optional<std::string> canonicalWideIntegerLexeme(
    std::string_view text,std::string_view valueType) {
    const bool signedType=valueType=="i64" || valueType=="i128";
    const std::string_view positive=valueType=="u64"?"18446744073709551615":
        valueType=="i64"?"9223372036854775807":
        valueType=="u128"?"340282366920938463463374607431768211455":
        valueType=="i128"?"170141183460469231731687303715884105727":"";
    const std::string_view negativeLimit=valueType=="i64"?"9223372036854775808":
        valueType=="i128"?"170141183460469231731687303715884105728":"";
    if(positive.empty())return {};
    if(text.size()>maximumDecimalNumberBytes)return {};
    const auto consumed=scanDecimalNumber(text);
    if(!consumed || *consumed!=text.size())return {};
    const bool negative=text.starts_with('-');
    if(negative)text.remove_prefix(1);
    const auto exponentPosition=text.find_first_of("eE");
    const auto mantissa=text.substr(0,exponentPosition);
    std::int64_t exponent=0;
    if(exponentPosition!=text.npos) {
        auto exponentText=text.substr(exponentPosition+1);
        if(exponentText.starts_with('+'))exponentText.remove_prefix(1);
        const auto converted=std::from_chars(exponentText.data(),exponentText.data()+exponentText.size(),exponent);
        if(converted.ec!=std::errc{} || converted.ptr!=exponentText.data()+exponentText.size())return {};
    }
    std::string digits;
    std::int64_t fractional=0;
    bool fraction=false;
    for(const char character:mantissa) {
        if(character=='.'){fraction=true;continue;}
        digits+=character;
        if(fraction)++fractional;
    }
    const auto significant=digits.find_first_not_of('0');
    if(significant==digits.npos)return std::string{"0"};
    if(negative && !signedType)return {};
    digits.erase(0,significant);
    const auto limit=negative?negativeLimit:positive;
    // Bound by the actual fixed-width domain before allocating expansion.
    if(exponent>=fractional) {
        const auto zeros=static_cast<std::uint64_t>(exponent-fractional);
        if(digits.size()>limit.size() || zeros>limit.size()-digits.size())return {};
        digits.append(static_cast<std::size_t>(zeros),'0');
    } else {
        // Avoid signed overflow for an extreme negative exponent.
        if(exponent>=0) {
            const auto remove=static_cast<std::size_t>(fractional-exponent);
            if(remove>=digits.size() || digits.find_first_not_of('0',digits.size()-remove)!=digits.npos)return {};
            digits.resize(digits.size()-remove);
        } else {
            const auto removed=std::uint64_t(fractional)+std::uint64_t(-(exponent+1))+1U;
            if(removed>=digits.size() || digits.find_first_not_of('0',digits.size()-static_cast<std::size_t>(removed))!=digits.npos)return {};
            digits.resize(digits.size()-static_cast<std::size_t>(removed));
        }
    }
    if(digits.size()>limit.size() || (digits.size()==limit.size() && digits>limit))return {};
    if(negative)digits.insert(0,1,'-');
    return digits;
}

inline std::optional<double> wideIntegerCacheProjection(std::string_view text,std::string_view valueType) {
    if(!canonicalWideIntegerLexeme(text,valueType))return {};
    double projection=0;
    const auto converted=std::from_chars(text.data(),text.data()+text.size(),projection);
    if(converted.ec!=std::errc{} || converted.ptr!=text.data()+text.size() || !std::isfinite(projection))return {};
    return projection;
}


// Private editor transport, not a public literal grammar or execution value.
// The complete token is validated before either component can be published.
struct ComplexNumber { double real = 0.0; double imaginary = 0.0; };
inline std::string_view trimComplexNumberToken(std::string_view text) noexcept {
    constexpr std::string_view spaces = " \t\r\n";
    const auto first = text.find_first_not_of(spaces);
    return first == text.npos ? std::string_view{} :
        text.substr(first, text.find_last_not_of(spaces) - first + 1);
}
inline std::optional<ComplexNumber> parseComplexNumberImpl(std::string_view text, std::string_view type, bool runtimeIeee) {
    if ((type != "c32" && type != "c64") || text.size() > maximumDecimalNumberBytes) return {};
    text = trimComplexNumberToken(text);
    if (text.empty()) return {};
    const auto component = [runtimeIeee,type](std::string_view token) -> std::optional<double> {
        token = trimComplexNumberToken(token);
        const bool negative = token.starts_with('-');
        if (negative || token.starts_with('+')) token = trimComplexNumberToken(token.substr(1));
        if (token.empty() || token.starts_with('+') || token.starts_with('-')) return {};
        if(type=="c32") {
            float value=0;
            const auto parsed=std::from_chars(token.data(),token.data()+token.size(),value);
            if(parsed.ec!=std::errc{}||parsed.ptr!=token.data()+token.size()||(!runtimeIeee&&!std::isfinite(value)))return {};
            return negative?-static_cast<double>(value):static_cast<double>(value);
        }
        double value = 0.0;
        const auto parsed = std::from_chars(token.data(), token.data() + token.size(), value);
        if (parsed.ec != std::errc{} || parsed.ptr != token.data() + token.size() || (!runtimeIeee && !std::isfinite(value))) return {};
        return negative ? -value : value;
    };
    ComplexNumber result;
    if (text.ends_with('i')) {
        text.remove_suffix(1);
        text = trimComplexNumberToken(text);
        std::size_t separator = text.npos;
        for (std::size_t i = 1; i < text.size(); ++i) {
            if ((text[i] == '+' || text[i] == '-') && text[i - 1] != 'e' && text[i - 1] != 'E') {
                if (separator != text.npos) return {};
                separator = i;
            }
        }
        auto imaginary = separator == text.npos ? text : text.substr(separator);
        if (separator != text.npos) {
            const auto real = component(text.substr(0, separator));
            if (!real) return {};
            result.real = *real;
        }
        imaginary = trimComplexNumberToken(imaginary);
        if (imaginary.empty() || imaginary == "+") result.imaginary = 1.0;
        else if (imaginary == "-") result.imaginary = -1.0;
        else {
            const auto number = component(imaginary);
            if (!number) return {};
            result.imaginary = *number;
        }
    } else {
        const auto real = component(text);
        if (!real) return {};
        result.real = *real;
    }
    if (type == "c32") {
        const double maximum = (std::numeric_limits<float>::max)();
        if ((std::isfinite(result.real) && std::abs(result.real) > maximum) ||
            (std::isfinite(result.imaginary) && std::abs(result.imaginary) > maximum)) return {};
        result.real = static_cast<double>(static_cast<float>(result.real));
        result.imaginary = static_cast<double>(static_cast<float>(result.imaginary));
    }
    return result;
}
inline std::optional<ComplexNumber> parseComplexNumber(std::string_view text, std::string_view type) {
    return parseComplexNumberImpl(text, type, false);
}
// Runtime IEEE values are separate from the finite editor literal grammar.
inline std::optional<ComplexNumber> parseRuntimeComplexNumber(std::string_view text, std::string_view type) {
    return parseComplexNumberImpl(text, type, true);
}
struct ComplexIeeeWords { std::uint64_t real, imaginary; };

// Exact authored format for values whose IEEE representation needs more
// information than the finite decimal editor syntax carries.
inline std::optional<ComplexIeeeWords> parseComplexIeeeWords(std::string_view text, std::string_view type) {
    constexpr std::string_view prefix = "ieee:";
    const std::size_t digits = type == "c32" ? 8 : type == "c64" ? 16 : 0;
    if (!digits || !text.starts_with(prefix)) return {};
    text.remove_prefix(prefix.size());
    if (text.size() != 2 * digits + 1 || text[digits] != ',') return {};
    const auto parseWord = [](std::string_view input, std::uint64_t &word) {
        const auto end = input.data() + input.size();
        const auto parsed = std::from_chars(input.data(), end, word, 16);
        return parsed.ec == std::errc{} && parsed.ptr == end;
    };
    ComplexIeeeWords words{};
    if (!parseWord(text.substr(0, digits), words.real) ||
        !parseWord(text.substr(digits + 1), words.imaginary)) return {};
    return words;
}

inline std::optional<std::string> complexIeeeWordsLexeme(ComplexIeeeWords words, std::string_view type) {
    const std::size_t digits = type == "c32" ? 8 : type == "c64" ? 16 : 0;
    if (!digits || (digits == 8 && (words.real > UINT32_MAX || words.imaginary > UINT32_MAX))) return {};
    const auto encode = [digits](std::uint64_t word) {
        std::array<char, 16> buffer{};
        const auto written = std::to_chars(buffer.data(), buffer.data() + buffer.size(), word, 16);
        const auto length = static_cast<std::size_t>(written.ptr - buffer.data());
        return std::string(digits - length, '0') + std::string(buffer.data(), length);
    };
    return "ieee:" + encode(words.real) + ',' + encode(words.imaginary);
}

inline std::optional<ComplexNumber> parseStoredComplexNumber(std::string_view text, std::string_view type) {
    if (const auto bits = parseComplexIeeeWords(text, type)) {
        if (type == "c32") return ComplexNumber{
            std::bit_cast<float>(static_cast<std::uint32_t>(bits->real)),
            std::bit_cast<float>(static_cast<std::uint32_t>(bits->imaginary))};
        return ComplexNumber{std::bit_cast<double>(bits->real), std::bit_cast<double>(bits->imaginary)};
    }
    return parseComplexNumber(text, type);
}
inline std::optional<std::string> runtimeComplexNumberLexeme(ComplexNumber value, std::string_view type) {
    if (type != "c32" && type != "c64") return {};
    const auto encode = [type](double number) -> std::optional<std::string> {
        std::array<char, 64> buffer{};
        if (type == "c32" && std::isfinite(number) && std::abs(number) > (std::numeric_limits<float>::max)()) return {};
        const auto result = type == "c32"
            ? std::to_chars(buffer.data(), buffer.data() + buffer.size(), static_cast<float>(number), std::chars_format::general)
            : std::to_chars(buffer.data(), buffer.data() + buffer.size(), number, std::chars_format::general);
        if (result.ec != std::errc{}) return {};
        return std::string(buffer.data(), result.ptr);
    };
    const auto real = encode(value.real), imaginary = encode(std::abs(value.imaginary));
    if (!real || !imaginary) return {};
    return *real + (std::signbit(value.imaginary) ? "-" : "+") + *imaginary + "i";
}
inline std::optional<std::string> complexNumberLexeme(ComplexNumber value, std::string_view type) {
    if (!std::isfinite(value.real) || !std::isfinite(value.imaginary)) return {};
    return runtimeComplexNumberLexeme(value, type);
}

// A signed scalar FXP literal carries its binary-point descriptor with its
// decimal token. No rounding via binary64, even at the boundary of the word.
struct FixedPointLiteral {
    unsigned width, integer;
    std::uint64_t bits;
    std::string_view decimal;
};
inline std::optional<FixedPointLiteral> parseFixedPointLiteral(std::string_view text) {
    if (text.size()>96 || !text.starts_with("<+/-,"))
        return {};
    text.remove_prefix(5);
    const auto component=[&](unsigned &result,char end) {
        const auto first=text.data(), last=first+text.size();
        const auto r=std::from_chars(first,last,result);
        if (r.ec!=std::errc{} || r.ptr==last || *r.ptr!=end) return false;
        text.remove_prefix(static_cast<std::size_t>(r.ptr-first)+1);
        return true;
    };
    unsigned width=0, integer=0;
    if (!component(width,',') || !component(integer,'>') ||
        !width || width>53 || integer>width || !text.starts_with(' ')) return {};
    text.remove_prefix(1);
    const auto token=text;
    const bool negative=text.starts_with('-');
    if (negative) text.remove_prefix(1);
    if (text.empty()) return {};
    std::uint64_t magnitude=0;
    const auto whole=std::from_chars(text.data(),text.data()+text.size(),magnitude);
    if (whole.ec!=std::errc{}) return {};
    text.remove_prefix(static_cast<std::size_t>(whole.ptr-text.data()));
    const auto limit=std::uint64_t{1}<<(width-1);
    if (magnitude>limit) return {};
    std::array<unsigned char,53> digits{};
    std::size_t used=0;
    if (!text.empty()) {
        if (text.front()!='.' || text.size()<2) return {};
        text.remove_prefix(1);
        while (text.ends_with('0')) text.remove_suffix(1);
        if (text.size()>width-integer) return {};
        for (const char digit:text) {
            if (digit<'0'||digit>'9') return {};
            digits[used++]=static_cast<unsigned char>(digit-'0');
        }
    }
    // Move the binary point using decimal digits. A remainder after the last
    // shift is an unrepresentable source value, not a request for saturation.
    for (unsigned j=integer; j<width; ++j) {
        unsigned carry=0;
        for (auto k=used;k>0;--k) {
            const unsigned v=2*digits[k-1]+carry;
            digits[k-1]=static_cast<unsigned char>(v%10);
            carry=v/10;
        }
        magnitude=2*magnitude+carry;
        if (magnitude>limit) return {};
    }
    for (auto digit:digits) if (digit) return {};
    if (!negative && magnitude==limit) return {};
    const auto mask=(std::uint64_t{1}<<width)-1;
    return FixedPointLiteral{width,integer,(negative ? std::uint64_t{0}-magnitude : magnitude)&mask,token};
}


} // namespace frog::native_engine::numeric_value
