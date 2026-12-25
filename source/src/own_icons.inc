// #74: F5's signs, drawn by ourselves. F5 takes them from two fonts of Windows (Segoe MDL2 Assets, Segoe UI Emoji). Where such a
// font is not installed (Linux: Wine, Proton) every sign was an empty box. The font stays first; these come only without it, so
// nothing on Windows looks different. Our own drawings, under Modmee's licence; no point of them is taken from a font.
//
// A drawing is a line of text on a field of 16 x 16, y downwards:
//   M x y  L x y [x y ...]  C x1 y1 x2 y2 x y  Z       a line: begins, goes on straight, goes on as a curve, closes
//   A cx cy rx ry a b                                  a piece of an ellipse from angle a to b (degrees, 0 = right, 90 = down)
//   O cx cy rx ry    R x y w h r                       a whole ellipse; a box with round corners
//   sW  f  xW  e                                       draw what came before: as a stroke W wide, filled; taken away: a stroke, filled
// It is turned into points here, not by Direct2D: Wine's Direct2D draws lines and curves without smooth edges.
// No Windows header is needed here: tests/own_icons.py draws every one of them.
namespace own_icons {
struct Icon {
    char32_t code;
    const char* draw;
};
constexpr Icon TABLE[] = {
    // Segoe MDL2 Assets: buttons, rows, marks
    {0xE707, "A 8 6 4.7 4.7 152 388 L 8 14.9 Z s1.1 O 8 6 1.7 1.7 s1.1"},                                                      // a place on the map
    {0xE70D, "M 2.5 5.2 L 8 10.7 13.5 5.2 s1.2"},                                                                             // down
    {0xE70E, "M 2.5 10.7 L 8 5.2 13.5 10.7 s1.2"},                                                                            // up
    {0xE710, "M 8 2 L 8 14 M 2 8 L 14 8 s1.2"},                                                                               // plus
    {0xE711, "M 3 3 L 13 13 M 13 3 L 3 13 s1.2"},                                                                             // close
    {0xE712, "O 3 8 1.15 1.15 O 8 8 1.15 1.15 O 13 8 1.15 1.15 f"},                                                           // more
    {0xE716, "O 5.6 5 2.6 2.6 s1.1 A 5.6 13.7 4.7 4.9 180 360 s1.1 A 10.3 5 2.6 2.6 -85 85 s1.1 A 10.6 13.7 4.6 4.9 -78 0 s1.1"},  // people
    {0xE721, "O 9.7 6.3 4.6 4.6 M 6.4 9.6 L 1.8 14.2 s1.25"},                                                                 // search
    {0xE722, "R 1 4.2 14 9.4 1.2 s1.1 O 8 8.9 2.8 2.8 s1.1 M 5 4.2 L 6.2 2.2 9.8 2.2 11 4.2 s1.1"},                           // a camera
    {0xE72C, "A 8 8.4 5.8 5.8 -29 -334 s1.2 M 13.3 1.7 L 13.3 5.6 9.4 5.6 s1.2"},                                             // once more
    {0xE734, "M 8 1.5 L 9.9 6.1 14.8 6.4 11 9.6 12.2 14.4 8 11.7 3.8 14.4 5 9.6 1.2 6.4 6.1 6.1 Z s1.1"},                     // a star
    {0xE735, "M 8 1 L 10.1 5.9 15.3 6.2 11.3 9.7 12.6 14.9 8 12.1 3.4 14.9 4.7 9.7 .7 6.2 5.9 5.9 Z f"},                      // a star, chosen
    {0xE73E, "M 1.8 8.5 L 6 12.7 14.4 4.1 s1.5"},                                                                             // a tick
    {0xE74E, "M 1.8 1.8 L 11.6 1.8 14.2 4.4 14.2 14.2 1.8 14.2 Z s1.1 M 4.6 14 L 4.6 9 11.4 9 11.4 14 M 4.8 2 L 4.8 5.4 10 5.4 10 2 s1.1"},  // save
    {0xE768, "M 4 2.2 L 13.6 8 4 13.8 Z s1.2"},                                                                               // play
    {0xE76B, "M 10.8 2.5 L 5.3 8 10.8 13.5 s1.2"},                                                                            // left
    {0xE76C, "M 5.2 2.5 L 10.7 8 5.2 13.5 s1.2"},                                                                             // right
    {0xE7A6, "M 10 1.6 L 13.8 5.4 10 9.2 M 13.6 5.4 L 6.2 5.4 A 6.2 9.6 4.2 4.2 -90 -270 L 9.6 13.8 s1.2"},                   // redo
    {0xE7A7, "M 6 1.6 L 2.2 5.4 6 9.2 M 2.4 5.4 L 9.8 5.4 A 9.8 9.6 4.2 4.2 -90 90 L 6.4 13.8 s1.2"},                         // undo
    {0xE7C9, "M 6.4 13.4 L 3.6 10 C 2.6 8.7 4 7.5 5.1 8.6 L 6.2 9.8 6.2 4 C 6.2 2.6 8.2 2.6 8.2 4 L 8.2 8 12 8.8 C 13 9 13.4 9.6 13.2 10.6 L 12.6 14.6 7.4 14.6 Z s1.1 "
             "A 7.2 4 3.1 3.1 155 385 s1"},                                                                                   // a finger that touches
    {0xE890, "M 1 8 C 4 2.9 12 2.9 15 8 C 12 13.1 4 13.1 1 8 Z s1.1 O 8 8 2.3 2.3 s1.2"},                                     // an eye
    {0xE8AB, "M 2 5 L 14 5 M 11 2 L 14 5 11 8 M 14 11 L 2 11 M 5 8 L 2 11 5 14 s1.2"},                                        // change
    {0xE8B1, "M 1.4 4.6 L 4 4.6 C 8 4.6 8 11.4 12 11.4 L 14.2 11.4 M 1.4 11.4 L 4 11.4 C 8 11.4 8 4.6 12 4.6 L 14.2 4.6 "
             "M 12 2.3 L 14.4 4.6 12 6.9 M 12 9.1 L 14.4 11.4 12 13.7 s1.2"},                                                 // at random
    {0xE8FB, "M 2 8.7 L 6 12.7 14 4.3 s1.25"},                                                                                // yes
    // Segoe UI Emoji: the pages at the left
    {0x2B50, "M 8 1.5 L 9.9 6.1 14.8 6.4 11 9.6 12.2 14.4 8 11.7 3.8 14.4 5 9.6 1.2 6.4 6.1 6.1 Z s1.2"},                     // Saved: a star
    {0x1F465, "O 10.8 5 2.6 2.6 f A 10.6 14 4.8 5.2 180 360 Z f O 5.6 5.3 3.9 3.9 e A 5.6 14.6 6.1 6.8 180 360 Z e "
              "O 5.6 5.3 2.9 2.9 f A 5.6 14 4.9 4.9 180 360 Z f"},                                                            // Choose: two people
    {0x1F464, "O 8 4.9 3.3 3.3 f A 8 14.4 6 5.4 180 360 Z f"},                                                                // Character: somebody
    {0x1F3AD, "M 1.2 2.2 C 3.8 3.2 6.8 3.2 9.4 2.2 L 9.4 6.6 C 9.4 9.6 7.4 11.3 5.3 11.3 C 3.2 11.3 1.2 9.6 1.2 6.6 Z s1.1 O 3.7 5.7 .75 .75 O 6.9 5.7 .75 .75 f "
              "A 5.3 7.3 1.9 1.7 20 160 s1 M 11.2 5.4 C 12.4 5.6 13.6 5.4 14.8 5 L 14.8 9.2 C 14.8 12.2 12.8 14 10.7 14 C 9.6 14 8.6 13.6 7.8 12.8 s1.1 "
              "O 12.4 8.3 .75 .75 f A 10.9 12.3 1.6 1.4 215 330 s1"},                                                         // Look: two masks
    {0x1F642, "O 8 8 6.5 6.5 s1.2 O 5.7 6.4 .95 .95 O 10.3 6.4 .95 .95 f A 8 8.3 3.7 3.5 20 160 s1.2"},                       // Face
    {0x1F487, "M 3 14.4 C 1.9 10 1.7 1.5 8 1.5 C 14.3 1.5 14.1 10 13 14.4 L 10.7 14.4 C 12 11 11.9 8 11 5.9 C 9 6.7 6.6 6.4 5.2 5.2 C 4.2 7.6 4 11 5.3 14.4 Z f "
              "A 8 7.4 3.4 5 15 165 s1.1"},                                                                                   // Hair: long hair around a face
    {0x1F484, "R 4.7 8.6 6.6 6 .7 s1.2 M 6 8.4 L 6 4.4 9.6 1.5 10 1.8 10 8.4 M 4.7 10.8 L 11.3 10.8 s1.1"},                   // Makeup: a lipstick
    {0x1F409, "M 8 13 C .6 8.4 2 3.2 5 3.2 C 6.7 3.2 7.6 4.3 8 5.4 C 8.4 4.3 9.3 3.2 11 3.2 C 14 3.2 15.4 8.4 8 13 Z s1.2 M 1 14.4 L 4.4 11.4 M 12.4 4.2 L 15 1.8 M 12.8 1.6 L 15 1.8 14.8 4 s1.1"},  // Tattoos: a heart with an arrow
    {0x1F455, "M 5.6 1.9 L 1 4.5 2.7 7.9 4.3 7.1 4.3 14.2 11.7 14.2 11.7 7.1 13.3 7.9 15 4.5 10.4 1.9 C 9.6 3.8 6.4 3.8 5.6 1.9 Z s1.2"},  // Clothes: a T-shirt
    {0x1F48D, "O 8 10 4.5 4.5 s1.3 M 5.7 3.3 L 6.8 1.4 9.2 1.4 10.3 3.3 8 5.6 Z s1.1"},                                       // Accessories: a ring
    {0x1F3C3, "O 10.4 2.7 1.6 1.6 f M 9 5.6 L 6.8 9.2 9.2 11 8.4 14.6 M 6.8 9.2 L 5.6 11.8 2.2 11.8 M 9 5.6 L 6 5.2 4.2 7.6 M 9 5.6 L 10.8 8 13.4 7.6 s1.6"},  // Fit & motion: a runner
    {0x1F9CD, "O 8 2.5 1.75 1.75 f R 5.7 5 4.6 5.6 1.1 f M 4.6 6 L 4.6 10 M 11.4 6 L 11.4 10 s1.25 M 6.9 10 L 6.9 14.6 M 9.1 10 L 9.1 14.6 s1.7"},  // Body: somebody who stands
    {0x1F39A, "M 8 1.2 L 8 14.8 s1.2 R 4.8 5.6 6.4 3.6 .8 f M 3 2.8 L 5.4 2.8 M 3 13.2 L 5.4 13.2 M 10.6 2.8 L 13 2.8 M 10.6 13.2 L 13 13.2 s1.1"},  // More: a slider
    {0x25CF, "O 8 8 4 4 f"},                                                                                                  // any other page
    // Segoe UI Emoji: a card without a picture yet, one per kind of thing
    {0x1F454, "M 5.4 1.8 L 1.8 3.8 1.8 14.2 14.2 14.2 14.2 3.8 10.6 1.8 Z M 5.4 1.8 L 8 4.4 10.6 1.8 s1.1 M 7 4.8 L 9 4.8 9.7 10.8 8 12.6 6.3 10.8 Z f"},  // a shirt
    {0x1F9E5, "M 5.4 1.5 L 2.5 3 1 12.6 3.7 13 4 14.6 12 14.6 12.3 13 15 12.6 13.5 3 10.6 1.5 Z M 5.4 1.5 L 8 5.6 10.6 1.5 M 8 5.6 L 8 14.6 M 4.4 6.6 L 3.7 13 M 11.6 6.6 L 12.3 13 s1.1 O 9.6 8.6 .6 .6 O 9.6 11.4 .6 .6 f"},  // a jacket
    {0x1F9BA, "M 4.6 1.5 L 3.4 5.4 3.4 14.5 12.6 14.5 12.6 5.4 11.4 1.5 9.8 1.5 8 6 6.2 1.5 Z M 8 6 L 8 14.5 M 3.4 9.2 L 12.6 9.2 M 3.4 11.8 L 12.6 11.8 s1.1"},  // a vest
    {0x1F459, "M 2.4 1.6 L 1.8 5 C 2.4 7.8 6.2 7.8 7.2 5.4 L 8.8 5.4 C 9.8 7.8 13.6 7.8 14.2 5 L 13.6 1.6 M 1.8 5 C 3.6 3.4 6 3.6 7.2 5.4 M 14.2 5 C 12.4 3.4 10 3.6 8.8 5.4 "
              "M 2.4 9.8 L 13.6 9.8 C 12 11 9.9 12.2 9.2 14.4 L 6.8 14.4 C 6.1 12.2 4 11 2.4 9.8 Z s1.1"},                    // two pieces
    {0x1FA71, "M 5 1.2 L 5 4.2 C 5 6 4 8 3.9 10.4 C 5.7 10.9 6.8 12.4 7 14.7 L 9 14.7 C 9.2 12.4 10.3 10.9 12.1 10.4 C 12 8 11 6 11 4.2 L 11 1.2 M 5 4.2 C 6.2 6.8 9.8 6.8 11 4.2 s1.15"},  // one piece
    {0x1F457, "M 5 1.2 L 5 3.6 C 5 5.2 6.1 6 6.1 7.4 L 2.4 14.5 13.6 14.5 9.9 7.4 C 9.9 6 11 5.2 11 3.6 L 11 1.2 M 5 3.6 C 6.4 5.4 9.6 5.4 11 3.6 M 6.1 7.4 L 9.9 7.4 s1.15"},  // a dress
    {0x1F97C, "M 5.6 1.5 L 2.3 3.2 1.4 12 4 12.2 4 14.6 12 14.6 12 12.2 14.6 12 13.7 3.2 10.4 1.5 8 6.6 Z M 8 6.6 L 8 14.6 M 4.4 6.6 L 4 12.2 M 11.6 6.6 L 12 12.2 M 9.4 10.6 L 10.9 10.6 s1.1"},  // a coat
    {0x1F456, "M 4 1.6 L 12 1.6 13.4 14.4 9.7 14.4 8 6.2 6.3 14.4 2.6 14.4 Z M 3.8 4 L 12.2 4 s1.2"},                         // long trousers
    {0x1FA73, "M 3.6 2.8 L 12.4 2.8 14.8 12.4 9.5 13.2 8 8 6.5 13.2 1.2 12.4 Z M 3 5.2 L 13 5.2 s1.2"},                       // short trousers
    {0x1F45F, "M 1.4 4.4 L 4.4 4.4 8.6 8.2 12.8 9.2 C 14.6 9.6 15 10.8 14.8 12.4 L 1.4 12.4 Z M 1.4 10.4 L 14.6 10.4 M 6.2 6 L 4.8 7.4 M 7.8 7.4 L 6.4 8.8 s1.1"},  // a shoe
    {0x1F9E6, "M 4.6 1.4 L 9.8 1.4 9.8 8.4 13 10.8 C 15.2 12.6 13.4 15 11 14.4 L 5.8 11.6 C 4.8 11 4.6 10 4.6 9 Z M 4.6 4 L 9.8 4 s1.2"},  // a sock
    {0x1F9E2, "M 1.8 10.6 C 1.6 1 12 1.4 12.2 9.4 L 15.2 11.2 C 14.8 12.6 12.4 12.6 10.4 11.8 C 7.4 10.8 4.6 10.6 1.8 11.4 Z M 1.8 10.6 C 5 8.8 9 8.6 12.2 9.4 s1.15"},  // a cap
    {0x26D1, "M 2.2 10 C 2.2 .8 13.8 .8 13.8 10 Z R 1 10 14 2.8 1.2 s1.15 M 8 4.2 L 8 8.4 M 5.9 6.3 L 10.1 6.3 s1.6"},        // a helmet
    {0x1F576, "M .9 5.4 L 15.1 5.4 s1.3 M 1.6 5.6 L 7 5.6 6.6 9 C 6 11.4 2.6 11.4 2 9 Z f M 9 5.6 L 14.4 5.6 14 9 C 13.4 11.4 10 11.4 9.4 9 Z f"},  // glasses
    {0x1F3A7, "A 8 8.8 5.9 6.9 180 360 s1.3 R 1.2 8.4 3.2 5.6 1.1 f R 11.6 8.4 3.2 5.6 1.1 f"},                               // headphones
    {0x1F4FF, "M 1.8 1.4 C 2 7.4 5 10.2 8 10.2 C 11 10.2 14 7.4 14.2 1.4 s1.3 M 8 10 L 10 12.4 8 15.2 6 12.4 Z f"},           // a necklace
    {0x231A, "O 8 8 4 4 s1.2 M 5.7 4.6 L 6.1 1.2 9.9 1.2 10.3 4.6 M 5.7 11.4 L 6.1 14.8 9.9 14.8 10.3 11.4 M 8 5.7 L 8 8.2 9.8 9 s1.1"},  // a watch
    {0x1F48E, "M 4 2.4 L 12 2.4 15.2 6.4 8 14.6 .8 6.4 Z M .8 6.4 L 15.2 6.4 M 4 2.4 L 5.4 6.4 8 14.4 10.6 6.4 12 2.4 M 5.4 6.4 L 8 2.6 10.6 6.4 s1.05"},  // a cut stone
    {0x1F9E4, "M 5 14.5 L 5 10.8 2.3 8 C 1.3 6.6 3 5.2 4.3 6.3 L 5.5 7.6 5.5 4 C 5.5 .8 12.4 .8 12.4 4 L 12.4 14.5 Z M 5 11.8 L 12.4 11.8 s1.2"},  // a glove
    {0x1F45C, "R 1.6 6 12.8 8.6 1.4 s1.2 A 8 6 3.3 4.4 180 360 s1.2 M 6.4 9.2 L 9.6 9.2 s1.4"},                               // a bag
    {0x1F458, "M 5.6 1.4 L 1 4.6 1 10.2 3.8 10.2 3.8 14.6 12.2 14.6 12.2 10.2 15 10.2 15 4.6 10.4 1.4 7 7.8 M 5.6 1.4 L 9 7.8 M 3.8 5.8 L 3.8 10.2 M 12.2 5.8 L 12.2 10.2 M 3.8 8 L 12.2 8 M 3.8 10.4 L 12.2 10.4 s1.1"},  // a whole outfit
    {0x1F3F7, "M 1.6 2 L 8 1.6 14.8 8.4 8.4 14.8 1.6 8 Z s1.2 O 4.8 4.8 1.15 1.15 f"},                                        // a label
    {0x1F3A8, "M 8 1.6 C 3.4 1.6 .9 4.8 .9 8.2 C .9 12 3.8 14.6 7.2 14.6 C 9.6 14.6 8.4 12.4 8.8 11.2 C 9.6 9.4 15.1 11.4 15.1 7.4 C 15.1 3.8 12 1.6 8 1.6 Z s1.2 "
              "O 4.2 8.6 1.05 1.05 O 5.6 5 1.05 1.05 O 9.4 4.2 1.05 1.05 O 12.4 6.6 1.05 1.05 f"},                            // a colour
    {0x1F9D4, "A 8 6.4 4.8 5 178 362 s1.2 M 2.7 6 C 2.4 12 4.8 15.2 8 15.2 C 11.2 15.2 13.6 12 13.3 6 C 12.2 9.4 10.6 8.4 8 8.4 C 5.4 8.4 3.8 9.4 2.7 6 Z f M 6.4 11 L 9.6 11 x1.1 "
              "O 6.1 5.7 .85 .85 O 9.9 5.7 .85 .85 f"},                                                                       // a beard
    {0x1F441, "M .9 9.4 C 4 4.8 12 4.8 15.1 9.4 C 12 13.8 4 13.8 .9 9.4 Z s1.1 O 8 9.3 2.2 2.2 f M 2 4.6 C 5.4 1.4 10.6 1.4 14 4.6 s1.5"},  // an eyebrow over an eye
    {0x1F485, "R 3.6 7.6 8.8 7.2 1.4 s1.2 R 6 1.2 4 5.4 .7 f M 3.8 10.6 L 12.2 10.6 s1.1"},                                   // nail polish
    {0x1F601, "O 8 8 6.6 6.6 s1.2 A 5.6 6.6 1.2 1.3 190 350 s1.1 A 10.4 6.6 1.2 1.3 190 350 s1.1 M 4 8.8 L 12 8.8 C 11.8 13.2 4.2 13.2 4 8.8 Z M 6.6 8.8 L 6.6 11.8 M 9.4 8.8 L 9.4 11.8 s1.05"},  // teeth
};
inline const Icon* find(char32_t code)
{
    for (const Icon& i : TABLE)
        if (i.code == code)
            return &i;
    return nullptr;
}
// the first sign of a text (wchar_t has 16 bits on Windows: a sign above them is two of them)
inline char32_t first(const wchar_t* s)
{
    if (!s || !s[0])
        return 0;
    const auto a = static_cast<char32_t>(s[0]);
    if (a < 0xD800 || a > 0xDBFF || !s[1])
        return a;
    return 0x10000 + ((a - 0xD800) << 10) + (static_cast<char32_t>(s[1]) - 0xDC00);
}
struct P {
    float x, y;
};
struct Line {
    std::vector<P> p;
    bool open = true;
};
// how far from p to the piece a-b, squared
inline float far2(P p, P a, P b)
{
    const float dx = b.x - a.x, dy = b.y - a.y, l = dx * dx + dy * dy;
    const float t = l > 0 ? std::clamp(((p.x - a.x) * dx + (p.y - a.y) * dy) / l, 0.f, 1.f) : 0.f;
    const float ex = p.x - a.x - t * dx, ey = p.y - a.y - t * dy;
    return ex * ex + ey * ey;
}
// px x px points, 0 to 255 each: how much of the point the drawing covers. false: the text is none (nothing is drawn then)
inline bool points(const char* s, int px, std::vector<unsigned char>& out)
{
    out.assign(px > 0 ? static_cast<size_t>(px) * px : 0, 0);
    if (!s || px < 4 || px > 512)
        return false;
    const float k = px / 16.f, turn = 3.14159265f / 180;
    std::vector<Line> now;
    float n[6];
    const auto num = [&](int want) {
        for (int i = 0; i < want; ++i) {
            char* end = nullptr;
            n[i] = std::strtof(s, &end);
            if (end == s)
                return false;
            s = end;
        }
        return true;
    };
    const auto round = [&](float cx, float cy, float rx, float ry, float a, float b) {
        const int steps = std::max(2, static_cast<int>(std::ceil(std::fabs(b - a) / 9)));
        for (int i = 0; i <= steps; ++i) {
            const float t = (a + (b - a) * i / steps) * turn;
            now.back().p.push_back({cx + rx * std::cos(t), cy + ry * std::sin(t)});
        }
    };
    const auto more = [&] { while (*s == ' ') ++s; return *s && (*s == '-' || *s == '.' || (*s >= '0' && *s <= '9')); };
    while (true) {
        while (*s == ' ')
            ++s;
        const char c = *s;
        if (!c)
            return now.empty();  // (a line nobody draws is a mistake in the table)
        ++s;
        if (c == 'M') {
            if (!num(2))
                return false;
            now.push_back({{{n[0], n[1]}}, true});
        } else if (c == 'L') {
            if (now.empty())
                return false;
            do {
                if (!num(2))
                    return false;
                now.back().p.push_back({n[0], n[1]});
            } while (more());
        } else if (c == 'C') {
            if (now.empty() || now.back().p.empty() || !num(6))
                return false;
            const P a = now.back().p.back();
            for (int i = 1; i <= 12; ++i) {
                const float t = i / 12.f, u = 1 - t;
                now.back().p.push_back({u * u * u * a.x + 3 * u * u * t * n[0] + 3 * u * t * t * n[2] + t * t * t * n[4],
                                        u * u * u * a.y + 3 * u * u * t * n[1] + 3 * u * t * t * n[3] + t * t * t * n[5]});
            }
        } else if (c == 'A') {  // goes on from an open line, or begins one
            if (!num(6))
                return false;
            if (now.empty() || !now.back().open)
                now.push_back({});
            round(n[0], n[1], n[2], n[3], n[4], n[5]);
        } else if (c == 'O') {
            if (!num(4))
                return false;
            now.push_back({});
            round(n[0], n[1], n[2], n[3], 0, 360);
            now.back().p.back() = now.back().p.front();  // (sin(360) is not quite 0: a row just between the two would be filled to the edge)
            now.back().open = false;
        } else if (c == 'R') {
            if (!num(5))
                return false;
            now.push_back({});
            const float x = n[0], y = n[1], w = n[2], h = n[3], r = n[4];
            round(x + r, y + r, r, r, 180, 270);
            round(x + w - r, y + r, r, r, 270, 360);
            round(x + w - r, y + h - r, r, r, 0, 90);
            round(x + r, y + h - r, r, r, 90, 180);
            now.back().p.push_back(now.back().p.front());
            now.back().open = false;
        } else if (c == 'Z') {
            if (now.empty() || now.back().p.empty())
                return false;
            now.back().p.push_back(now.back().p.front());
            now.back().open = false;
        } else if (c == 's' || c == 'x' || c == 'f' || c == 'e') {
            const bool fill = c == 'f' || c == 'e', off = c == 'x' || c == 'e';
            if (now.empty() || (!fill && !num(1)))
                return false;
            const float half = fill ? 0.f : std::max(n[0], 1.15f / k) / 2;  // (never thinner than a point and a bit)
            for (int j = 0; j < px; ++j)
                for (int i = 0; i < px; ++i) {
                    const P p{(i + .5f) / k, (j + .5f) / k};
                    float near2 = 1e9f;
                    bool in = false;
                    for (const Line& l : now)
                        for (size_t q = 0; q + 1 < l.p.size(); ++q) {
                            const P a = l.p[q], b = l.p[q + 1];
                            near2 = std::min(near2, far2(p, a, b));
                            if (fill && (a.y > p.y) != (b.y > p.y) && p.x < (b.x - a.x) * (p.y - a.y) / (b.y - a.y) + a.x)
                                in = !in;
                        }
                    const float d = std::sqrt(near2), over = fill ? (in ? d : -d) : half - d;
                    const int v = static_cast<int>(std::clamp(over * k + .5f, 0.f, 1.f) * 255 + .5f);
                    unsigned char& o = out[static_cast<size_t>(j) * px + i];
                    o = static_cast<unsigned char>(off ? std::min<int>(o, 255 - v) : std::max<int>(o, v));
                }
            now.clear();
        } else
            return false;
    }
}
}  // namespace own_icons
