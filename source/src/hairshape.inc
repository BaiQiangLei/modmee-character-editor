// ------------------------------------------------------------------------------------------------
// hairshape.inc - hair lies on the body that is drawn, when that is the other adult body (#137). modmee.ini hair_other_body.
//
// Hair is pushed out of invisible shapes that hang on the joints of a person's skeleton (hairhit.inc): head, neck, shoulders,
// back. A whole woman's look on Jason with body_swap=0 leaves him his own skeleton. Her pieces are drawn at her own height,
// her head 94 mm under his head joint, but the shapes stay on his joints: his head shape reaches as far over her head as that,
// and its widest part lies where her crown is. Hair that starts on her scalp starts inside it and is pushed out to the side at
// once - "flattened on top", as #137 says. A man's look on Lucia has it the other way round: her head shape sits that much
// too low in his head.
//
// The game can move these shapes itself, for one person at a time: it asks for a shift of the joint, and where that is not
// nothing it gives this person a copy of the shape, moved by it. Nobody else's shape changes, and with no shift the copy goes
// back to what everybody has. This part only answers that question for the played person and for F5's copy of them, with the
// way from the joint of the one skeleton to the same joint of the other (rig_shapes.inc).
//
// GUESS: that hair follows a moved shape is read from the game's code and not seen in the game yet. So the switch is off, and
// while it is off nothing here writes to the game at all.
//
// Not moved: the shapes of forearms, hands and fingers (rig_points.inc moves those joints themselves, and whether these shapes
// are laid on the joints before or after that is not known), and no shape changes its size.
// ------------------------------------------------------------------------------------------------
namespace hairshape {
struct Joint {
    const char* name;
    float woman[3], man[3];  // the woman's joint seen from the man's, and the man's seen from the woman's
};
constexpr Joint joints[] = {
#include "rig_shapes.inc"
};
constexpr int count = static_cast<int>(std::size(joints));

// Whose shapes move, which way and how far.
struct Fit {
    uintptr_t ped = 0, draw = 0;
    int way = 0;     // 1: the woman's body on the man's skeleton, -1: the other way round, 0: nobody
    float size = 0;  // of the whole person (Height)
    int16_t bone[count];  // the joints' numbers in this person's skeleton, -1: not there
    Fit() { std::fill(std::begin(bone), std::end(bone), int16_t(-1)); }
    bool good() const { return ped > 0x10000 && draw > 0x10000 && (way == 1 || way == -1) && size >= .5f && size <= 2.f; }
};

// Written on the game's thread, read in its jobs: a reader that meets a half-written one leaves the shape alone this once.
class Target {
    std::atomic<unsigned> seq{0};
    std::atomic<uintptr_t> ped_{0}, draw_{0};
    std::atomic<int> way_{0};
    std::atomic<float> size_{0};
    std::atomic<int16_t> bone_[count]{};

public:
    uintptr_t ped() const { return ped_.load(); }
    uintptr_t draw() const { return draw_.load(); }
    void set(Fit f)
    {
        if (!f.good())
            f = Fit();
        bool same = ped_.load() == f.ped && draw_.load() == f.draw && way_.load() == f.way && size_.load() == f.size;
        for (int i = 0; i < count && same; ++i)
            same = bone_[i].load() == f.bone[i];
        if (same)
            return;
        ++seq;
        ped_ = f.ped, draw_ = f.draw, way_ = f.way, size_ = f.size;
        for (int i = 0; i < count; ++i)
            bone_[i] = f.bone[i];
        ++seq;
    }
    // How far this joint of this person has to go, in the joint's own directions. False: not theirs, or not one of the joints.
    bool way(uintptr_t p, uintptr_t h, int bone, float out[3]) const
    {
        const unsigned before = seq.load();
        if ((before & 1) || !p || !h || bone < 0 || ped_.load() != p || draw_.load() != h)
            return false;
        const int to = way_.load();
        const float size = size_.load();
        int at = 0;
        while (at < count && bone_[at].load() != bone)
            ++at;
        if (seq.load() != before || at == count || !to)
            return false;
        const float* const v = to > 0 ? joints[at].woman : joints[at].man;
        for (int k = 0; k < 3; ++k)
            out[k] = v[k] * size;
        return true;
    }
};

// rig_actor.inc, which knows who wears the other body, looks again when a piece changes and has no answer for that moment. Its
// last one counts for a second more, for the same person with the same model: the hair would jump otherwise.
struct Keep {
    Fit last;
    double until = 0;
    void now(const Fit& f, double time) { last = f, until = time + 1; }
    const Fit& get(uintptr_t ped, uintptr_t draw, bool stays, double time)
    {
        if (stays)  // F5 is open and rig_actor.inc looks at the copy: the person behind it keeps what they had
            until = time + 1;
        if (!ped || ped != last.ped || draw != last.draw || time >= until)
            last = Fit();
        return last;
    }
};

// One shape of a person's list: the joint it hangs on and how it is turned there.
constexpr size_t entry_size = 0x50;
bool shape(uintptr_t list, unsigned child, int& bone, float turn[4])
{
    uintptr_t kind = 0, all = 0;
    uint16_t from = 0, to = 0;
    uint32_t plain = 1;
    if (!rd(list + 0x10, kind) || !rd(list + 0x20, from) || !rd(list + 0x22, to) || to <= from || child >= unsigned(to - from) ||
        !rd(kind + 0x6c, plain) || plain || !rd(kind + 0x20, all) || all < 0x10000)
        return false;
    const uintptr_t at = all + (size_t(from) + child) * entry_size;
    int16_t b = -1;
    if (!safe_read(at, turn, 16) || !rd(at + 0x40, b) || b < 0)
        return false;
    bone = b;
    return std::fabs(turn[0] * turn[0] + turn[1] * turn[1] + turn[2] * turn[2] + turn[3] * turn[3] - 1) < .01f;  // (a NaN is no)
}

// The game wants the shift in the shape's own directions. False: leave it as it is.
bool turned(const float turn[4], const float way[3], float out[3])
{
    const float back[4] = {-turn[0], -turn[1], -turn[2], turn[3]};
    st_qrot(back, way, out);
    return std::fabs(out[0]) < .3f && std::fabs(out[1]) < .3f && std::fabs(out[2]) < .3f;
}
}  // namespace hairshape
