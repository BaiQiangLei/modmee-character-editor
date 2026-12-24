"""The row just changed stays in view when the F5 menu gets another size (menu_size_row).

Settings > Menu size draws the open menu again in the new size. The list's place was kept in the old size's pixels, and the chosen
row was only looked for when another row was chosen: at 140 % the Menu size row itself slid out of the picture. The production
layout (su_lay_of, cc_row_h, panel::size) and the production lines that place the list run here for five screens, every pair of
sizes and every row of a long page.
Run python3 tests/menu_size_row.py.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
src = root / 'source/src'
creator, shop = (src / 'creator.inc').read_text(), (src / 'shopui.inc').read_text()


def cut(text, start, end, whole=True):
    a = text.index(start)
    return text[a:text.index(end, a) + (len(end) if whole else 0)]


code = r'''
#include "core/view.hpp"
#include "core/panel.hpp"
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>
using ULONGLONG=unsigned long long;
''' + cut(creator, 'struct CcWin {', '} g_ccw;\n') + cut(shop, 'struct CcLay {', '\n};\n') + cut(shop, 'struct SuAnim {', '} g_sua;\n') + r'''
bool g_su_still=false;
double g_ms=1000;
double su_motion_ms(){return g_ms+=7;}  // (a picture every 7 ms)
int cc_px(float v){return static_cast<int>(std::lround(v*g_ccw.s));}
int su_rail_w(){return cc_px(96);}
int su_card_line_h(){return cc_px(300);}
bool su_is_card(const CcRow& r){return r.kind==6 && (r.pic==50 || r.pic==51 || r.pic==52);}
bool su_is_tile(const CcRow& r){return r.kind==8 && r.gx>=0;}
''' + cut(shop, 'CcLay su_lay_of(bool subs', '\n}\n') + r'''
// about 78 letters stand on a line of the usual menu; a narrower or wider one breaks its words elsewhere
int su_help_h(const std::string& t){
    const CcLay L=su_lay_of(false);
    const int letters=std::max(20,static_cast<int>(78*(L.cw/g_ccw.s)/552));
    return std::max(cc_px(30),cc_px(float((int(t.size())+letters-1)/letters*18+12)));
}
''' + cut(shop, 'int cc_row_h(const CcRow& r)\n{', '\n}\n') + r'''
std::vector<int> g_top;
float g_top_s=0;int g_top_w=0;
int cc_row_y(int i){
    if(g_top_s!=g_ccw.s || g_top_w!=g_ccw.W || g_top.size()!=g_ccw.v.rows.size()+1){
        g_top.assign(1,0);
        for(const auto& r:g_ccw.v.rows)g_top.push_back(g_top.back()+cc_row_h(r));
        g_top_s=g_ccw.s,g_top_w=g_ccw.W;
    }
    return g_top[static_cast<size_t>(i)];
}
int su_card_head(const CcView&,int i){return i;}
int su_row_top(const CcView&,int i){return cc_row_y(i);}
int su_row_hh(const CcView& v,int i){return cc_row_h(v.rows[i]);}
void draw(){  // the panel's own lines: where the list stands
    auto& w=g_ccw;
    const CcView& v=w.v;
    const CcLay L=su_lay_of(false);
    const float s=w.s;
''' + cut(shop, '    const int n = static_cast<int>(v.rows.size());\n    const int total = cc_row_y(n), room = L.bot - L.top;', '    // a new page: its list fades in', False) + r'''
}
int room(){const CcLay L=su_lay_of(false);return L.bot-L.top;}
int at(int i){return cc_row_y(i)-g_ccw.scroll;}
bool shown(int i){return at(i)>=0 && at(i)+cc_row_h(g_ccw.v.rows[i])<=room();}
int first_shown(){for(int i=0;i<int(g_ccw.v.rows.size());++i)if(at(i)>=0)return i;return -1;}
bool settled(){return std::fabs(g_sua.scroll-g_ccw.scroll)<.6f && (g_sua.bar_y<0 || std::fabs(g_sua.bar_y-cc_row_y(g_ccw.v.sel))<.6f);}
int bottom(){return std::max(0,cc_row_y(int(g_ccw.v.rows.size()))-room());}
unsigned checked=0,wrong=0,out=0,away=0,glided=0,unsteady=0;
void open(int W,int H,float ui,int sel){
    CcView v=std::move(g_ccw.v);
    g_ccw={};g_ccw.v=std::move(v);g_sua={};
    g_ccw.W=W,g_ccw.H=H,g_ccw.s=modmee::panel::size(modmee::panel::window_size(H),W,H,ui);
    g_su_still=true;
    g_ccw.v.sel=1;draw();
    for(int i=1;i<=sel;++i)g_ccw.v.sel=i,draw();  // the arrow keys, down to it
    g_su_still=false;
    draw();
}
void size_to(float ui){g_ccw.s=modmee::panel::size(modmee::panel::window_size(g_ccw.H),g_ccw.W,g_ccw.H,ui);}
int main(){
    // a page as Settings builds it: a heading, a line or more of help, rows with chips, a button
    std::vector<CcRow> rows;
    const auto add=[&](int kind,size_t letters){CcRow r;r.kind=kind,r.text=std::string(letters,'a');rows.push_back(r);};
    add(4,60);
    for(int k=0;k<9;++k){add(2,8);add(4,40+size_t(k)*37);for(int i=0;i<4;++i)add(7,20);add(0,14);}
    add(4,45);
    g_ccw.v.rows=rows;
    const float sizes[]={.6f,.75f,1.f,1.25f,1.4f,.87f,2.f,.3f};
    const int screens[][2]={{1920,1080},{2560,1440},{3840,2160},{1280,1024},{1280,720}};
    int worst=-1,from=0,to=0;
    for(const auto& d:screens)for(float a:sizes)for(float b:sizes){
        for(int r=0;r<int(rows.size());++r){
            if(rows[size_t(r)].kind!=7 && rows[size_t(r)].kind!=0)continue;
            open(d[0],d[1],a,r);
            assert(shown(r));
            const float old=g_ccw.s;
            size_to(b);
            if(g_ccw.s==old)continue;  // (the screen has no room for more)
            ++checked;
            draw();
            if(!shown(r)){++out,++wrong;if(worst<0)worst=r,from=int(a*100+.5f),to=int(b*100+.5f);}
            if(!settled())++glided;  // the list slides through half a page: not a fault by itself, but the row is somewhere else until then
            const int kept=g_ccw.scroll;
            for(int i=0;i<3;++i)draw();
            if(g_ccw.scroll!=kept)++unsteady,++wrong;
        }
        // a list that was scrolled away from the chosen row stays where the player put it
        for(int r:{3,24,50}){
            open(d[0],d[1],a,r);
            g_ccw.scroll=r<40?bottom()*2/3:bottom()/3;g_su_still=true;draw();g_su_still=false;draw();
            const float old=g_ccw.s;
            const int first=first_shown();
            const bool gone=!shown(r);
            size_to(b);
            if(g_ccw.s==old || !gone)continue;
            ++checked;
            draw();
            if(g_ccw.scroll!=bottom() && std::abs(first_shown()-first)>2)++away,++wrong;
        }
    }
    if(out)printf("the chosen row is out of view after %u changes of size (first: row %d, from %d %% to %d %%)\n",out,worst,from,to);
    if(away)printf("a list that was scrolled away stands somewhere else after %u changes of size\n",away);
    if(unsteady)printf("the list moves by itself after %u changes of size\n",unsteady);
    if(glided)printf("(the list or the white bar slid to its place in %u of them)\n",glided);
    printf("%u changes of size, %u wrong\n",checked,wrong);
    return wrong || glided?1:0;
}
'''
with TemporaryDirectory() as folder:
    cpp, program = Path(folder) / 'size.cpp', Path(folder) / 'size'
    cpp.write_text(code)
    subprocess.run(['clang++', '-std=c++20', '-O1', '-w', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I', str(src), str(cpp), '-o', str(program)], check=True)
    done = subprocess.run([str(program)], timeout=120)
if done.returncode:
    sys.exit('menu_size_row: the chosen row does not stay in view')
print('PASS menu_size_row: the chosen row stays in view at every menu size')
