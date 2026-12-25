"""A piece the game puts on top of what is worn stays on when the mod's outfit comes in late (report #128, modmee.ini
piece_on_top), through the production callback.

The game can add one piece to a body without a whole new outfit (a watch, a bag, armour). The gate leaves that to the game.
Up to 0.42.6 the mod's outfit for the clothes of a moment before, still loading then, went on afterwards without the piece:
it was gone again. Here the game adds a watch while an outfit of the mod's loads, on the character and on the stand-in a
shop shows, and the test looks at the wrist afterwards. That the game adds a watch in this way in its shops is not known.
Run python3 tests/piece_on_top.py.
"""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
story = (root/'tests/change_cover.py').read_text()
exec(story[:story.rindex('int main(int argc,char**){')] + '"""')
code += r"""
const Row watch{{0x0b33da10,WD_BASE}},bag{{0x0b33da11,WD_BASE}},better{{0x0b33da12,WD_BASE}};
uint64_t adds(uintptr_t ped,const Row& piece){   // the game adds one piece: a request with its own mark
    const uint64_t id=next_look++;collections[id]=piece;
    alignas(16) uint8_t mem[16]{};memcpy(mem,&id,8);mem[8]=0x21;
    GtRegs r;r.rcx=ped;r.rdx=reinterpret_cast<uint64_t>(mem);
    gt_cb(&r);
    expect("(the gate leaves the piece to the game)",number(reinterpret_cast<const uint8_t*>(r.rdx))==id);
    body(ped)=plus(body(ped),piece);
    return id;
}
void off(uintptr_t ped,const Row& piece){auto& b=body(ped);std::erase_if(b,[&](const Item& i){return i.h==piece[0].h;});}
int main(int argc,char**){
    talk=argc>1;g_wd_kind_slots.resize(WD_N);
    for(uint32_t person:{PERSCHAR_JASON,PERSCHAR_LUCIA})for(uintptr_t ped:{player,stand_in})for(bool calm:{true,false}){
        const bool me=ped==player;
        const auto named=[&](const char* what){
            static std::string s;s=std::string(me?"the character, ":"the stand-in, ")+what+(calm?"":" (calm_change=0)");
            world(person,s.c_str());
            g_cfg.calm_change=calm;g_cfg.piece_on_top=true;no_piece=false;
            slots[watch[0].h]=0x7fe84e9e;slots[bag[0].h]=0x4a2f0b11;slots[better[0].h]=0x7fe84e9e;
            g_gt_tops=g_gt_other_tops=g_gt_copy_tops=0;
        };
        const auto worn=[&](const Row& piece){return holds(body(ped),piece);};
        {   // the report: the watch goes on while ours with the clothes of a moment before still loads
            named("a watch while ours loads");
            asks(ped,other);goes_on(.1);
            adds(ped,watch);
            expect("the watch is on",worn(watch));
            goes_on(.1);arrives();
            expect("ours is on, with the clothes",ours(ped,plus(clothes,hat)));
            expect("... and the watch is still on",worn(watch));
            expect("put on once more, nothing else",put_ons==2);
            goes_on(3);
            expect("and that is all",ours(ped,plus(clothes,hat)) && worn(watch) && put_ons==2);
            if(has_top)expect("counted once, for the right one",g_gt_tops==unsigned(me) && g_gt_copy_tops==unsigned(!me) && g_gt_other_tops==0);
            asks(ped,home);goes_on(1);
            expect("the next whole outfit is the game's word: no watch in it, none on",!worn(watch));
        }
        {   // the game's second call for ours, a moment later, takes the watch off once more
            named("the second call for ours");
            asks(ped,other);goes_on(.1);adds(ped,watch);arrives();
            const uint64_t mine=own_puts.empty()?0:own_puts[0];
            g_now+=.05;asks(ped,{},true,mine);
            expect("(ours, without the watch)",given==mine && !worn(watch));
            goes_on(.05);
            expect("the watch is back at once",worn(watch) && ours(ped,plus(clothes,hat)) && put_ons==3);
            goes_on(3);
            expect("and that is all",worn(watch) && put_ons==3);
        }
        {   // the game takes the watch off itself right after that, by a way the gate does not see (another one is looked at)
            named("taken off right after");
            asks(ped,other);goes_on(.1);adds(ped,watch);arrives();
            expect("(the watch is on)",worn(watch));
            goes_on(.1);off(ped,watch);goes_on(3);
            expect("it stays off",!worn(watch) && ours(ped,plus(clothes,hat)) && put_ons==2);
        }
        {   // ... and after its second call for ours
            named("taken off after the second call");
            asks(ped,other);goes_on(.1);adds(ped,watch);arrives();
            const uint64_t mine=own_puts.empty()?0:own_puts[0];
            g_now+=.05;asks(ped,{},true,mine);goes_on(.05);off(ped,watch);goes_on(3);
            expect("it stays off",!worn(watch) && put_ons==3);
        }
        {   // the next watch in the shop, in the same place, while the first one is still looked after
            named("the next watch");
            no_piece=true;asks(ped,other);goes_on(.1);adds(ped,watch);arrives();
            no_piece=false;off(ped,watch);adds(ped,better);goes_on(3);
            expect("the newer one stays",worn(better) && !worn(watch) && put_ons==2);
        }
        {   // the watch and a bag, one after the other
            named("two pieces");
            asks(ped,other);goes_on(.05);adds(ped,watch);goes_on(.05);adds(ped,bag);arrives();
            expect("both are still on",worn(watch) && worn(bag) && put_ons==3);
        }
        {   // the game took it off again before ours came
            named("taken off before");
            asks(ped,other);goes_on(.1);adds(ped,watch);goes_on(.1);off(ped,watch);arrives();goes_on(2);
            expect("it does not come back",!worn(watch) && put_ons==1 && ours(ped,plus(clothes,hat)));
        }
        {   // another whole outfit after it, before ours came
            named("other clothes after it");
            asks(ped,other);goes_on(.1);adds(ped,watch);goes_on(.1);
            asks(ped,third);arrives();goes_on(2);
            expect("it does not come back",!worn(watch) && put_ons==1 && ours(ped,plus(clothes,cap)));
        }
        {   // slow files: with calm_change the game's own outfit goes on in between
            named("slow files");
            asks(ped,other);goes_on(.1);adds(ped,watch);goes_on(1);
            expect("the watch stays on when the game's own goes on",worn(watch) && games(ped));
            arrives();goes_on(1);
            expect("... and when ours does",worn(watch) && ours(ped,plus(clothes,hat)));
        }
        {   // nothing of ours on its way: the game's business alone
            named("nothing loads");
            adds(ped,watch);goes_on(3);
            expect("it is on, and nothing is put on",worn(watch) && !put_ons);
        }
        {   // the game does not take it from the mod: three tries, then no more
            named("refused");
            no_piece=true;asks(ped,other);goes_on(.1);adds(ped,watch);arrives();goes_on(8);
            expect("three tries, no more",put_ons==4 && ours(ped,plus(clothes,hat)));
        }
        {   // the game saves right after ours went on: nothing is put on into a save
            named("a save");
            asks(ped,other);goes_on(.1);adds(ped,watch);late.clear();
            g_now+=.05;tick();copies();saving=true;goes_on(.4);
            const int n=put_ons;
            expect("nothing is put on while the game saves",n==1);
            saving=false;goes_on(.5);
            expect("the watch comes back after it",worn(watch));
        }
        {   // the switch: as in 0.42.6
            named("piece_on_top=0");
            g_cfg.piece_on_top=false;asks(ped,other);goes_on(.1);adds(ped,watch);arrives();goes_on(2);
            expect("gone with ours, as before",!worn(watch) && put_ons==1);
        }
    }
    {   // a body without a look: nothing of all this
        begin(PERSCHAR_JASON,false);stage="Jason as he is";slow=true;late.clear();
        const Row plain=plus(home,{{0x0b33daf3,WD_BASE}});
        asks(player,plain);adds(player,watch);goes_on(3);
        expect("the game's outfit and the watch",same(on_body,plus(plain,watch)) && !put_ons);
    }
    printf("%s piece on top: %d checks, %d failed\n",fails?"FAIL":"PASS",done,fails);
    return fails!=0;
}
"""
code = code.replace('#include <cstring>\n', '#include <cstring>\n#include <cstdarg>\n' + ('#define SALON 1\n' if rule.exists() else ''), 1)
code = code.replace('if(has_top)', 'if(true)' if has else 'if(false)')
with TemporaryDirectory() as folder:
    exe = Path(folder)/'piece_on_top'
    subprocess.run(['clang++', '-std=c++20', '-O1', '-g', '-fsanitize=address,undefined', '-fno-sanitize-recover=undefined', '-I', src,
                    '-x', 'c++', '-', '-o', exe], input=code, text=True, check=True)
    sys.exit(subprocess.run([exe, *sys.argv[1:]]).returncode)
