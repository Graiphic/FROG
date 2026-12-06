#pragma once

#include <cstdint>
#include <optional>
#include <string_view>
#include <variant>

namespace frog::sdk {

// These values use the terminal's declared type. The two markers represent
// an empty Path and the canonical neutral Error cluster respectively.
struct EmptyFilePath {};
struct NoFileError {};
using FileTerminalDefault = std::variant<std::string_view, std::int64_t, bool, EmptyFilePath, NoFileError>;
inline constexpr std::string_view spreadsheetDelimiter = "\t";

constexpr std::optional<FileTerminalDefault> spreadsheetTerminalDefault(std::string_view catalog,
    std::string_view elementType, std::string_view port) noexcept {
    if (catalog.starts_with("frog.studio.")) catalog.remove_prefix(12);
    const bool read = catalog == "file.spreadsheet_read";
    const bool importedWrite = catalog == "file.labview_spreadsheet_write";
    if (!read && !importedWrite && catalog != "file.spreadsheet_write") return {};
    if (port == "path") return EmptyFilePath{};
    if (port == "error_in") return NoFileError{};
    if (port == "delimiter") return spreadsheetDelimiter;
    if (port == "format") {
        if (importedWrite || elementType == "f64") return std::string_view{"%.3f"};
        if (elementType == "i64") return std::string_view{"%d"};
        if (elementType == "string") return std::string_view{"%s"};
        return {};
    }
    if (port == "transpose" || (!read && port == "append")) return false;
    if (read && port == "count") return std::int64_t{-1};
    if (read && (port == "offset" || port == "max_chars")) return std::int64_t{0};
    return {};
}

} // namespace frog::sdk
