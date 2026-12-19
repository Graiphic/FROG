#pragma once
#include "runtime_menu_casefold.hpp"
#include <algorithm>
#include <iterator>
#include <set>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

namespace frog::sdk::menu {
enum class Kind { User, Submenu, Application, Separator };
enum class Drop { Before, Inside, After };
struct Entry {
    std::string id, tag, label, shortcut;
    Kind kind = Kind::User;
    bool enabled = true, checked = false;
    std::vector<Entry> children;
    bool operator==(const Entry &) const = default;
};
using Tree = std::vector<Entry>;

inline std::string trimmed(std::string_view text) {
    const auto first = text.find_first_not_of(" \t\r\n");
    if (first == text.npos) return {};
    return std::string(text.substr(first, text.find_last_not_of(" \t\r\n") - first + 1));
}
inline std::string folded(std::string_view text) {
    return detail::foldMenuText(trimmed(text));
}
inline const char *kindName(Kind k) {
    switch (k) {
    case Kind::User: return "user";
    case Kind::Submenu: return "submenu";
    case Kind::Application: return "application";
    case Kind::Separator: return "separator";
    }
    throw std::invalid_argument("Unknown menu item type.");
}
// Stable application tags are shared by the editor, execution sessions and
// exported hosts. A tag never encodes an arbitrary platform command number.
struct ApplicationItem {
    const char *group,*category,*id,*tag,*label,*shortcut;
    Entry entry() const { return {id,tag,label,shortcut,Kind::Application}; }
};
inline constexpr ApplicationItem applicationItems[]{
    {"file","File","new","APP_NEW","New FROG","Ctrl+N"},
    {"file","File","open","APP_OPEN","Open...","Ctrl+O"},
    {"file","File","close","APP_CLOSE","Close","Ctrl+W"},
    {"file","File","save","APP_SAVE","Save","Ctrl+S"},
    {"file","File","save_as","APP_SAVE_AS","Save As...",""},
    {"edit","Edit","copy","APP_COPY","Copy","Ctrl+C"},
    {"view","View","project_explorer","APP_PROJECT_EXPLORER","Project Explorer",""},
    {"view","View","tools_palette","APP_TOOLS_PALETTE","Tools Palette",""},
    {"project","Project","new_project","APP_NEW_PROJECT","New Project...",""},
    {"project","Project","open_project","APP_OPEN_PROJECT","Open Project...",""},
    {"operate","Operate","run","APP_RUN","Run","Ctrl+R"},
    {"operate","Operate","stop","APP_STOP","Stop",""},
    {"tools","Tools","options","APP_OPTIONS","Options...",""},
    {"window","Window","diagram","APP_DIAGRAM","Block Diagram","Ctrl+E"},
    {"window","Window","source","APP_SOURCE","FROG Source",""},
    {"window","Window","minimize","APP_MINIMIZE","Minimize",""},
    {"window","Window","maximize","APP_MAXIMIZE","Full Size",""},
    {"window","Window","restore","APP_RESTORE","Restore",""},
    {"help","Help","context_help","APP_CONTEXT_HELP","Context Help","Ctrl+H"},
};
inline bool applicationTag(std::string_view tag) {
    const auto key=folded(tag);
    for(const auto &item:applicationItems)if(folded(item.tag)==key)return true;
    return false;
}
template<class Nodes, class Predicate>
auto findEntry(Nodes &items, const Predicate &predicate) -> decltype(&items.front()) {
    for (auto &entry : items) {
        if (predicate(entry)) return &entry;
        if (auto *match = findEntry(entry.children, predicate)) return match;
    }
    return nullptr;
}
template<class Nodes> auto byId(Nodes &items, std::string_view id) {
    return findEntry(items,[&](const Entry &e){return e.id==id;});
}
template<class Nodes> auto byTag(Nodes &items, std::string_view tag) {
    const auto key = folded(tag);
    return findEntry(items,[&](const Entry &e){return !key.empty() && folded(e.tag)==key;});
}
inline Tree *siblings(Tree &items, std::string_view id) {
    for(auto &entry:items) {
        if(entry.id==id) return &items;
        if(auto *found=siblings(entry.children,id)) return found;
    }
    return nullptr;
}
inline std::string itemPath(const Tree &items, std::string_view id) {
    for(const auto &entry:items) {
        if(entry.id==id) return entry.tag;
        auto child=itemPath(entry.children,id);
        if(!child.empty()) return entry.tag+":"+child;
    }
    return {};
}
inline void validate(const Tree &items, const std::set<std::string> &widgetCommands = {}) {
    std::set<std::string> ids, tags, shortcuts;
    auto visit=[&](auto &self,const Tree &nodes,unsigned depth)->void {
        for(const auto &e:nodes) {
            if(depth>32 || ids.size()>=8192) throw std::invalid_argument("Menu exceeds the supported depth or size.");
            if(e.id.find('\0')!=e.id.npos || e.label.find('\0')!=e.label.npos ||
                e.tag.find('\0')!=e.tag.npos || e.shortcut.find('\0')!=e.shortcut.npos)
                throw std::invalid_argument("Menu text cannot contain a null character.");
            if(e.id.empty() || !ids.insert(e.id).second) throw std::invalid_argument("Missing or duplicate menu item identity.");
            if(e.kind!=Kind::Submenu && !e.children.empty()) throw std::invalid_argument("Only submenus may contain items.");
            if(e.kind!=Kind::Separator) {
                auto key=folded(e.tag);
                if(key.empty() || key.find(':')!=key.npos || !tags.insert(key).second)
                    throw std::invalid_argument("Empty, duplicate or invalid menu tag: "+e.tag);
                if(trimmed(e.label).empty()) throw std::invalid_argument("A menu item needs a label.");
                if(key.starts_with("app_")!=(e.kind==Kind::Application) ||
                    (e.kind==Kind::Application && !applicationTag(key) && !widgetCommands.contains(key)))
                    throw std::invalid_argument("Unsupported or reserved application tag: "+e.tag);
            } else if(!e.tag.empty() || !e.shortcut.empty())
                throw std::invalid_argument("A separator cannot have a tag or shortcut.");
            if(!e.shortcut.empty() && !shortcuts.insert(folded(e.shortcut)).second)
                throw std::invalid_argument("Shortcut already used: "+e.shortcut);
            self(self,e.children,depth+1);
        }
    };
    visit(visit,items,1);
}
inline bool relocate(Tree &tree, const std::string &id, const std::string &target, Drop drop) {
    const auto *node=byId(tree,id);
    const auto *anchor=byId(tree,target);
    if(!node || !anchor || id==target || byId(node->children,target) ||
        (drop==Drop::Inside && anchor->kind!=Kind::Submenu)) return false;
    auto next=tree;
    auto *old=siblings(next,id);
    auto cursor=std::find_if(old->begin(),old->end(),[&](const auto &e){return e.id==id;});
    Entry moved=std::move(*cursor);
    old->erase(cursor);
    if(drop==Drop::Inside) byId(next,target)->children.push_back(std::move(moved));
    else {
        auto *dest=siblings(next,target);
        auto at=std::find_if(dest->begin(),dest->end(),[&](const auto &e){return e.id==target;});
        dest->insert(drop==Drop::After?std::next(at):at,std::move(moved));
    }
    validate(next);
    tree.swap(next);
    return true;
}
inline Tree preset(bool minimal) {
    if(minimal) {
        Entry operate{"operate","operate","Operate",{},Kind::Submenu};
        for(auto tag:{"APP_STOP","APP_CLOSE"})for(const auto &item:applicationItems)
            if(std::string_view(item.tag)==tag){
                auto command=item.entry();
                command.shortcut.clear();
                operate.children.push_back(std::move(command));
            }
        return {std::move(operate)};
    }
    Tree tree;
    for(const auto &item:applicationItems){
        if(tree.empty()||tree.back().id!=item.group)
            tree.push_back({item.group,item.group,item.category,{},Kind::Submenu});
        tree.back().children.push_back(item.entry());
    }
    return tree;
}
}
