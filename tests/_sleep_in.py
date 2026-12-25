"""What the tests of other parts see of sleep_in.inc: no outfit is chosen for bed. The real one runs in tests/sleep_in.py."""
gate = r"""
namespace sleep_in{  // tests/_sleep_in.py
struct Bed{std::vector<Item> game;bool on=false;};
bool same_bed(const Bed&,const std::vector<Item>&){return false;}
void lay(uint32_t,Bed&,std::vector<Item>&,size_t){}
bool owners_came(uint32_t,Bed&){return false;}
bool late(Bed&){return false;}
bool give_up(uint32_t,Bed&,std::vector<Item>&){return false;}
bool rising(){return false;}
void slept(uint32_t,uintptr_t,const Bed&,const std::vector<Item>&,const std::vector<Item>*){}
void heard(uint32_t,const std::vector<Item>&){}
bool left_over(uint32_t,const std::vector<Item>&){return false;}
const std::vector<Item>& day(){static const std::vector<Item> none;return none;}
}
"""
profile = r"""
namespace sleep_in{  // tests/_sleep_in.py
void forget(){}
void write(FILE*){}
bool read(const char*){return false;}
}
"""
page = r"""
namespace sleep_in{  // tests/_sleep_in.py
void replaced(int){}
void removed(int){}
template<class View> void row(View&){}
template<class View> void more(View&,int){}
}
"""
