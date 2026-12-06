#pragma once
#include "frog_native_engine/CanonicalDraftMigration.hpp"

namespace frog::native_engine {
struct FrogDraftDataView;
struct FrogDraftData;
struct DraftSubFrogExecutionInput;
struct DraftSubFrogExecutionProjection;
// Internal handoff from the draft reader. The tree and model must both be
// the validated result of reading the exact normalized root bytes.
DraftSubFrogExecutionProjection projectPreparedSubFrogExecution(
    const DraftSubFrogExecutionInput &, const source::JsonValue *normalizedRoot);
// Reuses the ordinary adapter's closed raw-field validators before immutable
// call specialization. The sole call key deferred is an actual frog_call.call.
// Supply the original parsed owners only after successful Type Def resolution
// on these bytes. The specialized execution view no longer carries the links.
[[nodiscard]] std::vector<CanonicalDraftMigrationDiagnostic> validateCanonicalSubFrogProjectionSource(
    std::string_view originalUtf8,FrogDraftDataView ,
    const FrogDraftData *verifiedTypeOwners = nullptr);
inline constexpr std::string_view canonicalComposedProgramProfile="frog.studio.composed-program@1";
// Pure source adaptation.  This is an extension of the existing draft adapter,
// not a second editable model, FIR representation or execution realization.
bool canonicalDraftNeedsComposition(const source::JsonValue &,const CanonicalDraftResolvedTypes *resolved=nullptr);
CanonicalDraftMigrationResult prepareCanonicalComposedDraftMigration(
    std::string_view originalUtf8,std::string_view originalUri,
    const CanonicalDraftResolvedTypes *);
}
