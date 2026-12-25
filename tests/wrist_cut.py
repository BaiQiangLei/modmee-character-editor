"""Watches and bracelets: the ones made for this body come first in F5, and F5 says it when another one goes on (wrist_cut).

Reports #128 and #42: a watch Jason puts on cannot be seen. Of the game's watches about half are made for a woman's arm, and very
few exist for both. The real catalogue, the list of a page and the line under it are run here for both bodies, as own_cut.py does.
"""
from pathlib import Path

story = Path(__file__).with_name("own_cut.py").read_text()
exec(story[:story.index("int main(int argc,char** argv){")] + "'''")
has = "void wd_wrist_first(" in wear
note = part("wear_ui.inc", '\n        wd_kind_changed(k, plabel + ": on " + who', "\n        return;")
code += r'''
std::string line_of(int arg,int who_body){   // what F5 says when this row was put on
    body=who_body;
    const std::string who=who_body==2?"Jason":"Lucia",plabel=wd_label(wd::PIECES[arg]);
    const int k=wd_arg_kind(arg);(void)k;
    std::string said_line;
    const auto wd_kind_changed=[&](int,const std::string& s){said_line=s;};
''' + note + r'''
    return said_line;
}
int main(int argc,char**){
    const bool on=argc<2;
    g_wd_own_cut=true;
''' + ("    g_wd_wrist_cut=on;\n" if has else "") + r'''    g_wd_extra_kind.resize(WD_N);
    g_wd_read=std::size(wd::PIECES);
    constexpr int MAN=2, WOMAN=1;
    for(int who:{MAN,WOMAN})for(int k:{23,24}){
        body=who;
        const std::string name=std::string(who==MAN?"Jason, ":"Lucia, ")+(k==23?"watches":"bracelets");
        const auto p=page(k,"");
        assert(p.rows.size()>10);
        // a card is made of the neighbours with one name; it fits when one of its colours does
        std::vector<std::pair<unsigned,bool>> cards;
        for(auto i:p.rows){
            const auto& q=wd::PIECES[i];
            if(cards.empty() || cards.back().first!=q.name)cards.push_back({q.name,false});
            cards.back().second|=wd_fits(q,who);
        }
        const auto fit=std::count_if(cards.begin(),cards.end(),[](const auto& c){return c.second;});
        const auto mixed=std::find_if(cards.begin(),cards.end(),[](const auto& c){return !c.second;});
        const auto behind=std::count_if(mixed,cards.end(),[](const auto& c){return c.second;});
        printf("%s (wrist_cut=%d): %zu pieces on %zu cards, %d of them for this body\n",name.c_str(),on,p.rows.size(),cards.size(),int(fit));
        if(on)expect(behind==0,name+": "+std::to_string(behind)+" cards for this body stand behind one made for the other");
        // nothing is lost or doubled, and the picture on a card stays its first colour
        std::vector<uint16_t> all;
        for(uint16_t i:wd_kind_list(k))all.push_back(i);
        wd_own_first(all,k,who,{});
        auto a=all,b=p.rows;std::sort(a.begin(),a.end());std::sort(b.begin(),b.end());
        expect(a==b,name+": the same pieces as before");
        size_t groups=0;
        for(size_t i=0;i<all.size();++i)groups+=!i || wd::PIECES[all[i]].name!=wd::PIECES[all[i-1]].name;
        expect(groups==cards.size(),name+": the colours of one name stay together");
        for(size_t i=0;i<p.rows.size();++i)expect(p.words[i].empty()==wd_fits(wd::PIECES[p.rows[i]],who),name+": the card says which cut it is");
        if(!on)expect(all==p.rows,name+": wrist_cut=0 leaves the order alone");
        // the line under the page
        for(auto i:p.rows){
            const bool fits=wd_fits(wd::PIECES[i],who);
            const auto said_line=line_of(i,who);
            const std::string plain=wd_label(wd::PIECES[i])+": on "+(who==MAN?"Jason":"Lucia");
            const std::string arm=who==MAN?"a woman's arm":"a man's arm";
            expect(said_line.rfind(plain,0)==0,name+": the line names the piece");
            if(on && !fits)expect(said_line.find(arm)!=std::string::npos,name+": \""+said_line+"\" does not say that it was made for "+arm);
            else expect(said_line==plain,name+": \""+said_line+"\" - nothing more to say");
            expect(said_line.size()<120,name+": \""+said_line+"\" is too long");
        }
    }
    // the other kinds keep their order, and a body nobody knows changes nothing
    for(int who:{MAN,WOMAN,0})for(int k:{17,19,20,22,25}){
        body=who;
        std::vector<uint16_t> all;
        for(uint16_t i:wd_kind_list(k))all.push_back(i);
        wd_own_first(all,k,who,{});
        expect(page(k,"").rows==all,"kind "+std::to_string(k)+": the order is as it was");
    }
    printf("wrist_cut: %d checks, %d wrong\n",checks,wrong);
    return wrong!=0;
}
'''
with tempfile.TemporaryDirectory() as d:
    c = Path(d) / "wrist_cut.cpp"
    exe = Path(d) / "wrist_cut"
    c.write_text(code)
    subprocess.run(["clang++", "-std=c++20", "-O1", "-g1", "-Wall", "-Wno-unused-function", "-fsanitize=address,undefined", "-I", str(src), str(c), "-o", str(exe)], check=True)
    results = [subprocess.run([str(exe)]).returncode]
    if has:
        results.append(subprocess.run([str(exe), "off"]).returncode)
    if any(results):
        raise SystemExit("FAIL wrist_cut")
print("PASS watches and bracelets made for this body come first, and F5 says it when another one goes on")
