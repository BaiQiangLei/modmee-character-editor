"""For tests that cut the saved characters' code out of the sources: a slots_beside.inc with nothing on its way, so the code
goes on by itself (slots_beside=0, as in 0.42.6). The real one runs in slots_beside.py. The question of look_click.inc whether
the person of a saved look can be put on now says yes: it is asked for real in look_click.py. No harm on a tree without them."""
IDLE = r"""
namespace slotsave {
bool make(int) { return false; }
bool replace(int) { return false; }
bool rename(int, const std::string&) { return false; }
bool busy(int) { return false; }
bool wait_for(int) { return false; }
void removed(int) {}
template <class List> void lay(List&) {}
template <class View> void rows(View&) {}
void tick() {}
void end() {}
}
namespace look_click { template <class Document> bool waits(const Document&) { return false; } }
"""
