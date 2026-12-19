#pragma once
#include <cassert>
#include <string>
#include <string_view>

#ifdef NDEBUG
#error Button contract tests require active assertions
#endif

namespace button_checks {
// Verify authored properties separately from defaults applied during rendering.
template<class Widget>
void indicator_source(const Widget& widget) {
    const auto& props = widget.properties;
    assert(props.at("state_text.false_text").as_string() == "Off");
    assert(props.at("state_text.true_text").as_string() == "On");
    assert(props.at("state_text.visible").as_bool());
    assert(props.at("interaction.read_only").as_bool());
    for (const auto* key : {"caption.style.font_size", "state_text.style.font_weight",
                            "style.state_face.border_width", "state_text.style.font_size"})
        assert(props.find(key) == props.end());
}

using View = std::string_view;
inline bool state(View widget, View label, bool active, bool button) {
    const View marker = button ? "<span class='button-state-overlay'" : "<span class='boolean-state-overlay'";
    const auto start = widget.find(marker);
    const auto end = widget.find('>', start);
    if (end == View::npos || widget.find(marker, end) != View::npos) return false;
    const auto close = widget.find("</span>", end);
    const auto tag = widget.substr(start, end-start);
    return close != View::npos && widget.substr(end+1, close-end-1) == label &&
        tag.find("data-frog-part='state_text'") != View::npos &&
        widget.substr(0,widget.find('>')).find(active ? "data-current-value='true'" :
                                                      "data-current-value='false'") != View::npos;
}

inline bool matches(View html, const std::string& id, bool pressed, bool indicated) {
    const auto start = html.find("<div class='frog-widget button-widget button-control'");
    const auto middle = html.find("<section class='frog-widget boolean-widget boolean-indicator'", start);
    const auto end = html.find("</section>", middle);
    if (end == View::npos) return false;
    const auto button = html.substr(start, middle-start);
    const auto indicator = html.substr(middle, end-middle);
    const auto tag = indicator.substr(0,indicator.find('>'));
    for (const auto* token : {"data-frog-fill-false='#ffffff'", "data-frog-fill-true='#4A8DBC'",
         "data-frog-text-false='Off'", "data-frog-text-true='On'", "aria-readonly='true'",
         "--boolean-text-font-size:18px;", "--boolean-text-font-weight:400;",
         "--boolean-caption-font-size:18px;", "--boolean-caption-font-weight:600;",
         "--boolean-caption-font-family:system-ui, Segoe UI, Arial, sans-serif;",
         "--boolean-state-face-border-width:1px;"})
        if (tag.find(token)==View::npos) return false;
    return button.find("data-widget-id='trigger_button'")!=View::npos &&
           tag.find("data-widget-id='"+id+"'")!=View::npos &&
           state(button,pressed?"ON":"OFF",pressed,true) &&
           state(indicator,indicated?"On":"Off",indicated,false);
}

inline void check(const std::string& html, const std::string& id, bool pressed, bool indicated) {
    assert(matches(html,id,pressed,indicated));
    assert(!matches(html,id,!pressed,indicated));
    assert(!matches(html,id,pressed,!indicated));
    auto wrong = html;
    const auto at = wrong.find(indicated?">On</span>":">Off</span>");
    assert(at!=std::string::npos);
    wrong[at+1]='X';
    assert(!matches(wrong,id,pressed,indicated));
}
} // namespace button_checks
