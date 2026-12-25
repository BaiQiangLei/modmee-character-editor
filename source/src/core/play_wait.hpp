#pragma once
#include <cstring>

// What F5 says while "Play as" waits for something (0.42.9, play_says_why): the reasons of bs_unsafe() (bodyswap.inc) as a sentence
// that tells you what to do. Each one fits on one line of the panel, because a language pack knows only whole sentences
// (tests/play_wait.py goes through both).
namespace modmee {
struct PlayWait {
    const char* why;  // as bs_unsafe() gives it
    const char* say;  // "" = no words: F5 itself is still closing
};
inline constexpr PlayWait PLAY_WAITS[] = {
    {"a weapon in hand", "Put your weapon away first"},
    {"aiming or the weapon wheel", "Stop aiming and close the weapon wheel first"},
    {"not on foot", "Get out of the vehicle first"},
    {"moving about (falling, swimming, jumping, climbing)", "Stand on solid ground first"},
    {"on the move", "Stand still for a moment"},
    {"not alive", "Waiting until you are back on your feet..."},
    {"an arrest", "Waiting until the arrest is over..."},
    {"the game saves", "Waiting for the game to finish saving..."},
    {"a cutscene", "Waiting for the cutscene to end..."},
    {"a switch of the game's", "Waiting for the game to switch characters..."},
    {"a look still going on", "Waiting for your look to finish loading..."},
    {"a loading or black screen", "Waiting for the game to finish loading..."},
    {"the editor", ""},
};
inline const char* play_wait(const char* why)
{
    if (!*why)
        return "";
    for (const PlayWait& w : PLAY_WAITS)
        if (!std::strcmp(w.why, why))
            return w.say;
    return "Waiting until you are free...";
}
// and after two minutes of it. "Waiting ..." would be untrue then.
inline const char* play_late(const char* said)
{
    return *said && std::strncmp(said, "Waiting", 7) ? said : "Import timed out. Try again.";
}
}
