#pragma once
#include "ApplicationControlMemberContract.hpp"

namespace frog::native_engine {
// A role is an attribute of the target, never an extra inheritance level.
inline std::string_view referenceInterface(std::string_view id) noexcept {
    if (const auto *family = binding::controlReferenceFamily(id)) return family->id;
    return id;
}

inline std::string_view applicationControlParent(std::string_view id) noexcept {
    id = referenceInterface(id);
    const auto base = referenceInterface(applicationControlReferenceWidgetBase(id));
    if (base != id && binding::referenceClassAssignable(id, base)) return base;
    for (const auto parent : {"frog.control", "frog.gobject", "frog.object"})
        if (parent != id && binding::referenceClassAssignable(id, parent)) return parent;
    return {};
}

inline unsigned applicationControlClassDepth(std::string_view id) noexcept {
    unsigned depth = 0;
    while (!(id = applicationControlParent(id)).empty()) ++depth;
    return depth;
}
} // namespace frog::native_engine
