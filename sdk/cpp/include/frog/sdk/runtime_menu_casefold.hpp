#pragma once
#include <algorithm>
#include <cstdint>
#include <iterator>
#include <stdexcept>
#include <string>
#include <string_view>

namespace frog::sdk::menu::detail {
struct FoldRange { char32_t first, last; unsigned step; int delta; };
struct FoldExpansion { char32_t key, values[3]; };
#include "runtime_menu_casefold_data.inc"

inline char32_t readMenuCodepoint(std::string_view input, std::size_t &at) {
    const auto first = static_cast<unsigned char>(input[at++]);
    if (first < 0x80) return first;
    if (first < 0xc2 || first > 0xf4) throw std::invalid_argument("Invalid UTF-8 in menu tag.");
    const unsigned count = first < 0xe0 ? 1 : first < 0xf0 ? 2 : 3;
    char32_t code = first & (0x3fU >> count);
    for (unsigned i = 0; i < count; ++i) {
        if (at == input.size()) throw std::invalid_argument("Incomplete UTF-8 in menu tag.");
        const auto next = static_cast<unsigned char>(input[at++]);
        if ((next & 0xc0) != 0x80) throw std::invalid_argument("Invalid UTF-8 in menu tag.");
        code = (code << 6) | (next & 0x3f);
    }
    if ((count == 2 && code < 0x800) || (count == 3 && code < 0x10000) ||
        (code >= 0xd800 && code <= 0xdfff) || code > 0x10ffff)
        throw std::invalid_argument("Invalid Unicode scalar in menu tag.");
    return code;
}

inline void appendMenuCodepoint(std::string &out, char32_t code) {
    if (code < 0x80) { out += static_cast<char>(code); return; }
    const unsigned count = code < 0x800 ? 1 : code < 0x10000 ? 2 : 3;
    const unsigned prefix[] = {0, 0xc0, 0xe0, 0xf0};
    out += static_cast<char>(prefix[count] | (code >> (count * 6)));
    for (unsigned n = count; n > 0; --n)
        out += static_cast<char>(0x80 | ((code >> ((n - 1) * 6)) & 0x3f));
}

inline std::string foldMenuText(std::string_view input) {
    std::string out;
    out.reserve(input.size());
    for (std::size_t at = 0; at < input.size();) {
        auto code = readMenuCodepoint(input, at);
        if (code < 0x80) {
            out += static_cast<char>(code >= 'A' && code <= 'Z' ? code + ('a' - 'A') : code);
            continue;
        }
        const auto *expansion = std::lower_bound(std::begin(expandedFolds), std::end(expandedFolds), code,
            [](const FoldExpansion &entry, char32_t value) { return entry.key < value; });
        if (expansion != std::end(expandedFolds) && expansion->key == code) {
            for (auto part : expansion->values) if (part != 0) appendMenuCodepoint(out, part);
            continue;
        }
        const auto *range = std::lower_bound(std::begin(simpleFolds), std::end(simpleFolds), code,
            [](const FoldRange &entry, char32_t value) { return entry.last < value; });
        if (range != std::end(simpleFolds) && range->first <= code && (code - range->first) % range->step == 0)
            code = static_cast<char32_t>(static_cast<int>(code) + range->delta);
        appendMenuCodepoint(out, code);
    }
    return out;
}
}
