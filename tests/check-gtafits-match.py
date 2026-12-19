"""Extract the actual matching function and introduce duplicate target cuts."""
from pathlib import Path
import subprocess,tempfile
root=Path(__file__).resolve().parents[1]
src=root/'source/src'
ui=(src/'gtafits_ui.inc').read_text()
code=r'''
#include <cassert>
#include <cstdio>
#include "gtafits.hpp"
using namespace gtafits;
namespace wd {
struct P {uint32_t h; int cat,name,var,sex;};
const char* STR[]={"","Sports Socks","White","Black"};
P PIECES[]={{1,16,1,2,2},{2,16,1,2,1},{3,16,1,2,1}};
using Piece=P;
}
const wd::Piece* wd_find(uint32_t h){return h>=1&&h<=3?&wd::PIECES[h-1]:nullptr;}
bool su_outfit_kind(int k){return k==16;}
bool wd_garment(int k){return k==16;}
bool wd_fits(wd::Piece p,int body){return 3-p.sex==body;}
bool wd_usable(wd::Piece p){return true;}
bool wd_hidden_fit(uint32_t){return false;}
std::vector<int> wd_places(uint32_t h){return {16};}
''' + ui[ui.index('struct Pick {'):ui.index('struct Screen {')] + ui[ui.index('std::string fullName'):ui.index('bool clash(')] + r'''
int main(){
    Tag t{"Sports Socks (White)",1};
    assert(resolve(t,1,1).reason=="Ambiguous variant");
    assert(resolve(t,3,1).reason=="Ambiguous variant");
    wd::PIECES[2].var=3;
    assert(resolve(t,1,1).arg==1&&resolve(t,1,1).adapted);
    assert(resolve(t,3,1).arg==1&&resolve(t,3,1).adapted);
    wd::PIECES[1].var=3;
    assert(resolve(t,1,1).arg==-1&&resolve(t,1,1).reason=="Other character");
    assert(resolve(t,3,1).reason=="Other character");
    assert(resolve(t,2,2).arg==0&&!resolve(t,2,2).adapted);
    t.label="Sports Socks (Black)"; assert(resolve(t,2,2).arg==-1);
    puts("PASS ambiguous and absent cuts refused, couples adapt garments to the lead's cut, exact colour and ID required");
}
'''
with tempfile.TemporaryDirectory() as folder:
    exe=Path(folder)/'match'
    subprocess.run(['clang++','-std=c++20','-I',src,'-x','c++','-','-o',exe],input=code,text=True,check=True)
    subprocess.run([exe],check=True)
