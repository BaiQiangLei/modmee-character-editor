// The lists of F5's pages are read by source/src/pages_beside.inc. This is what that file needs around it, for tests that cut
// a page out of the editor. Their g_cfg says pages_beside = false: a list is read in the tick, as in 0.42.4, because those
// tests look at what a list shows. When it is read, and who waits for it: tests/pages_beside.py.
#include "core/asker.hpp"
#include "core/last_answer.hpp"
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <string>
inline double tick_spent() { return 0; }
inline modmee::Asker& g_folders = *new modmee::Asker;
#include "pages_beside.inc"
