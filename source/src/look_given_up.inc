// 0.42.9, look_given_up: the character Modmee starts with could not be read (plugin.cpp, look_stops: a changed game or a broken file) and
// is the one chosen for Lucia. Since 0.42.7 F5 goes on then, but nothing of that look ever comes, and whoever waited for it asked only
// "is it ready?": what was picked in F5 never reached the played Lucia, custom clothing said "her look is still being made ready", she
// stayed hidden for the whole hold when F5 closed, her own sliders were not put on, and "the nearest person" answered "Still loading the
// previous look" for everybody. A look that was given up is on no way: until somebody else is chosen she counts as herself, as with
// "Lucia's own look". What modmee.ini says about her look stays as it is. GUESS: read from the code; the state stands in five sessions of
// the players' logs, all before 0.42.0 and with a changed game (tests/look_given_up.py).
bool look_rests();  // plugin.cpp: the way of 0.42.7 for that state is on, and it is the built-in character that failed
bool look_given_up() { return g_cfg.look_given_up && g_stage == Stage::Broken && look_rests(); }
// A look is chosen for Lucia, and it is on her or still comes. The one question for all who wait for it.
bool look_wanted() { return g_cfg.enabled && !look_given_up(); }
