// SPDX-License-Identifier: Apache-2.0
#include "frog_native_engine/ProjectLibrary.hpp"
#include "CanonicalJsonSupport.hpp"

#include <algorithm>
#include <array>
#include <map>
#include <set>
#include <stdexcept>

namespace frog::native_engine {
namespace cj = canonical_json;
namespace {
using Json = source::JsonValue;
using Type = Json::Type;
using Kind = LibraryMemberKind;
using Scope = LibraryScope;
constexpr std::array<std::string_view, 6> kinds{"folder","frog","class","type_definition","library","resource"};
constexpr std::array<std::string_view, 4> scopes{"not_specified","public","private","community"};
constexpr std::size_t maxBytes = 4U * 1024U * 1024U;
constexpr std::size_t maxMembers = 65536;
constexpr std::size_t maxDepth = 128;
constexpr std::string_view ownerField = "library_membership";

bool fail(std::string *error, std::string message) {
    if (error) *error = std::move(message);
    return false;
}
bool printable(std::string_view s) {
    return std::none_of(s.begin(), s.end(), [](unsigned char ch){ return ch < 32 || ch == 127; });
}
bool identity(std::string_view s) {
    return !s.empty() && s.size() <= 256 && printable(s) && s.find_first_of(" /\\#?%") == s.npos;
}
bool label(std::string_view s) {
    return !s.empty() && s.size() <= 1024 && printable(s);
}
std::string fold(std::string_view s) {
    std::string result(s);
    for (char &ch : result) if (ch >= 'A' && ch <= 'Z') ch += 'a' - 'A';
    return result;
}
bool relativePath(std::string_view path) {
    if (path.empty() || !printable(path) || path.size() > 32767 || path.front() == '/' ||
        path.back() == '/' || path.find_first_of("\\:*?\"<>|") != path.npos) return false;
    bool named = false;
    while (!path.empty()) {
        const auto slash = path.find('/');
        const auto part = path.substr(0, slash);
        if (part.empty() || part == "." || (named && part == "..")) return false;
        if (part != "..") named = true;
        if (slash == path.npos) break;
        path.remove_prefix(slash + 1);
    }
    return named;
}
Kind fileKind(std::string_view path) {
    const auto suffix = path.find_last_of('.');
    const auto ext = suffix == path.npos ? std::string{} : fold(path.substr(suffix));
    if (ext == ".frog") return Kind::Frog;
    if (ext == ".fclass") return Kind::Class;
    if (ext == ".ftype") return Kind::TypeDefinition;
    if (ext == ".frlib") return Kind::Library;
    return Kind::Resource;
}
bool validOwner(const LibraryMembership &o) {
    return identity(o.libraryId) && identity(o.memberId) && relativePath(o.libraryPath) &&
        fileKind(o.libraryPath) == Kind::Library;
}
std::string stringField(const Json &object, std::string_view key, bool required = true) {
    const auto *v = object.member(key);
    if (!required && !v) return {};
    if (!v || v->type != Type::String) throw std::invalid_argument("Expected string at " + std::string(key));
    return v->string;
}
void checkKeys(const Json &object, std::initializer_list<std::string_view> names) {
    if (object.type != Type::Object) throw std::invalid_argument("Expected JSON object.");
    for (const auto &[key, value] : object.object) {
        if (std::find(names.begin(), names.end(), key) == names.end())
            throw std::invalid_argument("Unsupported library field: " + key);
    }
}
Kind documentKind(const Json &root) {
    const auto *fmt = root.member("format");
    if (fmt && fmt->type == Type::String) {
        if (fmt->string == "frog.document.draft") return Kind::Frog;
        if (fmt->string == "frog.class") return Kind::Class;
        if (fmt->string == "frog.type_definition.draft") return Kind::TypeDefinition;
        if (fmt->string == "frog.project.library") return Kind::Library;
    }
    if (!fmt && root.member("spec_version") && root.member("diagram")) return Kind::Frog;
    return Kind::Resource;
}
const Json *membershipContainer(const Json &root) {
    const auto kind = documentKind(root);
    if (kind == Kind::Resource) throw std::invalid_argument("Unsupported member document format.");
    if (kind != Kind::Frog) return &root;
    const auto *metadata = root.member("metadata");
    if (metadata && metadata->type != Type::Object) throw std::invalid_argument("Invalid FROG metadata.");
    return metadata;
}
template<class Enum, std::size_t N>
Enum parseEnum(const std::array<std::string_view, N> &names, std::string_view name) {
    auto i = std::find(names.begin(), names.end(), name);
    if (i == names.end()) throw std::invalid_argument("Unsupported library value: " + std::string(name));
    return static_cast<Enum>(i - names.begin());
}
void put(Json &object, const char *key, const std::string &value) { object.object.emplace(key, cj::string(value)); }
void putOptional(Json &object, const char *key, const std::string &value) { if (!value.empty()) put(object,key,value); }
}

std::string_view libraryMemberKindName(Kind k) {
    const auto i = static_cast<std::size_t>(k);
    return i < kinds.size() ? kinds[i] : std::string_view{};
}
std::string_view libraryScopeName(Scope s) {
    const auto i = static_cast<std::size_t>(s);
    return i < scopes.size() ? scopes[i] : std::string_view{};
}
bool validateProjectLibrary(const ProjectLibrary &lib, std::string *error) {
    if (error) error->clear();
    if (!identity(lib.id) || !label(lib.name) || !label(lib.version)) return fail(error,"Invalid library identity, name or version.");
    if (lib.owner && (!validOwner(*lib.owner) || lib.owner->libraryId == lib.id)) return fail(error,"Invalid or cyclic library ownership.");
    if (lib.members.size() > maxMembers || lib.friends.size() > maxMembers) return fail(error,"Library exceeds member limit.");
    std::set<std::string_view> friends, exports;
    for (const auto &f : lib.friends) {
        if (!identity(f) || f == lib.id || !friends.emplace(f).second) return fail(error,"Invalid or duplicate friend: " + f);
    }
    std::map<std::string_view,const LibraryMember *> byId;
    std::set<std::string> paths;
    std::set<std::pair<Kind,std::string_view>> targets;
    for (const auto &m : lib.members) {
        if (!identity(m.id) || !label(m.name) || !byId.emplace(m.id,&m).second) return fail(error,"Invalid or duplicate library member: " + m.id);
        if (libraryScopeName(m.scope).empty() || libraryMemberKindName(m.kind).empty()) return fail(error,"Unknown kind or scope for " + m.id);
        if (m.kind == Kind::Folder) {
            if (!m.path.empty() || !m.targetId.empty() || !m.exportId.empty()) return fail(error,"Virtual folder cannot identify a file: " + m.id);
            continue;
        }
        if (m.scope == Scope::NotSpecified || !relativePath(m.path) || fileKind(m.path) != m.kind ||
            !paths.emplace(fold(m.path)).second) return fail(error,"Invalid scope, duplicate or nonportable member path: " + m.path);
        if (m.kind != Kind::Resource && (!identity(m.targetId) || !targets.emplace(m.kind,m.targetId).second)) return fail(error,"Missing or duplicate member identity: " + m.path);
        if (m.kind == Kind::Library && m.targetId == lib.id) return fail(error,"Library cannot contain itself: " + m.path);
        if (m.kind == Kind::Frog) {
            if (m.targetId != m.id) return fail(error,"FROG membership identity does not match target: " + m.path);
            if (!identity(m.exportId) || !exports.emplace(m.exportId).second) return fail(error,"Invalid or duplicate export identity: " + m.exportId);
        } else if (!m.exportId.empty()) return fail(error,"Only FROG members have callable exports: " + m.id);
    }
    for (const auto &m : lib.members) {
        auto parent = std::string_view(m.parentId);
        unsigned depth = 0;
        while (!parent.empty()) {
            auto i = byId.find(parent);
            if (i == byId.end() || i->second->kind != Kind::Folder) return fail(error,"Missing virtual folder for " + m.id);
            if (++depth > maxDepth || i->second == &m) return fail(error,"Cyclic or over-deep folder tree at " + m.id);
            parent = i->second->parentId;
        }
    }
    return true;
}
std::optional<ProjectLibrary> readProjectLibrary(std::string_view bytes, std::string *error) {
    if (bytes.size() > maxBytes) { fail(error,"Library definition exceeds 4 MiB."); return {}; }
    auto root = source::parseJson(bytes,error,source::JsonNumberPolicy::PreserveLexeme);
    if (!root) return {};
    try {
        checkKeys(*root,{"format","format_version","id","name","version","description","documentation_url","icon","friends","members","edit_locked",ownerField});
        const auto *formatVersion = root->member("format_version");
        if (documentKind(*root) != Kind::Library || !formatVersion || formatVersion->type != Type::Number || formatVersion->string != "1")
            throw std::invalid_argument("Unsupported editable library format or version.");
        ProjectLibrary lib;
        if (const auto *locked = root->member("edit_locked")) {
            if (locked->type != Type::Boolean) throw std::invalid_argument("Expected boolean at edit_locked");
            lib.editLocked = locked->boolean;
        }
        lib.id = stringField(*root,"id"); lib.name = stringField(*root,"name"); lib.version = stringField(*root,"version");
        lib.description = stringField(*root,"description",false); lib.documentationUrl = stringField(*root,"documentation_url",false); lib.icon = stringField(*root,"icon",false);
        if (!readLibraryMembership(*root,lib.owner,error)) return {};
        if (const auto *friends = root->member("friends")) {
            if (friends->type != Type::Array) throw std::invalid_argument("Expected friends array.");
            for (const auto &f : friends->array) {
                if (f.type != Type::String) throw std::invalid_argument("Expected friend identity.");
                lib.friends.push_back(f.string);
            }
        }
        const auto *members = root->member("members");
        if (!members || members->type != Type::Array) throw std::invalid_argument("Expected members array.");
        for (const auto &v : members->array) {
            checkKeys(v,{"id","name","parent_id","path","target_id","export_id","kind","scope"});
            LibraryMember m;
            m.id = stringField(v,"id"); m.name = stringField(v,"name"); m.parentId = stringField(v,"parent_id",false);
            m.kind = parseEnum<Kind>(kinds,stringField(v,"kind")); m.scope = parseEnum<Scope>(scopes,stringField(v,"scope"));
            m.path = stringField(v,"path",false); m.targetId = stringField(v,"target_id",false); m.exportId = stringField(v,"export_id",false);
            lib.members.push_back(std::move(m));
        }
        if (!validateProjectLibrary(lib,error)) return {};
        return lib;
    } catch (const std::invalid_argument &e) { fail(error,e.what()); return {}; }
}
std::string writeProjectLibrary(const ProjectLibrary &lib) {
    std::string error;
    if (!validateProjectLibrary(lib,&error)) throw std::invalid_argument(error);
    Json root = cj::object();
    put(root,"format","frog.project.library");
    Json version; version.type = Type::Number; version.string = "1";
    root.object.emplace("format_version",std::move(version));
    put(root,"id",lib.id); put(root,"name",lib.name); put(root,"version",lib.version);
    if (lib.editLocked) root.object.emplace("edit_locked", cj::boolean(true));
    putOptional(root,"description",lib.description); putOptional(root,"documentation_url",lib.documentationUrl); putOptional(root,"icon",lib.icon);
    if (lib.owner) root.object.emplace(ownerField,libraryMembershipJson(*lib.owner));
    Json friends = cj::array(), members = cj::array();
    for (const auto &f : lib.friends) friends.array.push_back(cj::string(f));
    for (const auto &m : lib.members) {
        auto item = cj::object();
        put(item,"id",m.id); put(item,"name",m.name);
        put(item,"kind",std::string(libraryMemberKindName(m.kind))); put(item,"scope",std::string(libraryScopeName(m.scope)));
        putOptional(item,"parent_id",m.parentId); putOptional(item,"path",m.path); putOptional(item,"export_id",m.exportId); putOptional(item,"target_id",m.targetId);
        members.array.push_back(std::move(item));
    }
    root.object.emplace("members",std::move(members)); root.object.emplace("friends",std::move(friends));
    auto bytes = cj::encode(root) + "\n";
    if (bytes.size() > maxBytes) throw std::invalid_argument("Library definition exceeds 4 MiB.");
    return bytes;
}
LibraryMember *findLibraryMember(ProjectLibrary &lib,std::string_view id) {
    auto i = std::find_if(lib.members.begin(),lib.members.end(),[&](const auto &m){return m.id == id;});
    return i == lib.members.end() ? nullptr : &*i;
}
const LibraryMember *findLibraryMember(const ProjectLibrary &lib,std::string_view id) {
    auto i = std::find_if(lib.members.begin(),lib.members.end(),[&](const auto &m){return m.id == id;});
    return i == lib.members.end() ? nullptr : &*i;
}
const LibraryMember *findLibraryExport(const ProjectLibrary &lib,std::string_view id) {
    auto i = std::find_if(lib.members.begin(),lib.members.end(),[&](const auto &m){return m.kind == Kind::Frog && m.exportId == id;});
    return i == lib.members.end() ? nullptr : &*i;
}
LibraryEffectiveScope libraryEffectiveScope(const ProjectLibrary &lib,const LibraryMember &m) {
    LibraryEffectiveScope result{m.scope == Scope::NotSpecified ? Scope::Public : m.scope,{}};
    auto parent = std::string_view(m.parentId);
    for (std::size_t depth=0; !parent.empty(); ++depth) {
        const auto *f = findLibraryMember(lib,parent);
        if (depth >= maxDepth || !f || f->kind != Kind::Folder) return {Scope::Private,{}};
        if (f->scope != Scope::NotSpecified) result = {f->scope,f->id};
        parent = f->parentId;
    }
    return result;
}
bool libraryAllowsCall(const ProjectLibrary &lib,const LibraryMember &member,std::string_view caller) {
    const auto *m = findLibraryMember(lib,member.id);
    if (!m) return false;
    if (!caller.empty() && caller == lib.id) return true;
    const auto access = libraryEffectiveScope(lib,*m).scope;
    return access == Scope::Public || (access == Scope::Community && !caller.empty() &&
        std::find(lib.friends.begin(),lib.friends.end(),caller) != lib.friends.end());
}
bool validateLibraryEdit(const ProjectLibrary &before, const ProjectLibrary &after, std::string *error) {
    if (before.editLocked && &before != &after) {
        auto expected = before;
        expected.editLocked = after.editLocked;
        if (expected != after) return fail(error,"Unlock the library before editing it.");
    }
    return validateProjectLibrary(after,error);
}
bool addLibraryMember(ProjectLibrary &lib,LibraryMember m,std::string *error) {
    if (lib.editLocked) return fail(error,"Unlock the library before editing it.");
    lib.members.push_back(std::move(m));
    if (validateProjectLibrary(lib,error)) return true;
    lib.members.pop_back();
    return false;
}
bool moveLibraryMember(ProjectLibrary &lib,std::string_view id,std::string newParentId,std::string *error) {
    if (lib.editLocked) return fail(error,"Unlock the library before editing it.");
    auto *m = findLibraryMember(lib,id);
    if (!m) return fail(error,"Unknown library member: " + std::string(id));
    m->parentId.swap(newParentId);
    if (validateProjectLibrary(lib,error)) return true;
    m->parentId.swap(newParentId);
    return false;
}
bool removeLibraryMembers(ProjectLibrary &lib,const std::vector<std::string> &ids,std::string *error) {
    if (lib.editLocked) return fail(error,"Unlock the library before editing it.");
    if (!validateProjectLibrary(lib,error)) return false;
    std::set<std::string> removed(ids.begin(),ids.end());
    std::multimap<std::string_view,std::string_view> children;
    for (const auto &m : lib.members) children.emplace(m.parentId,m.id);
    std::vector<std::string> pending(ids);
    for (const auto &id : pending) if (!findLibraryMember(lib,id)) return fail(error,"Unknown library member: " + id);
    for (std::size_t next = 0; next < pending.size(); ++next) {
        const auto [begin,end] = children.equal_range(pending[next]);
        for (auto i=begin; i!=end; ++i) if (removed.emplace(i->second).second) pending.emplace_back(i->second);
    }
    std::erase_if(lib.members,[&](const auto &m){return removed.contains(m.id);});
    return true;
}
bool validateLibraryClosure(const ProjectLibrary &lib,const LibraryLoader &load,std::string *error) {
    std::set<std::string> seen;
    std::set<std::pair<Kind,std::string>> ownedTargets;
    auto visit = [&](auto &self,const ProjectLibrary &current,std::size_t depth) -> bool {
        if (!validateProjectLibrary(current,error)) return false;
        if (depth > maxDepth || !seen.insert(current.id).second) return fail(error,"Library cycle or multiple owners at " + current.id);
        for (const auto &m : current.members) {
            if (m.kind == Kind::Resource || m.kind == Kind::Folder) continue;
            if (!ownedTargets.emplace(m.kind,m.targetId).second) return fail(error,"Duplicate owner for " + m.path);
            if (m.kind != Kind::Library) continue;
            const auto child = load ? load(current,m) : std::optional<ProjectLibrary>{};
            if (!child || child->id != m.targetId) return fail(error,"Missing or replaced sublibrary " + m.path + " (expected " + m.targetId + ")");
            if (child->owner && (child->owner->libraryId != current.id || child->owner->memberId != m.id))
                return fail(error,"Sublibrary already belongs to " + child->owner->libraryId + ": " + m.path);
            if (!self(self,*child,depth+1)) return false;
        }
        return true;
    };
    return visit(visit,lib,0);
}

bool readLibraryMembership(const Json &root,std::optional<LibraryMembership> &out,std::string *error) {
    try {
        const auto *container = membershipContainer(root);
        const auto *v = container ? container->member(ownerField) : nullptr;
        if (!v) { out.reset(); return true; }
        checkKeys(*v,{"library_id","member_id","library_path"});
        LibraryMembership o{stringField(*v,"library_id"),stringField(*v,"member_id"),stringField(*v,"library_path")};
        if (!validOwner(o)) return fail(error,"Invalid editable library membership.");
        out = std::move(o);
        return true;
    } catch (const std::invalid_argument &e) { return fail(error,e.what()); }
}
bool readLibraryMembership(std::string_view bytes,std::optional<LibraryMembership> &out,std::string *error) {
    auto root = source::parseJson(bytes,error,source::JsonNumberPolicy::PreserveLexeme);
    return root && readLibraryMembership(*root,out,error);
}
Json libraryMembershipJson(const LibraryMembership &o) {
    if (!validOwner(o)) throw std::invalid_argument("Invalid editable library membership.");
    auto v = cj::object();
    put(v,"library_id",o.libraryId); put(v,"member_id",o.memberId); put(v,"library_path",o.libraryPath);
    return v;
}
std::optional<std::string> setLibraryMembership(std::string_view bytes,const std::optional<LibraryMembership> &next,std::string *error) {
    auto root = source::parseJson(bytes,error,source::JsonNumberPolicy::PreserveLexeme);
    std::optional<LibraryMembership> previous;
    if (!root || !readLibraryMembership(*root,previous,error)) return {};
    if (previous == next) return std::string(bytes);
    if (next && !validOwner(*next)) { fail(error,"Invalid editable library membership."); return {}; }
    if (previous && next && (previous->libraryId != next->libraryId || previous->memberId != next->memberId)) {
        fail(error,"File already belongs to library " + previous->libraryId); return {};
    }
    std::string result(bytes);
    const auto *container = membershipContainer(*root);
    const auto *existing = container ? container->member(ownerField) : nullptr;
    if (next) {
        auto field = cj::encode(libraryMembershipJson(*next));
        if (existing) result.replace(existing->sourceBegin,existing->sourceEnd-existing->sourceBegin,field);
        else {
            field = cj::quote(ownerField) + ":" + field;
            if (!container) { container = &*root; field = "\"metadata\":{" + field + "}"; }
            if (!container->object.empty()) field.insert(0,1,',');
            result.insert(container->sourceEnd-1,field);
        }
    } else {
        auto begin = existing->memberBegin, end = existing->sourceEnd;
        if (container->object.size() > 1) {
            auto comma = bytes.find_first_not_of(" \r\n\t",end);
            if (bytes[comma] == ',') end = comma+1;
            else begin = bytes.find_last_not_of(" \r\n\t",begin-1);
        }
        result.erase(begin,end-begin);
    }
    return result;
}
bool prepareLibraryMember(const ProjectLibrary &lib,std::string memberId,std::string parentId,
    std::string path,std::string exportId,std::string_view bytes,LibraryMember &out,std::string *error) {
    LibraryMember m;
    m.id=std::move(memberId); m.parentId=std::move(parentId); m.kind=fileKind(path);
    m.name=path.substr(path.find_last_of('/')+1); m.path=std::move(path);
    if (m.kind != Kind::Resource) {
        auto root = source::parseJson(bytes,error,source::JsonNumberPolicy::PreserveLexeme);
        if (!root) return false;
        if (documentKind(*root) != m.kind) return fail(error,"Unexpected document format: " + m.path);
        if (m.kind == Kind::Frog && root->member("class_member"))
            return fail(error,"Method belongs to its class. Add the class to the library: " + m.path);
        std::optional<LibraryMembership> owner;
        if (!readLibraryMembership(*root,owner,error)) return false;
        if (owner && (owner->libraryId != lib.id || owner->memberId != m.id))
            return fail(error,"Member " + m.path + " already belongs to " + owner->libraryId);
        if (m.kind == Kind::Frog) {
            m.targetId=m.id; m.exportId=exportId.empty() ? m.id : std::move(exportId);
        } else {
            const auto *id=root->member("id");
            if (!id || id->type != Type::String) return fail(error,"Missing document identity in " + m.path);
            m.targetId=id->string;
        }
    }
    auto candidate=lib;
    if (!addLibraryMember(candidate,m,error)) return false;
    out=std::move(m);
    return true;
}
} // namespace frog::native_engine
