#pragma once
// Where a page of Custom clothing opens (page_scroll=1). The wardrobe's own settings stand above its rows, so the list of
// files and the numbers of a fit began in the lower half of the panel, or below it.
#include "gs_ui.hpp"

namespace mgs::ui {
struct Aim {
    int top = -1;        // the row that stands at the upper edge
    int pick = -1;       // the row that is chosen
    bool there = true;   // what the page is about is on it; false: its folder is still being read
};
// rows: the whole page as F5 shows it; first: the studio's first row in it.
template <class R> Aim aim(const Studio& s, const std::vector<R>& rows, int first)
{
    const int n = int(rows.size());
    Aim a{first, first, true};
    if (s.page == Page::Browse) {  // the first file or folder, with two rows above it: there are more places up there
        for (int i = first; i < n; ++i)
            if (rows[i].kind == 6 && rows[i].act == Item && rows[i].arg >= 0)
                return {std::max(first, i - 2), i, true};
        a.there = !s.looking();
    } else if (s.page == Page::Adjust) {  // the numbers, and above them the picture that shows what they do
        for (int i = first; i < n; ++i) {
            if (rows[i].kind == 4 && rows[i].pic == PREVIEW_PIC)
                a.top = i;
            if (rows[i].kind == 1 && rows[i].act == Slider && rows[i].arg == 0) {
                a.pick = i;
                return a;
            }
        }
    }
    for (int i = first; i < n; ++i)  // words are never the chosen row
        if (rows[i].kind != 2 && rows[i].kind != 3 && rows[i].kind != 4) {
            a.pick = i;
            break;
        }
    return a;
}
struct Opening : Aim {
    std::string key;      // the page that was opened here, and in a folder the part of its list
    uint32_t top_no = 0;  // the menu's count of pages at that time: another page may have come since
    static std::string key_of(const Studio& s)
    {
        std::string k = std::to_string(int(s.page));
        if (s.page == Page::Browse)
            k += "|" + std::to_string(int(s.browsing)) + "|" + u8(s.folder) + "|" + std::to_string(s.first_item);
        return k;
    }
    // sel: the row that is chosen now. True: another page, or its list has come and the player has not moved since.
    template <class R> bool turn(const Studio& s, const std::vector<R>& rows, int first, int sel)
    {
        const std::string now = key_of(s);
        if (now == key && (there || sel != pick)) {
            there = true;
            return false;
        }
        const Aim a = aim(s, rows, first);
        const bool same = now == key && a.top == top && a.pick == pick;
        static_cast<Aim&>(*this) = a, key = now;
        return !same;
    }
    void seen(const Studio& s, int sel) { key = key_of(s), pick = sel, top = -1, there = true; }
};
}  // namespace mgs::ui
