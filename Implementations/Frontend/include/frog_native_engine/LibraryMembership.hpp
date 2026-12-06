// SPDX-License-Identifier: Apache-2.0
#pragma once
#include <string>

namespace frog::native_engine {
struct LibraryMembership {
    std::string libraryId, memberId, libraryPath;
    bool operator==(const LibraryMembership &) const = default;
};
}
