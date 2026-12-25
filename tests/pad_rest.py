"""While F5 is closed Modmee looks for a controller only when there can be a new one (modmee.ini pad_rest, #64).

A player without a controller paid for the search once a second, for the whole session: four questions to empty controller
slots (the stand-in takes 67 ms for one), the list of all input devices, and a question to each that is neither a mouse nor a
keyboard. Here the production thread and the production lines of its tick run on a stand-in for Windows with a clock of its own,
so ten minutes of play take no time. It counts every question, and says how long a controller takes to be found."""
from _steady_fixture import cut, run, src

creator = (src / "creator.inc").read_text()
header = '#include "core/pad_rest.hpp"\n' if (src / "core" / "pad_rest.hpp").exists() else ""

state = cut(creator, "namespace cpad {\nconstexpr uint32_t START", "struct CcPadHit {")
thread = cut(creator, "namespace cpad {\nstruct Sample {", "DWORD WINAPI cc_pad_run(LPVOID)")
tick = cut(creator, "    CcPadPage* pg = cc_pad_page();", "    const int source = g_cpad.xs.load();", creator.index("CcPadHit cc_pad_tick(bool front"))

program = r"""
#include <algorithm>
#include <atomic>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cwchar>
#include <functional>
#include <iterator>
#include <map>
#include <memory>
#include <string>
#include <vector>
using HANDLE=void*;using HMODULE=void*;using LPVOID=void*;using DWORD=uint32_t;using UINT=uint32_t;using ULONGLONG=uint64_t;using WORD=uint16_t;
using BYTE=uint8_t;using SHORT=int16_t;using LONG=int32_t;using BOOL=int;
#define WINAPI
#define TRUE 1
#define FALSE 0
#define INVALID_HANDLE_VALUE reinterpret_cast<HANDLE>(intptr_t(-1))
struct OVERLAPPED{HANDLE hEvent=nullptr;};
struct RAWINPUTDEVICELIST{HANDLE hDevice;DWORD dwType;};
struct RID_DEVICE_INFO{DWORD cbSize=0,dwType=0;struct{DWORD dwVendorId=0,dwProductId=0,dwVersionNumber=0;WORD usUsagePage=0,usUsage=0;}hid;};
constexpr DWORD RIM_TYPEMOUSE=0,RIM_TYPEKEYBOARD=1,RIM_TYPEHID=2,RIDI_DEVICEINFO=0x2000000b,RIDI_DEVICENAME=0x20000007,ERROR_SUCCESS=0,ERROR_IO_PENDING=997,
    GENERIC_READ=0x80000000u,FILE_SHARE_READ=1,FILE_SHARE_WRITE=2,OPEN_EXISTING=3,FILE_FLAG_OVERLAPPED=0x40000000,WAIT_TIMEOUT=258;
#define SAY(ok,...) do{if(!(ok)){printf("FAIL ");printf(__VA_ARGS__);puts("");exit(1);}}while(0)

// ---- Windows, and what is plugged in -------------------------------------------------------------------------------
struct Device{int id;DWORD type;WORD vendor,product,usage;bool speaks;};
std::vector<Device> devices;
int xbox=-1;               // the slot in which an Xbox controller answers
bool number_told=true;     // Windows says how many devices there are
unsigned empty_slot=67;    // ms until an empty slot has answered
struct Asked{unsigned slots=0,numbers=0,lists=0,questions=0,opened=0,wakes=0;}asked;
ULONGLONG t=100000,next_tick=0;
std::multimap<ULONGLONG,std::function<void()>> plan;
void game_tick();
void pass(unsigned ms)     // the clock goes on: planned things happen, the game's thread ticks 60 times a second
{
    for(const ULONGLONG to=t+ms;t<to;){
        ULONGLONG at=std::min(to,std::max(next_tick,t+1));
        if(!plan.empty())at=std::min(at,std::max(plan.begin()->first,t));
        t=at;
        while(!plan.empty() && plan.begin()->first<=t){auto f=plan.begin()->second;plan.erase(plan.begin());f();}
        if(t>=next_tick){next_tick=t+16;game_tick();}
    }
}
ULONGLONG GetTickCount64(){return t;}
void Sleep(unsigned ms){++asked.wakes;pass(ms);}
DWORD GetState(DWORD slot,void* st)
{
    ++asked.slots;
    if(int(slot)!=xbox){pass(empty_slot);return 1167;}
    const DWORD packet=1;const WORD a=0x1000;
    memset(st,0,16);memcpy(st,&packet,4);memcpy(static_cast<char*>(st)+4,&a,2);
    return ERROR_SUCCESS;
}
HMODULE GetModuleHandleW(const wchar_t*){return &asked;}
HMODULE LoadLibraryExW(const wchar_t*,HANDLE,DWORD){return nullptr;}
void* GetProcAddress(HMODULE,const char*){return reinterpret_cast<void*>(&GetState);}
UINT GetRawInputDeviceList(RAWINPUTDEVICELIST* list,UINT* n,UINT)
{
    if(!number_told)return UINT(-1);
    if(!list){++asked.numbers;*n=UINT(devices.size());return 0;}
    ++asked.lists;
    for(size_t i=0;i<devices.size() && i<*n;++i)list[i]={reinterpret_cast<HANDLE>(intptr_t(devices[i].id)),devices[i].type};
    return UINT(devices.size());
}
Device* device(HANDLE h){for(Device& d:devices)if(d.id==int(reinterpret_cast<intptr_t>(h)))return &d;return nullptr;}
UINT GetRawInputDeviceInfoW(HANDLE h,UINT what,void* out,UINT* n)
{
    ++asked.questions;
    Device* d=device(h);
    if(!d)return UINT(-1);
    if(what==RIDI_DEVICENAME){swprintf(static_cast<wchar_t*>(out),*n,L"%d",d->id);return 4;}
    auto* i=static_cast<RID_DEVICE_INFO*>(out);
    i->dwType=d->type;i->hid.dwVendorId=d->vendor;i->hid.dwProductId=d->product;i->hid.usUsagePage=1;i->hid.usUsage=d->usage;
    return sizeof *i;
}
DWORD last_error=0;
DWORD GetLastError(){return last_error;}
HANDLE CreateFileW(const wchar_t* name,DWORD,DWORD,void*,DWORD,DWORD,HANDLE){++asked.opened;return reinterpret_cast<HANDLE>(intptr_t(wcstol(name,nullptr,10)));}
HANDLE CreateEventW(void*,BOOL,BOOL,const wchar_t*){return &asked;}
bool CloseHandle(HANDLE){return true;}
bool CancelIoEx(HANDLE,OVERLAPPED*){return true;}
uint8_t* reading=nullptr;HANDLE reading_from=nullptr;
bool ReadFile(HANDLE h,void* p,DWORD,DWORD*,OVERLAPPED*){last_error=device(h)?ERROR_IO_PENDING:1167;reading=static_cast<uint8_t*>(p);reading_from=h;return false;}
DWORD WaitForSingleObject(HANDLE,DWORD ms){const Device* d=device(reading_from);if(d && d->speaks){pass(4);return 0;}pass(ms);return WAIT_TIMEOUT;}
bool GetOverlappedResult(HANDLE,OVERLAPPED*,DWORD* n,BOOL){memset(reading,0,64);reading[0]=1;reading[8]=8|0x20;*n=64;return true;}  // the cross button is down
HANDLE CreateThread(void*,size_t,DWORD(*)(void*),void*,DWORD,DWORD*){return &asked;}  // it runs in main() instead

// ---- the production code -------------------------------------------------------------------------------------------
struct CcEv{};
struct{bool open=false;}g_cc;
struct{bool pad=true,pad_rest=true;}g_cfg;
std::atomic<uint32_t> g_pad_searches{0};
""" + header + state + r"""
CcPadPage the_page{},*trainer_page=nullptr;
CcPadPage* cc_pad_page(){return trainer_page;}
DWORD WINAPI cc_pad_run(LPVOID);
""" + thread + r"""
DWORD WINAPI cc_pad_run(LPVOID){return 0;}
void tick_part(bool model)
{
""" + tick + r"""}
void game_tick(){tick_part(false);}

// ---- the play ------------------------------------------------------------------------------------------------------
constexpr ULONGLONG SECOND=1000,MINUTE=60*SECOND;
ULONGLONG start=0;
void at(ULONGLONG ms,std::function<void()> f){plan.emplace(start+ms,std::move(f));}
void play(ULONGLONG ms){at(ms,[]{g_cpad.quit=true;});g_cpad.quit=false;cc_pad_thread(nullptr);SAY(t-start<ms+500,"the thread ended %llu ms after it was asked to",(unsigned long long)(t-start-ms));}
std::vector<Asked> minute;      // what was asked in each minute
void count_minutes(int n){auto before=std::make_shared<Asked>();for(int i=1;i<=n;++i)at(i*MINUTE,[before]{const Asked a=asked;
    minute.push_back({a.slots-before->slots,a.numbers-before->numbers,a.lists-before->lists,a.questions-before->questions,a.opened-before->opened,a.wakes-before->wakes});*before=a;});}
void plug(int id,WORD vendor,WORD product,bool speaks=true){devices.push_back({id,RIM_TYPEHID,vendor,product,5,speaks});}
void unplug(int id){devices.erase(std::remove_if(devices.begin(),devices.end(),[=](const Device& d){return d.id==id;}),devices.end());}
ULONGLONG found_at=0;           // the first time the wanted controller answers after `from`
void look_for(int source,ULONGLONG from,ULONGLONG until)
{
    for(ULONGLONG ms=from;ms<until;ms+=16)at(ms,[=]{if(!found_at && g_cpad.xs==source && g_cpad.xb)found_at=t-start-from+1;});
}
int main(int n,char** v)
{
    setvbuf(stdout,nullptr,_IONBF,0);
    const std::string w=n>1?v[1]:"";
    // A mouse, two keyboards and seven other devices: a mouse with side keys alone has four or five entries.
    devices={{1,RIM_TYPEMOUSE,0,0,0,false},{2,RIM_TYPEKEYBOARD,0,0,0,false},{3,RIM_TYPEKEYBOARD,0,0,0,false}};
    for(int i=4;i<=10;++i)devices.push_back({i,RIM_TYPEHID,0x046d,0xc08b,WORD(i),false});
    start=t;
    const bool as_before=w=="switched-off" || w=="number-unknown";
    if(w=="nothing-connected" || as_before){
        g_cfg.pad_rest=w!="switched-off";number_told=w!="number-unknown";
        count_minutes(10);play(10*MINUTE+100);
        const Asked& first=minute.front(),&later=minute.back();
        printf("     %s, F5 closed, per minute: first %u slots, %u lists, %u device questions, %u numbers, %u wake-ups; tenth %u, %u, %u, %u, %u\n",w.c_str(),
               first.slots,first.lists,first.questions,first.numbers,first.wakes,later.slots,later.lists,later.questions,later.numbers,later.wakes);
        for(const Asked& m:minute)
            if(as_before){                                       // a search a second, each lasts four times 67 ms
                SAY(m.slots>=180 && m.slots<=192,"%u questions to the controller slots in a minute, 0.42.6 asks 188",m.slots);
                if(number_told)SAY(m.lists>=45 && m.lists<=48 && m.numbers==m.lists && m.questions==7*m.lists,"%u lists, %u numbers, %u device questions in a minute: not as in 0.42.6",m.lists,m.numbers,m.questions);
            }else if(&m==&first)
                SAY(m.slots<=28 && m.lists<=7,"no controller, F5 closed: %u questions to empty controller slots and %u to input devices in the first minute",m.slots,m.questions);
            else{
                SAY(m.slots<=12 && m.lists<=3 && m.questions<=21,"no controller, F5 closed: %u questions to empty controller slots and %u to input devices in a minute, all session long",m.slots,m.questions);
                SAY(m.numbers<=66 && m.wakes<=1250,"%u times the number of devices, %u wake-ups in a minute",m.numbers,m.wakes);
            }
        printf("PASS %s\n",as_before?"the search goes on once a second, as in 0.42.6":"no controller and F5 closed: hardly a question is asked");
        return 0;
    }
    if(w=="xbox" || w=="playstation" || w=="slow-driver"){      // connected in the sixth minute, F5 closed all the time
        const int source=w=="playstation"?CcPad::PlayStation:CcPad::Xbox;
        const ULONGLONG limit=w=="slow-driver"?5000:2500;
        at(5*MINUTE+300,[=]{plug(20,w=="playstation"?0x054c:0x045e,w=="playstation"?0x0ce6:0x0b12);if(w=="xbox")xbox=1;});
        if(w=="slow-driver")at(5*MINUTE+2300,[]{xbox=0;});       // its entry is there two seconds before it answers
        look_for(source,5*MINUTE+300,6*MINUTE);
        play(6*MINUTE);
        SAY(found_at && found_at<=limit,"a %s controller connected while F5 is closed is found after %llu ms",w.c_str(),(unsigned long long)found_at);
        printf("PASS %s: connected with F5 closed, found after %llu ms\n",w.c_str(),(unsigned long long)found_at);
        return 0;
    }
    if(w=="no-entry"){                                          // a controller that the list of devices does not show
        at(5*MINUTE+300,[]{xbox=2;});
        look_for(CcPad::Xbox,5*MINUTE+300,7*MINUTE);
        play(7*MINUTE);
        SAY(found_at && found_at<=31*SECOND,"a controller the list of devices does not show is found after %llu ms with F5 closed",(unsigned long long)found_at);
        printf("PASS a controller without an entry: found after %llu ms with F5 closed\n",(unsigned long long)found_at);
        return 0;
    }
    if(w=="opened"){                                            // F5 opens in the middle of a long rest
        static unsigned before=0,during=0,after=0;
        at(5*MINUTE+7000,[]{before=asked.slots;g_cc.open=true;});
        at(5*MINUTE+7120,[]{SAY(asked.slots>before,"F5 is open for 120 ms and nobody looks for a controller");});
        at(5*MINUTE+7300,[]{xbox=3;});                          // it answers from now on, without an entry in the list
        look_for(CcPad::Xbox,5*MINUTE+7300,6*MINUTE);
        at(5*MINUTE+20000,[]{xbox=-1;});                        // and is gone again while F5 is open
        at(5*MINUTE+25000,[]{during=asked.slots;});
        at(5*MINUTE+35000,[]{SAY(asked.slots-during>=28 && asked.slots-during<=36,"%u questions to the slots in ten seconds with F5 open, 0.42.6 asks about 32",asked.slots-during);g_cc.open=false;});
        at(8*MINUTE,[]{after=asked.slots;});
        at(9*MINUTE,[]{SAY(asked.slots-after<=12,"%u questions to empty slots in a minute after F5 has been closed again",asked.slots-after);});
        play(9*MINUTE+100);
        SAY(found_at && found_at<=1300,"with F5 open a controller is found after %llu ms",(unsigned long long)found_at);
        printf("PASS F5 opens: the search begins at once and goes on every second, a controller answers after %llu ms; closed again it rests\n",(unsigned long long)found_at);
        return 0;
    }
    if(w=="lost"){                                              // it was connected all the time, goes away and comes back
        plug(20,0x045e,0x0b12);xbox=0;
        static unsigned before=0;
        at(10*SECOND,[]{SAY(g_cpad.xs==CcPad::Xbox && g_cpad.xb==cpad::A,"the controller is not read");before=g_pad_searches;});
        at(3*MINUTE,[]{SAY(g_pad_searches==before,"%u searches while a controller is connected",g_pad_searches-before);unplug(20);xbox=-1;});
        at(3*MINUTE+500,[]{SAY(g_cpad.xs==CcPad::Missing && !g_cpad.xb,"a button stays down after the controller has gone");});
        at(3*MINUTE+20000,[]{plug(20,0x045e,0x0b12);xbox=0;});
        look_for(CcPad::Xbox,3*MINUTE+20000,4*MINUTE);
        at(4*MINUTE,[]{SAY(found_at && found_at<=2500,"a controller that comes back is found after %llu ms",(unsigned long long)found_at);xbox=-1;});  // out of reach, its entry stays
        at(4*MINUTE+3000,[]{xbox=0;found_at=0;});
        look_for(CcPad::Xbox,4*MINUTE+3000,5*MINUTE);
        play(5*MINUTE);
        SAY(found_at && found_at<=6000,"a controller that was out of reach for three seconds is found after %llu ms",(unsigned long long)found_at);
        puts("PASS a controller that goes away is let go at once and found again soon");
        return 0;
    }
    if(w=="silent"){                                            // it can be opened and never says anything
        plug(20,0x054c,0x0ce6,false);
        count_minutes(5);
        at(5*MINUTE+200,[]{devices.back().speaks=true;});
        look_for(CcPad::PlayStation,5*MINUTE+200,6*MINUTE);
        play(6*MINUTE);
        SAY(minute.back().opened<=3,"a controller that says nothing is opened %u times a minute",minute.back().opened);
        SAY(minute.front().opened>=5,"a controller that says nothing is given up after %u tries in the first minute",minute.front().opened);
        SAY(found_at && found_at<=31*SECOND,"it speaks and is read after %llu ms",(unsigned long long)found_at);
        puts("PASS a controller that says nothing is not opened every second");
        return 0;
    }
    if(w=="trainer-page"){                                      // the runner hands the buttons over: nothing to look for
        trainer_page=&the_page;
        play(2*MINUTE);
        SAY(!asked.slots && !asked.numbers && !asked.lists,"%u slots and %u lists are asked although the buttons come from the trainer page",asked.slots,asked.lists);
        puts("PASS with the trainer page nobody looks for a controller while F5 is closed");
        return 0;
    }
    SAY(false,"no such play: %s",w.c_str());
}
"""

plays = ("nothing-connected", "switched-off", "number-unknown", "xbox", "playstation", "slow-driver", "no-entry", "opened", "lost", "silent", "trainer-page")
run({"pad": (program, [(p,) for p in plays])})
print("PASS the search for a controller: rests while F5 is closed, at once when F5 opens or a device comes")
