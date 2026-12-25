#pragma once
#include "npc_variant.hpp"

// How one person looks, as a text another mod can keep and hand back (modmee_service.h). It comes from clips, so from strangers: a
// fixed order, every number checked, no names of files, nothing longer than `limit`. What Modmee holds on somebody is in it: their
// pieces, the body and face sliders, the size. By the model, and so not in it: own hair colours and the skin tone.
namespace modmee::person {
template <class Item> struct Look {
    uint64_t model = 0;
    uint32_t who = 0;  // 0: a person of the world; else which main character
    float size = 0;    // 0: as the model has them
    std::vector<Item> pieces;
    std::vector<std::pair<uint32_t, float>> controls;     // the body's
    std::vector<std::pair<std::string, float>> face;      // the face bones', by the slider's name
    bool operator==(const Look&) const = default;
    static constexpr size_t limit = 128 * 1024;
    static constexpr std::string_view head = "MMLOOK 1\n";

    static bool name_ok(std::string_view s)
    {
        return !s.empty() && s.size() < 40 && std::all_of(s.begin(), s.end(), [](char c) { return (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_'; });
    }
    bool valid() const
    {
        if (!model || !std::isfinite(size) || (size != 0 && (size < 0.7f || size > 1.3f)) || pieces.size() < 3 || pieces.size() > 255 || controls.size() > 2000 || face.size() > 200)
            return false;
        const auto number = [](float v) { return std::isfinite(v) && std::abs(v) <= 100.f; };
        if (std::any_of(pieces.begin(), pieces.end(), [](const Item& i) { return !i.h; }))
            return false;
        std::set<uint32_t> ids;
        std::set<std::string_view> names;
        return std::all_of(controls.begin(), controls.end(), [&](const auto& c) { return c.first && ids.insert(c.first).second && number(c.second); }) &&
               std::all_of(face.begin(), face.end(), [&](const auto& f) { return name_ok(f.first) && names.insert(f.first).second && number(f.second); });
    }
    std::string encode() const
    {
        if (!valid())
            return {};
        const auto bits = [](float v) { return npc::hex(std::bit_cast<uint32_t>(v)); };
        std::string s{head};
        s += "model " + npc::hex(model) + "\nwho " + npc::hex(who) + "\nsize " + bits(size) + "\n";
        for (const Item& i : pieces)
            s += "p " + npc::hex(i.h) + " " + npc::hex(i.v) + "\n";
        for (const auto& [id, v] : controls)
            s += "c " + npc::hex(id) + " " + bits(v) + "\n";
        for (const auto& [name, v] : face)
            s += "f " + name + " " + bits(v) + "\n";
        return s + "end " + npc::hex(npc::digest(s)) + "\n";
    }
    static bool decode(std::string_view data, Look& result)
    {
        if (data.size() > limit || !data.starts_with(head))
            return false;
        Look x;
        const auto number = [](std::string_view t, auto& v) {
            const char* last = t.data() + t.size();
            const auto r = std::from_chars(t.data(), last, v, 16);
            return !t.empty() && r.ec == std::errc{} && r.ptr == last;
        };
        for (auto rest = data.substr(head.size()); !rest.empty();) {
            const auto nl = rest.find('\n');
            if (nl == rest.npos || nl > 64)
                return false;
            const auto line = rest.substr(0, nl);
            rest.remove_prefix(nl + 1);
            const auto space = line.find(' ');
            if (space == line.npos)
                return false;
            const auto tag = line.substr(0, space), fields = line.substr(space + 1);
            uint32_t a = 0, b = 0;
            if (tag == "end") {
                // The same words again, letter for letter: nothing in another order, twice, or written another way.
                if (!rest.empty() || !x.valid() || x.encode() != data)
                    return false;
                return result = std::move(x), true;
            }
            if (tag == "model") {
                if (!number(fields, x.model))
                    return false;
            } else if (tag == "who") {
                if (!number(fields, x.who))
                    return false;
            } else if (tag == "size") {
                if (!number(fields, a))
                    return false;
                x.size = std::bit_cast<float>(a);
            } else {
                const auto sep = fields.find(' ');
                if (sep == fields.npos || !number(fields.substr(sep + 1), b))
                    return false;
                const auto first = fields.substr(0, sep);
                if (tag == "f" && x.face.size() < 200)
                    x.face.emplace_back(std::string(first), std::bit_cast<float>(b));
                else if (!number(first, a))
                    return false;
                else if (tag == "p" && x.pieces.size() < 255)
                    x.pieces.push_back({a, b});
                else if (tag == "c" && x.controls.size() < 2000)
                    x.controls.emplace_back(a, std::bit_cast<float>(b));
                else
                    return false;
            }
        }
        return false;
    }
};
}  // namespace modmee::person
