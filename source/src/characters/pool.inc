// Additive private texture pool: mount ONE extra pool file (our own file, our own 5 keys) through the engine's own
// pool loader game+0x3BDD340, the function the engine itself calls (via 0x1ACD760 -> 0x1ACD7A0) for
// TILED_TEXTURE_FILE changeset entries. No existing pool, texture, key or game file is touched; no code is patched.
// Facts (static, avapool-1213/REPORT.md): the loader opens through the global pool device [game+0x9C3E068]; a pool
// opened by fiDeviceLocal would give a Win32 handle that the streaming reader dereferences (+0x20) -> crash, so we
// mount ONLY while that global is fiDeviceDirectStorage (game+0x78F5E80) and never call 0x1ACD7A0 (it rewrites the
// global). The record is permanent for the game session (the engine has no single-pool unmount); a second core in the
// same session sees our keys resolve and does not load again.
// GUESS: the wardrobe state+16 albedo key resolves through the same lookup (game+0x4F66AC0) -> live test decides.
namespace mage { namespace pool {
std::string pathStorage32;const char* kPath=nullptr;
uint32_t kSize=0, kCrc=0;
// Sorted by private key: CHECK, AVA, CHECK_RES, AVA_RES, GRID
uint64_t keys[5]{};
constexpr uintptr_t RVA_LOAD = 0x3bdd340, RVA_FIND = 0x4f66ac0, RVA_LOCK = 0x4b40, RVA_UNLOCK = 0x4d9dab0,
                    RVA_CHANGE_LOCK = 0x98cc238, RVA_DEVICE = 0x9c3e068, RVA_DSTORAGE = 0x78f5e80,
                    RVA_COUNT = 0x929cf18, RVA_RECORDS = 0x929cf20, RVA_MERGED = 0x929df18, RVA_CHANGED = 0x98cc2a5;
int state = 0;          // 0 not tried, 1 mounted and all 5 keys resolve, -1 refused/failed (never retried this core)
bool owns(uint64_t k) { for (auto x : keys) if (x == k) return true; return false; }
bool ready() { return state == 1; }
bool abi() {
    auto check = [](uintptr_t off, std::initializer_list<uint8_t> sig) {
        unsigned char b[32]{};
        return sig.size() <= sizeof b && safe_read(g_base + off, b, sig.size()) && !memcmp(b, sig.begin(), sig.size());
    };
    return check(RVA_LOAD, {0x41,0x57,0x41,0x56,0x41,0x55,0x41,0x54,0x56,0x57,0x55,0x53,0x48,0x81,0xec,0x88}) &&
           check(RVA_FIND, {0x41,0x57,0x41,0x56,0x41,0x55,0x41,0x54,0x56,0x57,0x55,0x53,0x80,0x3d,0x45,0x74}) &&
           // 0x1ACD760 = lock(0x98CC238); 0x1ACD7A0(name); ... : the pool-change lock we take, same order
           check(0x1acd760, {0x56,0x53,0x48,0x83,0xec,0x28,0x48,0x89,0xce,0x48,0x8d,0x0d,0xc8,0xea,0xdf,0x07}) &&
           site_ok(S_LOCK_ENTER) &&  // the game's, or the runner's own lock in its place
           check(RVA_UNLOCK, {0x48,0x8b,0x01,0xff,0x49,0x10,0x75,0x2a}) &&
           check(0x3bdd4a0, {0x48,0x8b,0x1d,0xc1,0x0b,0x06,0x06}) &&     // mov rbx,[game+0x9C3E068] (the global device)
           check(0x4f66acc, {0x80,0x3d,0x45,0x74,0x33,0x04,0x00}) &&     // cmp byte [game+0x929DF18],0
           check(0x3bdd36a, {0x8b,0x05,0x90,0xfb,0x6b,0x05});            // the loader's own rwlock game+0x929CF00
}
bool file_ok(std::string& why) {
    if(!kPath||index32>=8)return false;std::ifstream receipt(path32/L"pack"/L"verified.txt");
    std::ifstream asked(path32/L"asked.txt");
    std::string a,b1,c,x,y,z;
    if(!(receipt>>kSize>>kCrc>>a>>b1>>c) || !(asked>>x>>y>>z) ||
       a!="CUSTOM" || b1!="MODEL" || c!="ATLAS" || a!=x || b1!=y || c!=z ||
       (asked>>x) || (receipt>>x) || kSize<131072||kSize>16777216||kSize%256){why="RGB verification";return false;}
    std::ifstream f(kPath,std::ios::binary);
    if (!f) { why = "pool file missing"; return false; }
    std::vector<char> b(kSize + 1);
    f.read(b.data(), b.size());
    if (size_t(f.gcount()) != kSize) { why = "pool file size differs"; return false; }
    uint32_t table[256];
    for (uint32_t i = 0; i < 256; ++i) { uint32_t x = i; for (int j = 0; j < 8; j++) x = (x >> 1) ^ ((x & 1) ? 0xedb88320u : 0); table[i] = x; }
    uint32_t crc = ~0u;
    for (size_t i = 0; i < kSize; ++i) crc = table[(crc ^ uint8_t(b[i])) & 255] ^ (crc >> 8);
    if(memcmp(b.data(),"RDS5",4)||memcmp(b.data()+256,"ETPF",4)||memcmp(b.data()+352,keys,sizeof(keys))){why="bank keys";return false;}
    if (~crc != kCrc) { why = "pool file checksum differs"; return false; }
    return true;
}
uintptr_t seh_find(uint64_t k, bool& fault) {
    using Fn = uintptr_t (*)(uint64_t);
    __try { return reinterpret_cast<Fn>(g_base + RVA_FIND)(k); }
    __except (EXCEPTION_EXECUTE_HANDLER) { fault = true; return 0; }
}
int seh_load(const char* p) {       // 1 ok, 0 refused by the engine, -1 fault
    using Fn = uint8_t (*)(const char*);
    __try { return reinterpret_cast<Fn>(g_base + RVA_LOAD)(p) ? 1 : 0; }
    __except (EXCEPTION_EXECUTE_HANDLER) { return -1; }
}
void lock() { reinterpret_cast<void (*)(uintptr_t)>(g_base + RVA_LOCK)(g_base + RVA_CHANGE_LOCK); }
void unlock() { reinterpret_cast<void (*)(uintptr_t)>(g_base + RVA_UNLOCK)(g_base + RVA_CHANGE_LOCK); }
int resolved(bool& fault) { int n = 0; for (auto k : keys) n += seh_find(k, fault) != 0; return n; }
void status() {
    bool fault = false;
    const int r = state == 1 ? resolved(fault) : -1;
    logf("POOL: state %d resolved %d/5 count %u merged %u changed %u", state, r, val<uint32_t>(g_base + RVA_COUNT, 0),
         unsigned(val<uint8_t>(g_base + RVA_MERGED, 0)), unsigned(val<uint8_t>(g_base + RVA_CHANGED, 0)));
}
bool mount() {
    if (state) { status(); return state == 1; }
    std::string why;
    state = -1;
    if (!abi()) { logf("POOL: refused - unsupported game build (signature check)"); return false; }
    if (!file_ok(why)) { logf("POOL: refused - %s (%s)", why.c_str(), kPath); return false; }
    const uintptr_t dev = ptr(g_base + RVA_DEVICE, 0);
    const uint32_t n0 = val<uint32_t>(g_base + RVA_COUNT, 0);
    if (dev != g_base + RVA_DSTORAGE) {
        logf("POOL: refused - pool device is %llx, not DirectStorage %llx", (unsigned long long)dev, (unsigned long long)(g_base + RVA_DSTORAGE));
        return false;
    }
    if (!n0 || n0 >= 0xf0) { logf("POOL: refused - pool count %u", n0); return false; }
    bool fault = false;
    int before = 0, load = 0, after = 0;
    uint32_t n1 = 0;
    lock();
    before = resolved(fault);
    if (!fault && before == 0) {
        load = seh_load(kPath);
        n1 = val<uint32_t>(g_base + RVA_COUNT, 0);
        if (load == 1) after = resolved(fault);
    }
    unlock();
    if (fault || load < 0) {
        logf("POOL: FAULT inside the engine (load %d) - stop all tests, the game may need a restart", load);
        return false;
    }
    if (before) { logf("POOL: refused - %d of our keys already resolve before the mount (collision)", before); return false; }
    uintptr_t rec = 0;
    uint32_t rn = 0;
    uint8_t live = 0, mask = 0;
    uint64_t k0 = 0;
    if (n1 == n0 + 1) {
        rec = ptr(g_base + RVA_RECORDS + 8ull * n0, 0);
        rn = val<uint32_t>(rec, 0x20); live = val<uint8_t>(rec, 0x30); mask = val<uint8_t>(rec, 0x31);
        const uintptr_t kp = ptr(rec, 0x10);
        if (kp) rd(kp, k0);
    }
    logf("POOL: load %d count %u->%u record %llx n %u live %u mask %u key0 %016llx resolved %d/5 merged %u changed %u",
         load, n0, n1, (unsigned long long)rec, rn, unsigned(live), unsigned(mask), (unsigned long long)k0, after,
         unsigned(val<uint8_t>(g_base + RVA_MERGED, 0)), unsigned(val<uint8_t>(g_base + RVA_CHANGED, 0)));
    if (load == 1 && n1 == n0 + 1 && rn == 5 && live == 1 && !mask && k0 == keys[0] && after == 5) {
        state = 1;
        logf("POOL: mounted %s, 5 private keys registered (not yet shown on anyone)", kPath);
        return true;
    }
    logf("POOL: not usable - no pool arm will run with this core");
    return false;
}
}}
