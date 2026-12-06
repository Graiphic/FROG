// SPDX-License-Identifier: Apache-2.0
#pragma once

#include "frog_native_engine/FrogJson.hpp"
#include "frog_native_engine/LibraryMembership.hpp"
#include <functional>

namespace frog::native_engine {

enum class LibraryMemberKind { Folder, Frog, Class, TypeDefinition, Library, Resource };
enum class LibraryScope { NotSpecified, Public, Private, Community };

struct LibraryMember {
    std::string id, parentId, name;
    LibraryMemberKind kind = LibraryMemberKind::Frog;
    LibraryScope scope = LibraryScope::Public;
    std::string path, targetId, exportId;
    bool operator==(const LibraryMember &) const = default;
};
struct ProjectLibrary {
    std::string id, name, version = "1.0.0", description, documentationUrl, icon;
    std::vector<std::string> friends;
    std::vector<LibraryMember> members;
    std::optional<LibraryMembership> owner;
    bool editLocked = false;
    bool operator==(const ProjectLibrary &) const = default;
};
struct LibraryEffectiveScope {
    LibraryScope scope = LibraryScope::Public;
    std::string folderId;
};

std::string_view libraryMemberKindName(LibraryMemberKind);
std::string_view libraryScopeName(LibraryScope);
bool validateProjectLibrary(const ProjectLibrary &, std::string *error = nullptr);
std::optional<ProjectLibrary> readProjectLibrary(std::string_view, std::string *error = nullptr);
// Throws invalid_argument on invalid input. No I/O takes place in the codec.
std::string writeProjectLibrary(const ProjectLibrary &);
LibraryMember *findLibraryMember(ProjectLibrary &, std::string_view id);
const LibraryMember *findLibraryMember(const ProjectLibrary &, std::string_view id);
const LibraryMember *findLibraryExport(const ProjectLibrary &, std::string_view exportId);
LibraryEffectiveScope libraryEffectiveScope(const ProjectLibrary &, const LibraryMember &);
// callerLibraryId is established from the caller file and its owning manifest.
bool libraryAllowsCall(const ProjectLibrary &, const LibraryMember &, std::string_view callerLibraryId);
// A locked definition may be viewed, or explicitly unlocked without modifying its contents.
bool validateLibraryEdit(const ProjectLibrary &before, const ProjectLibrary &after, std::string *error = nullptr);
bool addLibraryMember(ProjectLibrary &, LibraryMember, std::string *error = nullptr);
bool moveLibraryMember(ProjectLibrary &, std::string_view id, std::string newParentId, std::string *error = nullptr);
bool removeLibraryMembers(ProjectLibrary &, const std::vector<std::string> &ids, std::string *error = nullptr);
using LibraryLoader = std::function<std::optional<ProjectLibrary>(const ProjectLibrary &, const LibraryMember &)>;
bool validateLibraryClosure(const ProjectLibrary &, const LibraryLoader &, std::string *error = nullptr);

// These helpers operate on already-decoded JSON; the host retains the existing
// source codec, original bytes and transaction. Only the membership field is edited.
bool readLibraryMembership(const source::JsonValue &, std::optional<LibraryMembership> &, std::string *error = nullptr);
bool readLibraryMembership(std::string_view, std::optional<LibraryMembership> &, std::string *error = nullptr);
source::JsonValue libraryMembershipJson(const LibraryMembership &);
std::optional<std::string> setLibraryMembership(std::string_view, const std::optional<LibraryMembership> &,
    std::string *error = nullptr);
bool prepareLibraryMember(const ProjectLibrary &, std::string memberId, std::string parentId,
    std::string relativePath, std::string exportId, std::string_view decodedBytes, LibraryMember &,
    std::string *error = nullptr);
}
