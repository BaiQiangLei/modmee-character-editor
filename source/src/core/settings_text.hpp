#pragma once
// modmee.ini as the text Modmee works with. Windows PowerShell writes UTF-16 with > and Out-File, and with >> even behind
// the plain lines that are there already; so did the old Notepad's "Unicode". Two bytes a letter, every other one zero:
// Modmee found no setting in that. A line added so did nothing, a file saved so meant default settings for everything, and
// the next change in F5 then wrote a file with little else in it. Here such lines become plain ones (UTF-8), a mark in front
// of the first line and stray zero bytes go, and every other byte stays as it is.
#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <string>
#include <utility>
namespace modmee {
inline void settings_text(std::string& t)
{
    const auto at = [&](std::size_t i) { return static_cast<std::uint32_t>(static_cast<unsigned char>(t[i])); };
    const bool little = t.size() > 1 && at(0) == 0xFF && at(1) == 0xFE, big = t.size() > 1 && at(0) == 0xFE && at(1) == 0xFF;
    if (t.find('\0') == std::string::npos) {  // no line of that kind
        t.erase(0, little || big ? 2 : t.starts_with("\xEF\xBB\xBF") ? 3 : 0);
        return;
    }
    std::string out;
    const auto letter = [&](std::uint32_t c) {
        const auto put = [&](std::uint32_t b) { out += static_cast<char>(b); };
        if (c < 0x80) put(c);
        else if (c < 0x800) put(0xC0 | c >> 6), put(0x80 | (c & 63));
        else if (c < 0x10000) put(0xE0 | c >> 12), put(0x80 | (c >> 6 & 63)), put(0x80 | (c & 63));
        else put(0xF0 | c >> 18), put(0x80 | (c >> 12 & 63)), put(0x80 | (c >> 6 & 63)), put(0x80 | (c & 63));
    };
    // Every line by itself: a setting begins with a plain letter, so its first two bytes say which kind the line is.
    for (std::size_t i = little || big ? 2 : t.starts_with("\xEF\xBB\xBF") ? 3 : 0, first = i; i < t.size();) {
        const bool pair = i + 1 < t.size();
        const bool lo = pair && ((little && i == first) || (at(i) && !at(i + 1))), hi = pair && !lo && ((big && i == first) || (!at(i) && at(i + 1)));
        if (!lo && !hi) {
            const std::size_t end = std::min(t.find('\n', i), t.size() - 1) + 1;
            out.append(t, i, end - i), i = end;
            continue;
        }
        const auto unit = [&](std::size_t k) { return lo ? at(k) | at(k + 1) << 8 : at(k) << 8 | at(k + 1); };
        std::uint32_t c = 0;
        for (; c != '\n' && i + 1 < t.size(); i += 2) {
            c = unit(i);
            if (c >= 0xD800 && c < 0xDC00 && i + 3 < t.size() && unit(i + 2) >= 0xDC00 && unit(i + 2) < 0xE000)
                c = 0x10000 + ((c - 0xD800) << 10) + (unit(i + 2) - 0xDC00), i += 2;
            letter(c >= 0xD800 && c < 0xE000 ? 0xFFFD : c);  // (half a letter)
        }
        if (c != '\n')
            i = t.size();  // (the end, perhaps with half a letter)
    }
    std::erase(out, '\0');
    t = std::move(out);
}
}
