// saves_beside (0.42.5): the record of what each of the two wears and how they are built (modmee_world_<who>.txt, for the
// one standing in the world) is written beside the game. Every closing of F5 writes it, and the game waited for the disk
// there: 7 to 8 ms in the runs of 23 December, and for as long as a scanner or a sleeping drive wants. The text is taken
// on the script thread, the file lane writes it in the steps of snapshot_files.inc, one record after the other in the
// order they were given. One the disk refuses is said once and given again every five seconds, until it is written or a
// newer one takes its place. Nobody reads these files while the game runs but wself_of, once, before the first write.
struct RecordSaving {
    std::filesystem::path file;
    uint32_t who=0;
    std::string body;
    bool kept=false;
    std::atomic<bool> done{false};  // set last
};
struct RecordKeeper {
    std::shared_ptr<RecordSaving> newest;  // on its way, or refused and waiting for `again`
    double again=0;
    bool said=false;
};
RecordKeeper g_records[2];
bool record_give(RecordKeeper& k,std::shared_ptr<RecordSaving> s)
{
    if (!g_disk.give([s] {
            struct Done {
                RecordSaving& s;
                ~Done() { s.done.store(true,std::memory_order_release); }
            } over{*s};
            s->kept=save_snapshot(s->file,SnapshotKind::World,s->who,s->body);
        })) return false;
    k.newest=std::move(s);
    k.again=0;
    return true;
}
// False: there is no lane (any more), the caller writes it itself.
bool record_beside(const std::filesystem::path& file,uint32_t who,const std::string& body)
{
    if (!g_cfg.saves_beside) return false;
    auto s=std::make_shared<RecordSaving>();
    s->file=file, s->who=who, s->body=body;
    return record_give(g_records[who==PERSCHAR_JASON ? 1 : 0],std::move(s));
}
// Every tick: what became of them.
void records_take()
{
    for (auto& k:g_records) {
        if (!k.newest || !k.newest->done.load(std::memory_order_acquire)) continue;
        if (k.newest->kept) {
            if (k.said) logf("world copy: %08x is saved now",k.newest->who);
            k={};
        } else if (k.again==0) {
            if (!k.said) logf("world copy: could not save %08x, previous file unchanged - tried again every five seconds",k.newest->who);
            k.said=true;
            k.again=g_now+5.0;
        } else if (g_now>=k.again) {
            auto s=std::make_shared<RecordSaving>();
            s->file=k.newest->file, s->who=k.newest->who, s->body=k.newest->body;
            if (!record_give(k,std::move(s))) k.again=g_now+5.0;
        }
    }
}
