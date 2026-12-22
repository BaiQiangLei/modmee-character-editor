"""A runner may put its own lock in the place of the game's. Exactly that one form is accepted, nothing near it."""
from pathlib import Path
import subprocess
import tempfile

src = Path(__file__).resolve().parents[1]/'source/src'
plugin = (src/'plugin.cpp').read_text()

def part(first, after):
    i = plugin.index(first)
    return plugin[i:plugin.index(after,i)]

code = r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>
''' + part('struct Site {','const Site S_OUTFIT_REQUEST') + part('constexpr uint32_t IMAGE_SIZE_1021','\n') + r'''
using DWORD=unsigned;
enum {MEM_COMMIT=0x1000,PAGE_GUARD=0x100,PAGE_NOACCESS=1,PAGE_READONLY=2,PAGE_EXECUTE=0x10,PAGE_EXECUTE_READ=0x20,
      PAGE_EXECUTE_READWRITE=0x40,PAGE_EXECUTE_WRITECOPY=0x80};
struct MEMORY_BASIC_INFORMATION { const void* BaseAddress; const void* AllocationBase; size_t RegionSize; DWORD State,Protect; };
constexpr uintptr_t image=0x7ff700000000ull, runner=image-0x20000;   // the runner's own code lies near the game's image
uintptr_t g_base=image;
DWORD runner_protect=PAGE_EXECUTE_READ;
bool VirtualQuery(const void* p,MEMORY_BASIC_INFORMATION* out,size_t) {
    const uintptr_t a=uintptr_t(p);
    if(a>=runner && a<runner+0x1000){*out={(void*)runner,(void*)runner,0x1000,MEM_COMMIT,runner_protect};return true;}
    if(a>=image && a<image+IMAGE_SIZE_1021){*out={(void*)image,(void*)image,IMAGE_SIZE_1021,MEM_COMMIT,PAGE_EXECUTE_READ};return true;}
    return false;
}
std::vector<uint8_t> lock_now=S_LOCK_ENTER.bytes, leave_now=S_LOCK_LEAVE.bytes;
bool safe_read(uintptr_t a,void* out,size_t n){
    const auto& b=a==image+S_LOCK_ENTER.rva ? lock_now : a==image+S_LOCK_LEAVE.rva ? leave_now : S_OUTFIT_LOOKUP.bytes;
    assert(n==b.size());
    memcpy(out,b.data(),n);
    return true;
}
''' + part('enum class PoolResult','// Capture only the first failure') + r'''
std::vector<uint8_t> jump(const std::vector<uint8_t>& own,uint32_t rva,uintptr_t to){
    auto b=own;
    const int32_t distance=int32_t(int64_t(to)-int64_t(image+rva+5));
    b[0]=0xE9;
    memcpy(b.data()+1,&distance,4);
    for(int i=5;i<12;++i)b[i]=0xCC;
    return b;
}
int main(){
    const auto own=S_LOCK_ENTER.bytes;
    assert(site_ok(S_LOCK_ENTER) && site_ok(S_LOCK_LEAVE) && site_ok(S_OUTFIT_LOOKUP));
    // as Larp More Better writes it: e9 distance, seven cc, then the game's own bytes 12 to 15
    const auto theirs=jump(own,S_LOCK_ENTER.rva,runner+0x40);
    lock_now=theirs;
    assert(site_ok(S_LOCK_ENTER));
    for(int p:{PAGE_EXECUTE,PAGE_EXECUTE_READWRITE,PAGE_EXECUTE_WRITECOPY}){runner_protect=p;assert(site_ok(S_LOCK_ENTER));}
    // the jump has to end in code
    for(int p:{int(PAGE_READONLY),int(PAGE_NOACCESS),PAGE_EXECUTE_READ|PAGE_GUARD}){runner_protect=p;assert(!site_ok(S_LOCK_ENTER));}
    runner_protect=PAGE_EXECUTE_READ;
    lock_now=jump(own,S_LOCK_ENTER.rva,runner+0x100000);          // nothing is mapped there
    assert(!site_ok(S_LOCK_ENTER));
    // ... and outside the game's image: a jump within the game is a different function, not a lock of the runner's
    for(uintptr_t to:{image,image+0x100000,image+IMAGE_SIZE_1021-1}){lock_now=jump(own,S_LOCK_ENTER.rva,to);assert(!site_ok(S_LOCK_ENTER));}
    // any other change of any byte refuses
    for(size_t i=5;i<own.size();++i){
        lock_now=theirs;
        lock_now[i]^=0x10;
        assert(!site_ok(S_LOCK_ENTER));
    }
    lock_now=theirs;lock_now[0]=0xE8;assert(!site_ok(S_LOCK_ENTER));
    // a hook that takes only the first five bytes is not this form
    lock_now=own;memcpy(lock_now.data(),theirs.data(),5);
    assert(!site_ok(S_LOCK_ENTER));
    for(size_t i=0;i<own.size();++i){lock_now=own;lock_now[i]^=1;assert(!site_ok(S_LOCK_ENTER));}
    // and no other function may look like that
    lock_now=own;
    leave_now=jump(leave_now,S_LOCK_LEAVE.rva,runner+0x40);
    assert(!site_ok(S_LOCK_LEAVE));
    puts("PASS the runner's own lock in its one exact form; every other change refuses");
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe=Path(tmp)/'lock'
    subprocess.run(['clang++','-std=c++20','-O1','-Wall','-Werror','-Wno-int-to-pointer-cast','-fsanitize=address,undefined','-x','c++','-','-o',exe],
                   input=code,text=True,check=True)
    subprocess.run([exe],check=True)
# The iris pool and an imported character's pool ask the same question the same way: no second copy of the bytes.
for name in ('iris_live.inc','characters/pool.inc'):
    text=(src/name).read_text()
    assert 'site_ok(S_LOCK_ENTER)' in text and '0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xec, 0x28' not in text \
        and '0x41,0x57,0x41,0x56,0x56,0x57,0x55,0x53,0x48,0x83,0xec,0x28' not in text, name
print('PASS one check of the lock for the editor, the irises and imported characters')
