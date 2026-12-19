"""Synthetic feeds and catalogue references for offline parser and F5 replays."""
from pathlib import Path
import subprocess
import sys
import tempfile
from html import escape
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
JASON = """0eb4140c Chunky Curb Chain (Platinum)
8bf724a7 Leonida Oranges T-Shirt (White & Blue)
591711d9 Mid Thigh Swim Shorts (Blue Checkered)
6f88a32d Novak Laurent Argonaut (Platinum & Sapphire)
12510f45 Plain Sports Socks (White)
3436e09a Slouch Beanie (Blue Checkered)
e202d665 Weathered Eris Rise Low (White & Dark Blue)"""
LUCIA = """4a5c93b6 B&G Ark Royal Ashore (Rose Gold & Black)
b614f943 Cargo Mini Skirt (Black)
3421f55b Cargo Mini Skirt (Muted Green)
536c21f7 Twisted Strap Stilettos (Almond Snakeskin)
95b4268a Twisted Strap Stilettos (Black Patent Crocodile)
8e967c99 Twist Halter Top (White)
990817b3 Voluminous Curls
eaa4e0a6 Wide Visor Shades (Pink-Black & Purple)"""
MIXED = """8bf724a7 Leonida Oranges T-Shirt (White & Blue)
3436e09a Slouch Beanie (Blue Checkered)
b54c9127 90s Preppy
1f0805bf Ash Blonde
24cdc4d4 Boxed Beard
d7286217 80s Pop Shimmer
11cf6789 Abstract Silver
67a18b64 A Call To Adventure
322d7907 Aim and Fire
1a212810 Left Brow Bar (Silver)"""
UNDERWEAR = """7641dbfb Lure & Reel Graphic Top (White & Blue Camo)
8211522f Meat Shield Briefs (Emerald Green)"""
COUPLE_PANTS_SHOES = """51a9c1be Straight Pressed Crease Pants (Black)
2df5b333 Eris Strife 90 (White & Black)
8bf724a7 Leonida Oranges T-Shirt (White & Blue)"""


def fixtures(folder):
    titles = {7:'Ocean Blue', 8:'Blue Hour', 10:'Midnight Blue', 11:'Blue & Gold',
              12:'Blue Skies', 14:'Electric Blue', 15:'Boardwalk Blues', 19:'Night Market'}
    rows = []
    palette = ('#60e6d3','#ffa3bc','#989aff','#ffbe6d')
    for i in range(48):
        title = escape(titles.get(i, 'Streetwear ' + str(i)))
        file = '00000000-0000-0000-0000-%012d.%s' % (i, ('jpg','png','webp')[i%3])
        im = Image.new('RGB',(180,180),'#192132')
        draw = ImageDraw.Draw(im)
        draw.polygon([(20,57),(67,30),(90,50),(113,30),(160,57),(143,90),
                      (126,82),(126,150),(54,150),(54,82),(37,90)],palette[i%4])
        draw.rectangle((54,96,126,113),'#315ad2')
        im.save(folder/file)
        rows.append(f'<li><a href="/outfit/{3000+i}"><img src="https://cdn.gtafits.com/gta6/comps/{file}"> <span>{title}</span></a></li>')
    for suffix, lead in [('', ''), ('outfits-jason','Jason'), ('outfits-lucia','Lucia')]:
        heading = f'Top Player-Created {lead} Outfits (48)' if lead else 'Latest Community Outfits'
        content = ''.join(rows if lead else rows[:36])
        (folder/f'list{suffix}.public').write_text(f'<section><h2>{heading}</h2><ul>{content}</ul></section>')
    for number, leads, pieces in [(3015,['jason'],JASON),(3019,['lucia'],LUCIA),(3020,['lucia','jason'],JASON),(3021,['jason'],MIXED),(3022,['jason'],UNDERWEAR),(3023,['lucia','jason'],COUPLE_PANTS_SHOES)]:
        links = ''.join(f'<a href="/outfits/{lead}"></a>' for lead in leads)
        items = []
        for line in pieces.splitlines():
            key, label = line.split(' ',1)
            items.append(f'<tr><td><img src="https://cdn.gtafits.com/gta6/items/icons-v1/{key}.webp"><a href="/items/{key}">{escape(label)}</a></td></tr>')
        (folder/f'{number}.public').write_text(
            f'<link rel="canonical" href="https://gtafits.com/outfit/{number}"><h1>{titles.get(number-3000,"Together")}</h1>'
            f'<section><h2>Related Styles &amp; Tags</h2>{links}</section>{len(items)} tagged pieces'
            f'<section><h2>Shop the Look</h2><tbody>{"".join(items)}</tbody></section>')


if __name__ == '__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--export':
        out = Path(sys.argv[2])
        out.mkdir()
        fixtures(out)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            fixtures(Path(tmp))
            subprocess.run(['clang++','-std=c++20','-fsanitize=address,undefined','-I',ROOT/'source/src',
                            ROOT/'tests/gtafits_parse.cpp','-o','parse'],cwd=tmp,check=True)
            subprocess.run(['./parse'],cwd=tmp,check=True)
