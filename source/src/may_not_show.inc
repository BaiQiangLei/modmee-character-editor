// modmee.ini may_not_show (default 1, 0.42.7). The wardrobe also offers the clothes the game has no name for, and nobody has looked at
// all of those. Some never show: the game takes the piece and leaves it off again, the outfit from before comes back, and F5 had
// offered it like any other. Now the card says "May not show". Nothing is hidden and every piece can still be clicked, because
// the list below is one look at each piece, on Lucia, and another version of the game may know better.
//
// GUESS: the list. An older version of Modmee put clothes without a name on copies of Lucia, one after the other, and read back
// what each copy wore: these 49 were never on. Players' clicks say the same of the seven bodysuits among them, but two of the
// seven were taken back in one start and not in another. A man's body was never looked at, so nothing is said there. What a
// click shows counts more than the list, on any body: a piece that stays on loses the note, one that the game left off gets it,
// until the game is closed (WdFailedFits, wear_ui.inc).
namespace may_not_show {
constexpr uint32_t ON_LUCIA[] = {
    0x0109F0EFu, 0x0182796Cu, 0x08A4806Au, 0x090A8C34u, 0x0B330C17u, 0x0CD7A5EBu, 0x0E9DB0ACu, 0x11CABAAEu,
    0x143D98CCu, 0x1703D57Fu, 0x1A182E4Fu, 0x240B8D8Au, 0x2563E082u, 0x26E51F8Fu, 0x283CBF9Au, 0x3344B077u,
    0x3BB067B1u, 0x3DA3521Cu, 0x42900CB5u, 0x4BCEA4C1u, 0x5001B62Eu, 0x5081DA81u, 0x5886FE40u, 0x878CECD7u,
    0x8EFEC780u, 0x95A10D4Fu, 0x9A694AE1u, 0xA1C12B8Bu, 0xA3D9CCB0u, 0xAD35C944u, 0xB0F7C9F8u, 0xB18F681Bu,
    0xB7A8B93Du, 0xBF796DCBu, 0xC0C41438u, 0xC116AD39u, 0xC2D06E11u, 0xC54A6F79u, 0xD0590F8Eu, 0xD14C7119u,
    0xDADF505Du, 0xDD6DD556u, 0xE016FF92u, 0xE36440E8u, 0xE5B365DDu, 0xECACBDE5u, 0xEE3B2661u, 0xF1F352C2u,
    0xF868AF58u,
};
constexpr bool in_order()
{
    for (size_t i = 1; i < std::size(ON_LUCIA); ++i)
        if (ON_LUCIA[i - 1] >= ON_LUCIA[i]) return false;
    return true;
}
static_assert(in_order(), "sorted, and none of them twice");
// body: 1 a woman's, 2 a man's; answer: what the last click on it showed (1 it stayed on, -1 the game left it off, 0 no click)
bool says(uint32_t h, int body, int answer)
{
    return answer ? answer < 0 : body == 1 && std::binary_search(std::begin(ON_LUCIA), std::end(ON_LUCIA), h);
}
}
