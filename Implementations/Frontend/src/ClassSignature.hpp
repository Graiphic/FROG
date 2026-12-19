// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "frog_native_engine/ClassProgram.hpp"
#include "frog_native_engine/DraftInterfaceInspection.hpp"

namespace frog::native_engine::class_detail {
// Capture provenance before inspecting contracts. In particular a historical
// port table must not reject an override before the two members are loaded.
CapturedClassHierarchy declarations(std::span<const ClassDependencyRoot>,
    const DraftDependencyResolver &, ClassDefinitions &);
bool projectConnector(ClassMethod &, const std::string &owner, const FrogDraftData &,
    const FrogDraftInterfaceInspection &, std::string &error);
}
