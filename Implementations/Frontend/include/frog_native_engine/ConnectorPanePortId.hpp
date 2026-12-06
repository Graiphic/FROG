#pragma once

#include <cctype>
#include <string>
#include <string_view>

namespace frog::native_engine {

inline std::string connectorPanePortIdBase(std::string_view label) {
    std::string id;
    for (const unsigned char ch : label) {
        if (std::isalnum(ch)) id.push_back(static_cast<char>(std::tolower(ch)));
        else if (!id.empty() && id.back() != '_') id.push_back('_');
    }
    if (!id.empty() && id.back() == '_') id.pop_back();
    if (id.empty()) return "port";
    if (std::isdigit(static_cast<unsigned char>(id.front()))) id.insert(0, "p_");
    return id;
}

template<class Reserved>
std::string allocateConnectorPanePortId(std::string_view label, Reserved&& reserved) {
    const auto base = connectorPanePortIdBase(label);
    auto candidate = base;
    for (std::size_t suffix = 2; reserved(candidate); ++suffix)
        candidate = base + "_" + std::to_string(suffix);
    return candidate;
}

} // namespace frog::native_engine
