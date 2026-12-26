#pragma once

#include "frog/sdk/file_terminal_defaults.hpp"

#include <string>

namespace frog::sdk {

using CatalogTerminalValue = FileTerminalDefault;

enum class TerminalDefaultRule {
    ArrayImplicitIndices,
    AppendToArray,
    DeleteFromEnd,
    DeleteOneKeepScalar,
    RemainingArray,
    RemainingString,
    SplitAtOffset,
    BundleNewOrReplace,
    InitialFeedbackValue,
    VariantAttributePrototype,
    AppendToEmptyPath,
    FormatArgumentsByType,
    ScanUsingPrototypes,
    MinimumTextWidth,
    ReplacementLength,
    StartOrCurrentFilePosition,
    OneLineOrToEndOfFile,
    CurrentTime,
    AllVariantAttributes,
};

constexpr std::string_view terminalDefaultCatalog(std::string_view catalog) noexcept {
    constexpr std::string_view prefix = "frog.studio.";
    if (catalog.starts_with(prefix)) catalog.remove_prefix(prefix.size());
    return catalog;
}

constexpr std::int64_t filePositionOrigin(bool hasOffset) noexcept { return hasOffset ? 0 : 2; }
constexpr std::int64_t fileTextReadCount(bool readLines) noexcept { return readLines ? 1 : -1; }

inline constexpr double optimizationAccuracy = 1e-8;
constexpr std::optional<double> optimizationRealDefault(std::string_view catalog, std::string_view port) noexcept {
    catalog = terminalDefaultCatalog(catalog);
    if (!catalog.starts_with("math.optimization.")) return {};
    if (port == "accuracy") return optimizationAccuracy;
    if ((catalog == "math.optimization.brent" || catalog == "math.optimization.golden") &&
        (port == "a" || port == "b" || port == "c")) return 0.;
    if (catalog == "math.optimization.minima_1d" || catalog == "math.optimization.chebyshev") {
        if (port == "start") return 0.;
        if (port == "end") return 1.;
    }
    return {};
}

constexpr std::optional<TerminalDefaultRule> catalogTerminalDefaultRule(std::string_view catalog,
    std::string_view port) noexcept {
    catalog = terminalDefaultCatalog(catalog);
    const bool index = port == "index" || port.starts_with("index:");
    if (catalog == "array.index" && index) return TerminalDefaultRule::ArrayImplicitIndices;
    if (catalog == "array.insert" && index) return TerminalDefaultRule::AppendToArray;
    if (catalog == "array.delete") {
        if (index) return TerminalDefaultRule::DeleteFromEnd;
        if (port == "length") return TerminalDefaultRule::DeleteOneKeepScalar;
    }
    if (catalog == "array.subset" && (port == "length" || port.starts_with("length:")))
        return TerminalDefaultRule::RemainingArray;
    if (catalog == "string.subset" && port == "length") return TerminalDefaultRule::RemainingString;
    if (catalog == "string.search_split" && port == "search_string") return TerminalDefaultRule::SplitAtOffset;
    if (catalog == "cluster.bundle" && port == "cluster") return TerminalDefaultRule::BundleNewOrReplace;
    if (catalog == "structures.feedback_node" && port == "initial_value") return TerminalDefaultRule::InitialFeedbackValue;
    if (catalog == "variant.get_attribute" && port == "default_value") return TerminalDefaultRule::VariantAttributePrototype;
    if (catalog == "path.compose" && port == "base_path") return TerminalDefaultRule::AppendToEmptyPath;
    if (catalog == "string.conversion.format_into_string" && port == "format_string")
        return TerminalDefaultRule::FormatArgumentsByType;
    if (catalog == "string.conversion.scan_from_string" && port == "format_string")
        return TerminalDefaultRule::ScanUsingPrototypes;
    if (catalog.starts_with("string.conversion.number_to_") && port == "width")
        return TerminalDefaultRule::MinimumTextWidth;
    if (catalog == "string.replace_substring" && port == "length") return TerminalDefaultRule::ReplacementLength;
    if (catalog == "file.set_position" && port == "origin") return TerminalDefaultRule::StartOrCurrentFilePosition;
    if (catalog == "file.text_read" && port == "count") return TerminalDefaultRule::OneLineOrToEndOfFile;
    if (port == "time_stamp" && (catalog == "timestamp.format_date_time" ||
        catalog == "timestamp.get_date_time_string" || catalog == "timestamp.to_date_time")) return TerminalDefaultRule::CurrentTime;
    if (port == "name" && catalog == "variant.get_attribute") return TerminalDefaultRule::AllVariantAttributes;
    return {};
}

constexpr std::optional<CatalogTerminalValue> catalogTerminalDefault(std::string_view catalog,
    std::string_view port, std::string_view elementType = {}) noexcept {
    catalog = terminalDefaultCatalog(catalog);
    if (catalog == "string.search_split" && port == "offset") return std::int64_t{0};
    if (catalog == "dialog.events.generate_user_event" && port == "priority") return std::int64_t{1};
    if (catalog == "dialog.events.flush_event_queue" && port == "keep_most_recent") return std::int64_t{0};
    if (catalog == "path.compose" && port == "base_path") return EmptyFilePath{};
    if (catalog.starts_with("string.conversion.number_to_") && port == "width") return std::int64_t{0};
    if ((catalog == "string.conversion.flatten_to_string" || catalog == "string.conversion.unflatten_from_string")) {
        if (port == "byte_order") return std::int64_t{0};
        if (port == "includes_size" || port == "prepend_size") return true;
    }
    if (catalog == "string.conversion.format_value" && port == "initial_string") return std::string_view{};
    if (port == "error_in" && (catalog.starts_with("variant.data_type_analysis.") ||
        catalog.starts_with("math.formula.") || catalog.starts_with("dialog.events.") ||
        catalog.starts_with("connectivity.") || catalog == "error.build_cluster" ||
        catalog == "path.compare" || catalog == "path.generate_temporary_file" || catalog == "path.get_file_extension" ||
        catalog == "string.conversion.flatten_to_string" || catalog == "string.conversion.unflatten_from_string" ||
        catalog == "string.conversion.flatten_to_json" || catalog == "string.conversion.unflatten_from_json"))
        return NoFileError{};
    if (catalog.starts_with("file.")) {
        if (catalog == "file.read_image" && port == "path") return EmptyFilePath{};
        if ((catalog == "file.open" && (port == "operation" || port == "access")) ||
            (catalog == "file.deny_access" && port == "mode") ||
            (catalog == "file.binary_read_preallocated" && port == "byte_order")) return std::int64_t{0};
        if (catalog == "file.set_type_creator" && (port == "type" || port == "creator")) return std::string_view{};
        if (port == "prompt") {
            if (catalog == "file.text_read") return std::string_view{"Open existing file"};
            if (catalog == "file.text_write") return std::string_view{"Choose or enter file path"};
            if (catalog == "file.move") return std::string_view{"Choose or enter target path for move"};
            if (catalog == "file.copy") return std::string_view{"Choose or enter target path for copy"};
            if (catalog == "file.delete") return std::string_view{"Delete"};
        }
        if (catalog == "file.set_position" && port == "offset") return std::int64_t{0};
        if (catalog == "file.create_incrementing" && port == "suffix_format") return std::string_view{" (%d)"};
        if ((catalog == "file.create_incrementing" || catalog == "file.open") && port == "disable_buffering") return false;
        if ((catalog == "file.copy" || catalog == "file.move") && port == "overwrite") return false;
        if (catalog == "file.delete" && (port == "confirm" || port == "entire_hierarchy")) return false;
        if ((catalog == "file.recursive_list" || catalog == "file.labview_recursive_list") &&
            (port == "continue_on_error" || port == "include_llb")) return false;
        if ((catalog == "file.write_xml" || catalog == "file.labview_xml_write") && port == "standalone") return true;
        return spreadsheetTerminalDefault(catalog, elementType, port);
    }
    if ((catalog == "array.subset" && (port == "index" || port.starts_with("index:"))) ||
        ((catalog == "array.search_1d" || catalog == "array.threshold_1d") && port == "start_index"))
        return std::int64_t{0};
    if (catalog == "array.conversion.spreadsheet_string_to_array" || catalog == "array.conversion.array_to_spreadsheet_string" ||
        catalog == "string.conversion.spreadsheet_string_to_array" || catalog == "string.conversion.array_to_spreadsheet_string") {
        if (port == "delimiter") return spreadsheetDelimiter;
    }
    if (catalog == "string.subset" || catalog == "string.replace_substring") {
        if (port == "offset") return std::int64_t{0};
        if (catalog == "string.replace_substring" && port == "substring") return std::string_view{};
    }
    const bool match = catalog == "string.match_pattern" || catalog == "string.match_regular_expression";
    const bool replace = catalog == "string.search_replace" || catalog == "string.search_replace_pattern" ||
        catalog == "string.search_replace_regular_expression";
    const bool fullRegex = catalog == "string.match_regular_expression" || catalog == "string.search_replace_regular_expression";
    if ((match || replace || catalog == "string.scan_tokens") && port == "offset") return std::int64_t{0};
    if ((fullRegex || catalog == "string.search_replace") && port == "ignore_case") return false;
    if (fullRegex && port == "multiline") return false;
    if (replace && port == "replace_all") return false;
    if ((replace && port == "replace_string") || (catalog == "string.search_replace_pattern" && port == "regular_expression"))
        return std::string_view{};
    if ((fullRegex || catalog == "string.search_replace") && port == "error_in") return NoFileError{};
    if (catalog == "string.scan_tokens" && port == "allow_empty_tokens") return false;
    if ((catalog == "string.append_true_false" && port == "value") ||
        (catalog == "string.append_multiline" && port == "initial_string")) return std::string_view{};
    if ((catalog == "string.conversion.string_array_to_delimited_string" ||
        catalog == "string.conversion.delimited_string_to_string_array") && port == "delimiter") return spreadsheetDelimiter;
    const bool formatReal = catalog == "string.conversion.number_to_fractional_string" ||
        catalog == "string.conversion.number_to_exponential_string" || catalog == "string.conversion.number_to_engineering_string";
    const bool parseReal = catalog == "string.conversion.floating_string_to_number";
    if (formatReal && port == "precision") return std::int64_t{6};
    if ((formatReal || parseReal) && port == "use_system_decimal_point") return true;
    if ((parseReal || catalog == "string.conversion.decimal_string_to_number" ||
        catalog == "string.conversion.hex_string_to_number" || catalog == "string.conversion.octal_string_to_number") &&
        port == "offset") return std::int64_t{0};
    if (catalog == "string.conversion.scan_from_string" && port == "initial_scan_location") return std::int64_t{0};
    if (catalog == "timestamp.format_date_time" && port == "time_format_string") return std::string_view{"%c"};
    if (catalog == "timestamp.get_date_time_string" && port == "date_format") return std::int64_t{0};
    if ((catalog == "timestamp.format_date_time" && port == "utc_format") ||
        (catalog == "timestamp.get_date_time_string" && port == "want_seconds") ||
        (catalog == "timestamp.to_date_time" && port == "to_utc") ||
        (catalog == "timestamp.from_date_time" && port == "is_utc")) return false;
    if (catalog == "variant.delete_attribute" && port == "name") return std::string_view{};
    if ((catalog == "path.from_string_array" || catalog == "string.conversion.string_array_to_path") && port == "relative") return false;
    if (catalog == "path.generate_temporary_file" && port == "extension") return std::string_view{"tmp"};
    if (catalog == "error.clear_cluster" && port == "specific_code") return std::int64_t{0};

    constexpr std::string_view synchronization = "synchronization.";
    if (!catalog.starts_with(synchronization)) return {};
    catalog.remove_prefix(synchronization.size());
    const bool create = catalog == "queue.obtain" || catalog == "notifier.obtain" || catalog == "semaphore.obtain";
    const bool notifierWait = catalog == "notifier.wait" || catalog == "notifier.wait_multiple" ||
        catalog == "notifier.wait_history" || catalog == "notifier.wait_multiple_history";
    if (create && port == "create_if_not_found") return true;
    if ((create || catalog == "rendezvous.create") && port == "name") return std::string_view{};
    if (port == "timeout_ms" && (catalog == "queue.enqueue" || catalog == "queue.preview" || catalog == "queue.dequeue" ||
        notifierWait || catalog == "semaphore.acquire" || catalog == "rendezvous.wait" || catalog == "occurrences.wait"))
        return std::int64_t{-1};
    if (port == "ignore_previous" && (notifierWait || catalog == "occurrences.wait")) return !notifierWait;
    if (port == "force_destroy" && (catalog == "queue.release" || catalog == "notifier.release" ||
        catalog == "semaphore.release_reference")) return false;
    if (catalog == "queue.obtain" && port == "max_size") return std::int64_t{-1};
    if (catalog == "queue.status" && port == "return_elements") return false;
    if (catalog == "queue.enqueue" && port == "at_front") return false;
    if (catalog == "semaphore.obtain" && port == "size") return std::int64_t{1};
    if (catalog == "rendezvous.create" && port == "size") return std::int64_t{2};
    if (catalog == "rendezvous.create" && port == "return_existing") return false;
    if (catalog == "rendezvous.resize" && port == "size_change") return std::int64_t{0};
    if (port == "error_in" && (catalog.starts_with("queue.") || catalog.starts_with("notifier.") ||
        catalog.starts_with("semaphore.") || catalog.starts_with("rendezvous.")) &&
        !catalog.ends_with(".not_a_semaphore") && !catalog.ends_with(".not_a_rendezvous")) return NoFileError{};
    return {};
}

template<class T>
constexpr T catalogDefaultAs(std::string_view catalog, std::string_view port) {
    return std::get<T>(catalogTerminalDefault(catalog, port).value());
}

inline std::optional<std::string> terminalDefaultText(const CatalogTerminalValue &value) {
    if (const auto *text = std::get_if<std::string_view>(&value)) return std::string(*text);
    if (const auto *number = std::get_if<std::int64_t>(&value)) return std::to_string(*number);
    if (const auto *flag = std::get_if<bool>(&value)) return *flag ? "true" : "false";
    if (std::holds_alternative<EmptyFilePath>(value)) return std::string{};
    return {};
}

} // namespace frog::sdk
