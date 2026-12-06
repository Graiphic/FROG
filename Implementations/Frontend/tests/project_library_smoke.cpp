// SPDX-License-Identifier: Apache-2.0
#include "frog_native_engine/ProjectLibrary.hpp"
#include <iostream>
#include <stdexcept>

namespace {
using namespace frog::native_engine;
using Kind = LibraryMemberKind;
using Scope = LibraryScope;
int checks;
void check(bool value, const char *expression, int line) {
    ++checks;
    if (!value) throw std::runtime_error(std::string(expression)+" (line "+std::to_string(line)+")");
}
#define CHECK(expression) check((expression), #expression, __LINE__)
void run() {
    ProjectLibrary lib{"calcul-a","Calcul A"};
    lib.description="Arithmetic"; lib.documentationUrl="docs/index.html"; lib.icon="icons/calcul.svg";
    lib.friends={"calcul-b"};
    const std::string source=R"({"format":"frog.document.draft","metadata":{ "note" : "hello" },"diagram":{"n":1.000e0},"front_panel":{}})";
    LibraryMember member;
    std::string why;
    CHECK(addLibraryMember(lib,{"folder","","Logic",Kind::Folder,Scope::NotSpecified},&why));
    CHECK(prepareLibraryMember(lib,"init","folder","../src/Init.frog","entry",source,member,&why));
    CHECK(member.name=="Init.frog" && member.targetId=="init" && member.exportId=="entry");
    CHECK(addLibraryMember(lib,member,&why));
    CHECK(readProjectLibrary(writeProjectLibrary(lib))==lib);
    CHECK(findLibraryExport(lib,"entry")->id==member.id);
    CHECK(libraryAllowsCall(lib,member,""));
    {
        auto locked = lib;
        locked.editLocked = true;
        CHECK(validateLibraryEdit(lib, locked, &why));
        CHECK(readProjectLibrary(writeProjectLibrary(locked)) == locked);
        CHECK(writeProjectLibrary(lib).find("edit_locked") == std::string::npos);
        CHECK(!readProjectLibrary(R"({"format":"frog.project.library","format_version":1,"id":"a","name":"A","version":"1","edit_locked":1,"members":[]})"));
        CHECK(libraryAllowsCall(locked, member, ""));
        auto prior = locked;
        CHECK(!addLibraryMember(locked,{"new-folder","","New",Kind::Folder,Scope::Public},&why));
        CHECK(!moveLibraryMember(locked,member.id,{},&why));
        CHECK(!removeLibraryMembers(locked,{member.id},&why));
        CHECK(prior == locked);
        auto changed = locked;
        findLibraryMember(changed,member.id)->scope = Scope::Private;
        CHECK(!validateLibraryEdit(locked,changed,&why));
        changed.editLocked = false;
        CHECK(!validateLibraryEdit(locked,changed,&why));
        CHECK(validateLibraryEdit(locked,lib,&why));
        auto privateLocked = locked;
        findLibraryMember(privateLocked,"folder")->scope = Scope::Private;
        CHECK(!libraryAllowsCall(privateLocked,member,""));
        CHECK(libraryAllowsCall(privateLocked,member,lib.id));
    }
    findLibraryMember(lib,member.id)->scope=Scope::Community;
    CHECK(libraryAllowsCall(lib,member,"calcul-a") && libraryAllowsCall(lib,member,"calcul-b"));
    CHECK(!libraryAllowsCall(lib,member,"other"));
    lib.friends.clear();
    CHECK(!libraryAllowsCall(*readProjectLibrary(writeProjectLibrary(lib)),member,"calcul-b"));
    findLibraryMember(lib,"folder")->scope=Scope::Private;
    CHECK(libraryEffectiveScope(lib,member).folderId=="folder");
    CHECK(!libraryAllowsCall(lib,member,"calcul-b") && libraryAllowsCall(lib,member,lib.id));
    CHECK(addLibraryMember(lib,{"sub","folder","Api",Kind::Folder,Scope::NotSpecified},&why));
    CHECK(moveLibraryMember(lib,"init","sub",&why));
    CHECK(libraryEffectiveScope(lib,*findLibraryMember(lib,"init")).scope==Scope::Private);
    // LabVIEW 20.0.1f1: an explicit outer folder controls an opposite inner folder.
    findLibraryMember(lib,"sub")->scope=Scope::Public;
    CHECK(libraryEffectiveScope(lib,*findLibraryMember(lib,"init")).scope==Scope::Private);
    findLibraryMember(lib,"folder")->scope=Scope::Public;
    findLibraryMember(lib,"sub")->scope=Scope::Private;
    CHECK(libraryEffectiveScope(lib,*findLibraryMember(lib,"init")).scope==Scope::Public);
    findLibraryMember(lib,"sub")->scope=Scope::NotSpecified;
    findLibraryMember(lib,"folder")->scope=Scope::NotSpecified;
    CHECK(libraryEffectiveScope(lib,*findLibraryMember(lib,"init")).scope==Scope::Community);
    findLibraryMember(lib,"init")->name="Display only";
    CHECK(findLibraryExport(lib,"entry")->path=="../src/Init.frog");
    const auto snapshot=lib;
    CHECK(!moveLibraryMember(lib,"folder","sub",&why) && lib==snapshot);
    CHECK(!removeLibraryMembers(lib,{"sub","unknown"},&why) && lib==snapshot);
    CHECK(!addLibraryMember(lib,member,&why) && lib==snapshot);
    auto other=member; other.id="other"; other.exportId="different"; other.path="upper/Init.frog";
    CHECK(!addLibraryMember(lib,other,&why) && lib==snapshot);
    CHECK(removeLibraryMembers(lib,{"folder","init"},&why) && lib.members.empty());
    lib=snapshot;
    const LibraryMembership a{lib.id,"init","../definitions/Calcul.frlib"};
    const LibraryMembership b{"calcul-b","init-b","CalculB.frlib"};
    auto marked=setLibraryMembership(source,a,&why);
    CHECK(marked && marked->find(R"("diagram":{"n":1.000e0},"front_panel":{})")!=marked->npos);
    std::optional<LibraryMembership> owner;
    CHECK(readLibraryMembership(*marked,owner,&why) && owner==a);
    CHECK(setLibraryMembership(*marked,a)==marked);
    CHECK(!setLibraryMembership(*marked,b,&why) && why.find(lib.id)!=why.npos);
    CHECK(setLibraryMembership(*marked,std::nullopt)==source);
    CHECK(!prepareLibraryMember(ProjectLibrary{"calcul-b","B"},"init-b","","Init.frog","other",*marked,other,&why));
    CHECK(!prepareLibraryMember(lib,"bad","","C:/elsewhere.frog","",source,other,&why));
    for (auto raw : {R"({"format":"frog.document.draft"})",R"({"spec_version":"0.1","metadata":{},"diagram":{}})",
         R"({"format":"frog.class","id":"class1"})",R"({"format":"frog.type_definition.draft","id":"type1"})"}) {
        auto edit=setLibraryMembership(raw,a);
        CHECK(edit && readLibraryMembership(*edit,owner) && owner==a);
        auto detached=setLibraryMembership(*edit,std::nullopt);
        CHECK(detached && readLibraryMembership(*detached,owner) && !owner);
    }
    const std::string klass=R"({"format":"frog.class","id":"motor","methods":[{"id":"start"}]})";
    CHECK(prepareLibraryMember(lib,"mclass","","Motor.fclass","",klass,other,&why));
    CHECK(other.kind==Kind::Class && other.targetId=="motor" && other.exportId.empty());
    CHECK(!prepareLibraryMember(lib,"method","","start.frog","",R"({"format":"frog.document.draft","class_member":{"class_id":"motor"}})",other,&why));
    auto res=other;
    CHECK(prepareLibraryMember(lib,"icon","","shared/icon.svg","","svg",res,&why) && res.kind==Kind::Resource);
    CHECK(prepareLibraryMember(ProjectLibrary{"calcul-b","B"},"icon2","","shared/icon.svg","","svg",res,&why));
    ProjectLibrary child{"child","Child"};
    CHECK(prepareLibraryMember(lib,"sub-lib","","other.frlib","",writeProjectLibrary(child),other,&why));
    CHECK(addLibraryMember(lib,other,&why));
    CHECK(validateLibraryClosure(lib,[&](const auto &,const auto &){return child;},&why));
    CHECK(!validateLibraryClosure(lib,{},&why));
    child.owner=b;
    CHECK(!validateLibraryClosure(lib,[&](const auto &,const auto &){return child;},&why));
    child.owner.reset();
    CHECK(addLibraryMember(child,{"parent","","Parent",Kind::Library,Scope::Public,"parent.frlib",lib.id},&why));
    CHECK(!validateLibraryClosure(lib,[&](const auto &,const LibraryMember &m){return m.targetId==child.id?child:lib;},&why));
    CHECK(!readProjectLibrary(R"({"format":"frog.project.library","format_version":2})",&why));
    auto malformed=setLibraryMembership(source,LibraryMembership{"a","b","C:/abs.frlib"},&why);
    CHECK(!malformed);
}
}
int main() {
    try { run(); std::cout << checks << " library model checks passed\n"; return 0; }
    catch (const std::exception &e) { std::cerr << e.what() << '\n'; return 1; }
}
