#!/usr/bin/env python3
"""Which of the game's scripts Modmee's turns come from (core/script_share.hpp): the counting alone, as it stands.

F5's model can only be touched from the script that made it, so that has to be one that runs, and F5 has to notice when it has
gone to sleep. Here the turns are made up picture by picture, in the shapes players' logs show. The code of F5 around it:
script_moves.py.
"""
import pathlib
import subprocess
import sys
import tempfile

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parents[1])
code = r"""
#include "core/script_share.hpp"
#include <cstdio>
#include <vector>
using namespace script_share;
constexpr uintptr_t A = 0xA1, B = 0xB1, C = 0xC1;
int checks = 0, wrong = 0;
const char* scene = "";
#define WANT(x) (++checks, (x) ? 0 : (++wrong, printf("WRONG %s: %s (line %d)\n", scene, #x, __LINE__)))
struct World {
    Turns turns;
    Left left;
    double now = 100;
    int picture = 0;
    uintptr_t mute = 0;  // cannot make a person
    // `lead` has the picture, `other` every n-th
    void runs(double seconds, uintptr_t lead, uintptr_t other, int nth, double fps = 60)
    {
        for (int i = 0; i < int(seconds * fps + 0.5); ++i) {
            now += 1 / fps;
            const uintptr_t s = ++picture % nth ? lead : other;
            turns.note(now, s, s && s != mute);
        }
    }
    bool best(uintptr_t s) { return script_share::best(turns, left, now, s, s && s != mute); }
    bool worst(uintptr_t s) { return script_share::worst(turns, now, s, s && s != mute); }
    bool asleep(uintptr_t s, double stands = 60) { return script_share::asleep(turns.last(now, s), stands); }
};
int main()
{
    {
        scene = "counting";
        World w;
        WANT(w.turns.last(w.now, A).all == 0 && w.turns.last(w.now, A).still == Turns::SPAN);
        w.runs(10, A, B, 4);
        const auto a = w.turns.last(w.now, A), b = w.turns.last(w.now, B);
        WANT(a.all >= 119 && a.all <= 121 && a.own >= 89 && a.own <= 91 && a.other == B && a.had >= 29 && a.had <= 31);
        WANT(b.other == A && a.own + b.own == a.all);
        WANT(a.still < 0.05 && b.still > 0.05 && b.still < 0.09);
        w.now += 1.5;  // the game stands still
        WANT(w.turns.last(w.now, A).still >= 1.5 && w.turns.last(w.now, A).all < 32);
        w.now += 1;
        WANT(w.turns.last(w.now, A).all == 0);
        w.runs(3, A, B, 4, 1000);  // more turns than are kept: nothing breaks
        WANT(w.turns.last(w.now, A).all == 512 || w.turns.last(w.now, A).all == 511);
    }
    {
        scene = "the script with the most turns makes it";
        World w;
        w.runs(5, A, B, 3);
        WANT(w.best(A) && !w.best(B) && !w.best(C) && !w.best(0));
        w.mute = A;  // it cannot make a person
        w.runs(3, A, B, 3);
        WANT(!w.best(A) && w.best(B));
    }
    {
        scene = "only the last two seconds count";
        World w;
        w.runs(60, A, B, 20);
        WANT(w.best(A));
        w.runs(1.2, B, A, 20);  // A went to sleep a moment ago
        WANT(w.best(B) && !w.best(A));
    }
    {
        scene = "one that has left F5 waiting before";
        World w;
        w.left.note(A);
        WANT(w.left.times(A) == 1 && w.left.times(B) == 0);
        w.runs(5, A, B, 3);  // two thirds against one: the other one makes it
        WANT(w.best(B) && !w.best(A));
        w.runs(5, A, B, 12);  // hardly anybody else runs: it is taken all the same
        WANT(w.best(A) && !w.best(B));
        w.left.note(B);  // both have: the most turns again
        w.runs(5, A, B, 3);
        WANT(w.best(A) && !w.best(B));
        for (uintptr_t s = 0x1000; s < 0x1020; ++s) w.left.note(s);  // more scripts than there is room for
        WANT(w.left.times(0x101f) == 1 && w.left.times(0) == 0);
    }
    {
        scene = "one that F5 was quick on before";
        World w;
        w.left.quick(A);
        WANT(w.left.times(A) == 0 && w.left.worth(A) > w.left.worth(B) && w.left.worth(B) == w.left.worth(0));
        w.runs(5, B, A, 100), w.runs(5, B, A, 5);  // it has a fifth of the turns: too few
        WANT(w.best(B) && !w.best(A));
        for (int i = 0; i < 100; ++i) w.runs(2 / 60., B, B, 9), w.runs(2 / 60., A, A, 9), w.runs(1 / 60., B, B, 9);  // two of five
        WANT(w.best(A) && !w.best(B));
        w.left.note(A);  // and then it left F5 waiting: that counts, whatever it did before
        WANT(w.left.times(A) == 1 && w.left.worth(A) < w.left.worth(B) && w.best(B) && !w.best(A));
        w.left.quick(A);
        WANT(w.left.times(A) == 1 && w.best(B) && !w.best(A));
        w.left.quick(0), w.left.note(0);
        WANT(w.left.times(0) == 0);
    }
    {
        scene = "the game's story script";  // one turn of it in the last two seconds is enough
        World w;
        w.left.story(A);
        WANT(w.left.is_story(A) && !w.left.is_story(B) && !w.left.is_story(0));
        w.left.note(A), w.left.note(A), w.left.quick(B);  // a wait says nothing about it, and F5 was quick on the other one
        for (int nth : {2, 4, 13, 100}) {
            w.runs(5, B, A, nth);
            WANT(w.left.times(A) == 2 && w.best(A) && !w.best(B));
        }
        w.runs(2.1, B, B, 9);  // none for two seconds: the other one
        WANT(w.best(B) && !w.best(A));
        w.mute = A;  // it cannot make a person
        w.runs(3, A, B, 3);
        WANT(w.best(B) && !w.best(A));
        w.mute = 0, w.left = {};
        WANT(!w.left.is_story(A) && !w.left.is_story(0) && w.left.worth(A) == w.left.worth(B));
    }
    {
        scene = "somebody is always the best";  // else nothing is made for two seconds
        for (int nth = 2; nth < 9; ++nth) {
            World w;
            w.runs(5, A, B, nth);
            WANT(int(w.best(A)) + int(w.best(B)) >= 1);
        }
    }
    {
        scene = "the one that runs least, for a test in the game";
        World w;
        w.runs(5, A, B, 30);
        WANT(w.worst(B) && !w.worst(A) && !w.worst(0));
        w.runs(1 / 60., C, C, 9);  // a single turn: it may be over by now
        WANT(!w.worst(C) && w.worst(B));
        w.mute = B;  // it cannot make a person
        w.runs(3, A, B, 30);
        WANT(!w.worst(B) && w.worst(A));
    }
    {
        scene = "asleep";
        World w;
        w.runs(30, A, B, 8);
        WANT(!w.asleep(A) && w.asleep(B));   // B has every eighth picture: F5 would work seven times a second on it, without a long pause
        w.runs(30, A, B, 5);
        WANT(!w.asleep(A) && !w.asleep(B));  // twelve times a second: good enough
        w.runs(1, B, A, 36);  // a turn every 0.6 s
        WANT(!w.asleep(A));
        w.runs(1.5, B, A, 36);
        WANT(w.asleep(A) && !w.asleep(B));
        WANT(!w.asleep(A, 1.9));  // it has not stood for long: nothing is known yet
        w.runs(2, B, A, 36, 30);  // a slower computer
        WANT(w.asleep(A));
        w.mute = B;
        w.runs(3, B, A, 36);  // the other one cannot make a person
        WANT(!w.asleep(A));
    }
    {
        scene = "the turns are shared by many";  // nobody has most of them: a new model would not be better off
        World w;
        std::vector<uintptr_t> all{A, B, C, 0xD1, 0xE1};
        for (int i = 0; i < 600; ++i) w.now += 1 / 60., w.turns.note(w.now, all[i % 5], true);
        WANT(!w.asleep(A) && !w.asleep(C));
    }
    {
        scene = "the game stands still";
        World w;
        w.runs(10, A, B, 8, 6);  // six pictures a second
        w.runs(3, B, A, 36, 6);
        WANT(!w.asleep(A));
    }
    printf("script_share: %d checks, %d wrong\n", checks, wrong);
    return wrong ? 1 : 0;
}
"""
if not (root / "source/src/core/script_share.hpp").exists():
    print("FAIL this version does not count whose turns they are")
    sys.exit(1)
with tempfile.TemporaryDirectory(prefix="script_share_") as tmp:
    source, exe = pathlib.Path(tmp) / "a.cpp", pathlib.Path(tmp) / "a"
    source.write_text(code)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-g", "-fsanitize=address,undefined", "-Wall", "-Wextra", "-I", str(root / "source/src"), source, "-o", exe], check=True)
    sys.exit(subprocess.run([exe], timeout=60).returncode)
