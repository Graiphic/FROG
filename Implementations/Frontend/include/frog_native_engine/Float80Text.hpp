// SPDX-License-Identifier: Apache-2.0
#pragma once

#include <algorithm>
#include <bit>
#include <cstdint>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

namespace frog::native_engine::float80 {

struct Bits {
    std::uint16_t signExponent;
    std::uint64_t significand;
};

namespace detail {
// Unsigned limbs keep decimal conversion independent of the host long double ABI.
class Natural {
public:
    explicit Natural(std::uint64_t value = 0) {
        if (value) words_.push_back(static_cast<std::uint32_t>(value));
        if (value >> 32) words_.push_back(static_cast<std::uint32_t>(value >> 32));
    }
    bool zero() const { return words_.empty(); }
    int bits() const {
        return zero() ? 0 : static_cast<int>(32 * (words_.size() - 1) + std::bit_width(words_.back()));
    }
    void multiplyAdd(std::uint32_t factor, std::uint32_t add = 0) {
        std::uint64_t carry = add;
        for (auto &word : words_) {
            carry += std::uint64_t{word} * factor;
            word = static_cast<std::uint32_t>(carry);
            carry >>= 32;
        }
        if (carry) words_.push_back(static_cast<std::uint32_t>(carry));
    }
    void shiftLeft(int count) {
        if (!count || zero()) return;
        const auto whole = count / 32;
        const auto remainder = count % 32;
        if (remainder) multiplyAdd(std::uint32_t{1} << remainder);
        words_.insert(words_.begin(), whole, 0);
    }
    void halve() {
        std::uint32_t carry = 0;
        for (auto it = words_.rbegin(); it != words_.rend(); ++it) {
            const auto next = *it << 31;
            *it = (*it >> 1) | carry;
            carry = next;
        }
        trim();
    }
    int compare(const Natural &other) const {
        if (words_.size() != other.words_.size()) return words_.size() < other.words_.size() ? -1 : 1;
        for (std::size_t i = words_.size(); i-- > 0;)
            if (words_[i] != other.words_[i]) return words_[i] < other.words_[i] ? -1 : 1;
        return 0;
    }
    void subtract(const Natural &other) {
        std::uint64_t borrow = 0;
        for (std::size_t i = 0; i < words_.size(); ++i) {
            const std::uint64_t subtrahend = borrow + (i < other.words_.size() ? other.words_[i] : 0);
            borrow = words_[i] < subtrahend;
            words_[i] -= static_cast<std::uint32_t>(subtrahend);
        }
        trim();
    }
    std::string decimalDigits() const {
        Natural remaining = *this;
        std::vector<std::uint32_t> blocks;
        while (!remaining.zero()) {
            std::uint64_t remainder = 0;
            for (auto it = remaining.words_.rbegin(); it != remaining.words_.rend(); ++it) {
                const auto dividend = (remainder << 32) | *it;
                *it = static_cast<std::uint32_t>(dividend / 1000000000U);
                remainder = dividend % 1000000000U;
            }
            blocks.push_back(static_cast<std::uint32_t>(remainder));
            remaining.trim();
        }
        if (blocks.empty()) return "0";
        std::string result = std::to_string(blocks.back());
        for (std::size_t i = blocks.size() - 1; i-- > 0;) {
            auto block = std::to_string(blocks[i]);
            result.append(9 - block.size(), '0');
            result += block;
        }
        return result;
    }
private:
    void trim() { while (!zero() && !words_.back()) words_.pop_back(); }
    std::vector<std::uint32_t> words_;
};
} // namespace detail

// Parse finite decimal input, rounding once to the nearest x87 value, ties to even.
inline std::optional<Bits> parse(std::string_view input) {
    if (input.empty() || input.size() > 20000) return {};
    const std::uint16_t sign = input.front() == '-' ? 0x8000 : 0;
    if (input.front() == '-' || input.front() == '+') input.remove_prefix(1);
    std::string digits;
    bool dot = false;
    int scale = 0;
    while (!input.empty()) {
        const char ch = input.front();
        if (ch == '.' && !dot) dot = true;
        else if (ch >= '0' && ch <= '9') {
            digits += ch;
            if (dot) --scale;
        } else break;
        input.remove_prefix(1);
    }
    if (digits.empty()) return {};
    if (!input.empty()) {
        if (input.front() != 'e' && input.front() != 'E') return {};
        input.remove_prefix(1);
        const bool negative = input.starts_with('-');
        if (negative || input.starts_with('+')) input.remove_prefix(1);
        if (input.empty()) return {};
        int exponent = 0;
        for (const char ch : input) {
            if (ch < '0' || ch > '9') return {};
            exponent = (std::min)(100000, exponent * 10 + ch - '0');
        }
        scale += negative ? -exponent : exponent;
    }
    const auto first = digits.find_first_not_of('0');
    if (first == digits.npos) return Bits{sign, 0};
    digits.erase(0, first);
    while (digits.back() == '0') { digits.pop_back(); ++scale; }
    const int magnitude = scale + static_cast<int>(digits.size()) - 1;
    if (magnitude < -4951) return Bits{sign, 0};
    if (magnitude > 4932) return {};

    detail::Natural n, d(1);
    for (const char ch : digits) n.multiplyAdd(10, ch - '0');
    for (int i = 0; i < scale; ++i) n.multiplyAdd(10);
    for (int i = scale; i < 0; ++i) d.multiplyAdd(10);
    int exponent = n.bits() - d.bits();
    auto left = n, right = d;
    if (exponent < 0) left.shiftLeft(-exponent); else right.shiftLeft(exponent);
    if (left.compare(right) < 0) --exponent;
    if (exponent > 16383) return {};
    exponent = (std::max)(exponent, -16382);
    if (exponent < 63) n.shiftLeft(63 - exponent); else d.shiftLeft(exponent - 63);
    auto divisor = d;
    divisor.shiftLeft(63);
    std::uint64_t significand = 0;
    for (int i = 63; i >= 0; --i) {
        if (n.compare(divisor) >= 0) {
            n.subtract(divisor);
            significand |= std::uint64_t{1} << i;
        }
        divisor.halve();
    }
    n.shiftLeft(1);
    const int halfway = n.compare(d);
    if (halfway > 0 || (halfway == 0 && (significand & 1))) {
        if (++significand == 0) {
            if (++exponent > 16383) return {};
            significand = std::uint64_t{1} << 63;
        }
    }
    const unsigned biased = (significand >> 63) ? static_cast<unsigned>(exponent + 16383) : 0;
    return Bits{static_cast<std::uint16_t>(sign | biased), significand};
}

// Exact finite decimal text for persistence and editable numeric values.
inline std::optional<std::string> decimal(Bits value) {
    const int exponent = value.signExponent & 0x7fff;
    if (exponent == 0x7fff || (exponent != 0) != bool(value.significand >> 63)) return {};
    std::string sign = (value.signExponent & 0x8000) ? "-" : "";
    if (value.significand == 0) return sign + "0";
    int shift = (std::max)(exponent, 1) - 16383 - 63;
    const int cancel = (std::min)((std::max)(-shift, 0), std::countr_zero(value.significand));
    detail::Natural n(value.significand >> cancel);
    shift += cancel;
    if (shift >= 0) n.shiftLeft(shift);
    else for (int i = shift; i < 0; ++i) n.multiplyAdd(5);
    std::string digits = n.decimalDigits();
    if (shift >= 0) return sign + digits;
    const int point = static_cast<int>(digits.size()) + shift;
    if (point > 0) { digits.insert(static_cast<std::size_t>(point), 1, '.'); return sign + digits; }
    if (point >= -3) return sign + "0." + std::string(-point, '0') + digits;
    if (digits.size() > 1) digits.insert(1, 1, '.');
    return sign + digits + "e" + std::to_string(point - 1);
}

inline std::string significantDigits(std::string_view lexical, unsigned precision) {
    const auto bits = parse(lexical);
    const auto exact = bits ? decimal(*bits) : std::nullopt;
    if (!exact) return std::string(lexical);
    std::string digits = *exact;
    const std::string sign = digits.starts_with('-') ? "-" : "";
    if (!sign.empty()) digits.erase(0, 1);
    if (digits == "0") return sign + digits;
    precision = std::clamp(precision, 1U, 21U);
    const auto e = digits.find('e');
    int exponent = 0;
    if (e != digits.npos) {
        exponent = std::stoi(digits.substr(e + 1));
        digits.resize(e);
    }
    const auto point = digits.find('.');
    exponent += static_cast<int>(point == digits.npos ? digits.size() : point) - 1;
    if (point != digits.npos) digits.erase(point, 1);
    const auto first = digits.find_first_not_of('0');
    exponent -= static_cast<int>(first);
    digits.erase(0, first);
    if (digits.size() > precision) {
        const auto next = digits[precision];
        const bool up = next > '5' || (next == '5' && ((digits[precision - 1] - '0') % 2 ||
                         digits.find_first_not_of('0', precision + 1) != digits.npos));
        digits.resize(precision);
        if (up) {
            const auto last = digits.find_last_not_of('9');
            if (last == digits.npos) { digits = "1"; ++exponent; }
            else { ++digits[last]; digits.resize(last + 1); }
        }
    }
    while (digits.size() > 1 && digits.back() == '0') digits.pop_back();
    if (exponent < -4 || exponent >= static_cast<int>(precision)) {
        if (digits.size() > 1) digits.insert(1, 1, '.');
        return sign + digits + "E" + (exponent >= 0 ? "+" : "") + std::to_string(exponent);
    }
    if (exponent < 0) return sign + "0." + std::string(-exponent - 1, '0') + digits;
    const auto width = static_cast<std::size_t>(exponent + 1);
    if (width < digits.size()) digits.insert(width, 1, '.');
    else digits.append(width - digits.size(), '0');
    return sign + digits;
}
// Share the finite EXT grammar. A sign following e/E belongs to the exponent.
struct PairView { std::string_view real, imaginary; };
inline std::optional<PairView> complexParts(std::string_view lexical) {
    if (lexical.size() < 4 || lexical.size() > 40001 || lexical.back() != 'i') return {};
    lexical.remove_suffix(1);
    for (std::size_t i = 1; i < lexical.size(); ++i) {
        if ((lexical[i] != '+' && lexical[i] != '-') || lexical[i - 1] == 'e' || lexical[i - 1] == 'E') continue;
        PairView parts{lexical.substr(0, i), lexical.substr(i)};
        if (parse(parts.real) && parse(parts.imaginary)) return parts;
        return {};
    }
    return {};
}
} // namespace frog::native_engine::float80
