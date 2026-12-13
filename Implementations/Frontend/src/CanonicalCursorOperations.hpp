#pragma once
#include <array>
#include <string_view>
namespace frog::native_engine {
inline std::string_view canonicalMenuIdentity(std::string_view authored) {
    constexpr std::array<std::string_view,8> operations{
        "frog.studio.dialog.menu.current_frog_menubar.v1",
        "frog.studio.dialog.menu.get_menu_selection.v1",
        "frog.studio.dialog.menu.enable_menu_tracking.v1",
        "frog.studio.dialog.menu.insert_menu_items.v1",
        "frog.studio.dialog.menu.delete_menu_items.v1",
        "frog.studio.dialog.menu.get_menu_item_info.v1",
        "frog.studio.dialog.menu.set_menu_item_info.v1",
        "frog.studio.dialog.menu.get_menu_shortcut_info.v1"
    };
    if(authored.starts_with("frog.studio.")) authored.remove_prefix(12);
    for(auto op:operations) if(authored==op.substr(12,op.size()-15)) return op;
    return {};
}
inline std::string_view canonicalCursorIdentity(std::string_view authored) {
    constexpr std::array<std::string_view,5> operations{
        "frog.studio.dialog.cursor.create_cursor_from_file.v1","frog.studio.dialog.cursor.set_cursor.v1",
        "frog.studio.dialog.cursor.destroy_cursor.v1","frog.studio.dialog.cursor.set_busy.v1",
        "frog.studio.dialog.cursor.unset_busy.v1"
    };
    if(authored.starts_with("frog.studio."))authored.remove_prefix(12);
    for(const auto op:operations)if(authored==op.substr(12,op.size()-15))return op;
    return {};
}
}
