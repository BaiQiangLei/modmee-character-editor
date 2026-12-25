"""The other people of one group (#51) for tests that are about something else: nobody of any group was ever chosen.

What the rows do is tested in group_pick.py. A test that cuts a function out which asks for it takes the lines it
needs from here: stand_in("group_read_of", "group_back")."""

STAND_INS = {
    # who stands for a model of the People list, as one Undo step keeps it (plugin.cpp)
    "GroupReads": """struct GroupRead { uint32_t read = 0; std::vector<uint32_t> kits; bool operator==(const GroupRead&) const = default; };
using GroupReads = std::map<uint64_t, GroupRead>;
GroupReads g_group_read, g_group_was;
bool g_group_press = false, g_group_chosen = false;
struct GroupChosen { explicit GroupChosen(bool = true) {} };
""",
    "GroupOwn": "struct GroupOwn { explicit GroupOwn(uint64_t) {} };\n",
    "group_read_of": "uint32_t group_read_of(uint64_t) { return 0; }\n",
    "group_kits_of": "std::vector<uint32_t> group_kits_of(uint64_t) { return {}; }\n",
    "group_kit_of": "uint32_t group_kit_of(uint64_t) { return 0; }\n",
    "group_back": "bool group_back() { return false; }\n",
    # what group_switch() reads and writes (plugin.cpp)
    "group_list": "bool g_group_was_on = false, g_group_dirty = false;\nvoid group_list_read() {}\n",
    "group_undo": "bool group_undo(GroupReads, bool) { return false; }\n",
    "group_person_put": "bool group_person_put(int) { return false; }\n",
    "group_write": "void group_write(FILE*) {}\n",
    # a look picked while her original outfit is still due (creator.inc): tests/look_after_original.py
    "look_after_original": "void cc_look_after_original() {}\n",
    # a saved character (group_pick_menu.inc)
    "group_slot": """void group_slot_begin(const std::vector<std::string>&) {}
void group_slot_refused() {}
bool group_slot_again(int, uint64_t) { return false; }
void group_slot_note() {}
""",
    "group_saved_other": "bool group_saved_other(const std::vector<std::string>&, uint64_t) { return false; }\n",
    # a press on a person's row (copy_modes.inc)
    "group_nearest": "std::string group_nearest(uint64_t) { return {}; }\n",
    "GroupPress": """struct CcRow;
struct GroupPress { explicit GroupPress(const CcRow&) {} bool ok() const { return true; } };
""",
}


def stand_in(*names):
    return "".join(STAND_INS[n] for n in names)
