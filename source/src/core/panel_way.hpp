#pragma once
// Which way F5's picture is drawn and gets to the screen. What is known goes in, the way and the reason come out; nothing of Windows
// here (tests/panel_way.py tries every combination).
#include <cstdint>
namespace modmee::way {
enum class Drawn : uint8_t {
    AsBefore,  // every picture whole, copied back from the graphics card, compared and handed to Windows (0.42.7)
    BySteps,   // the same, but only what differs is drawn at all (panel_tape)
    Direct,    // what differs is drawn into a surface Windows puts on the screen itself, nothing is copied back (panel_direct)
};
// Everything has to be true. What nobody found out stays false, and then it is drawn as before.
struct Facts {
    bool steps_on = false;     // the switch panel_tape
    bool direct_on = false;    // the switch panel_direct
    bool calls_known = false;  // no picture had a call the list of steps does not know
    bool points = false;       // a point of the picture is a point of the screen (96 dpi for Direct2D)
    bool windows = false;      // Windows itself, not Wine: there only the old ways were seen by anybody
    bool own_points = false;   // every point has a see-through-ness of its own (not panel_plain, asked for or put there by panel_says)
    bool card = false;         // the graphics card draws (not panel_software)
    bool functions = false;    // this Windows has the functions the direct way needs
    bool healthy = false;      // no call was refused since F5 opened, and fewer than three times in this run
    bool shared = false;       // the game does not have the screen for itself alone (real full screen)
    bool here = false;         // it is this PC's screen (no remote session)
};
struct Choice {
    Drawn way = Drawn::AsBefore;
    const char* why = nullptr;  // a switch is on, but this stands against it
};
constexpr Choice choose(const Facts& f)
{
    if (!f.steps_on && !f.direct_on)
        return {};
    if (!f.calls_known)
        return {Drawn::AsBefore, "a picture had a step it does not know"};
    if (!f.points)
        return {Drawn::AsBefore, "Windows enlarges this window"};
    if (!f.windows)
        return {Drawn::AsBefore, "this runs on Wine"};
    if (!f.own_points)
        return {Drawn::AsBefore, "panel_plain is on"};
    const Drawn other = f.steps_on ? Drawn::BySteps : Drawn::AsBefore;
    if (!f.direct_on)
        return {other, nullptr};
    if (!f.card)
        return {other, "panel_software is on"};
    if (!f.functions)
        return {other, "this Windows does not have it"};
    if (!f.healthy)
        return {other, "Windows refused a call"};
    if (!f.shared)
        return {other, "the game has the screen for itself (real full screen)"};
    if (!f.here)
        return {other, "this is a remote session"};
    return {Drawn::Direct, nullptr};
}
}  // namespace modmee::way
