#pragma once
// Read-only projection of actual widget values into the Source value codec.
// No execution, Runtime carrier, UI window or LLVM dependency.
#include "frog_native_engine/FrogJson.hpp"
#include <optional>
#include <string>
#include <string_view>
namespace frog::native_engine {
struct WidgetInstance;
[[nodiscard]] std::optional<source::JsonValue> float80SourceValue(std::string_view lexical);
[[nodiscard]] std::optional<source::JsonValue>
typedWidgetSourceValue(const WidgetInstance &, std::string *error = nullptr);
// Internal execution evidence only. Keep the saved widget and readable Source unchanged.
[[nodiscard]] std::optional<source::JsonValue> packedSparseNumericWidgetValue(const WidgetInstance &);
} // namespace frog::native_engine
