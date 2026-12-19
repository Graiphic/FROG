#pragma once
#include "CanonicalStructuredExecutionIr.hpp"
#include <functional>
#include <map>
namespace frog::native_engine::structured_ir {
// Private derivation scope. Independent readers, including FIR verification,
// do not install it. A fragment owns no frame, live port or widget value.
struct LeafFragment {
    const source::JsonValue *raw;
    CanonicalIrNode node;
};
struct Fragments {
    std::shared_ptr<const FrogSourceDocument> source;
    std::map<std::string,LeafFragment,std::less<>> leaves;
    std::size_t idLimit=0,visited=0,hits=0;
};
struct DerivationScope {
    inline static thread_local DerivationScope *current=nullptr;
    DerivationScope *outer=current;
    const Fragments *before;
    Fragments &after;
    std::function<void()> poll;
    DerivationScope(const Fragments *old,Fragments &next,std::function<void()> checkpoint)
        :before(old),after(next),poll(std::move(checkpoint)){current=this;}
    ~DerivationScope(){current=outer;}
    DerivationScope(const DerivationScope &)=delete;
};
inline constexpr std::string_view composedSourceProfile="frog.studio.composed-program@1";
[[nodiscard]] bool composed(const FrogSourceDocument &) noexcept;
// Another explicitly versioned admission profile of the same open FIR. The
// independent reader still rederives and compares every field against Source.
[[nodiscard]] std::optional<Draft> buildComposed(const FrogSourceDocument &,
    std::string_view,const CanonicalIrReadOptions &,std::vector<CanonicalIrDiagnostic> *);
}
