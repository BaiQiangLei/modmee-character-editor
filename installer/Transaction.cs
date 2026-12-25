// SPDX-License-Identifier: GPL-3.0-or-later
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;

namespace Modmee.Setup
{
    public sealed class Transaction
    {
        readonly Payload payload;
        readonly string root, history;
        public Transaction(Payload package, string target)
        {
            payload = package;
            root = new Installation(target).Root;
            history = Files.At(root, "Modmee-backups");
        }

        public string Last()
        {
            if (!Directory.Exists(history)) return null;
            foreach (var dir in Directory.GetDirectories(history).OrderByDescending(x=>x,StringComparer.Ordinal))
            {
                if (!Regex.IsMatch(Path.GetFileName(dir), @"^\d{21}-[a-f0-9]{32}$")) continue;
                if (File.Exists(Files.At(dir, "pending.txt")) || File.Exists(Files.At(dir,"installed.txt")))
                    return dir;
            }
            return null;
        }

        public bool Interrupted()
        {
            string dir = Last();
            return dir != null && File.Exists(Files.At(dir, "pending.txt"));
        }

        // One writer per installation. Never lock or edit a different runner.
        FileStream Writer()
        {
            Directory.CreateDirectory(history);
            return new FileStream(Files.At(history, "writer.lock"), FileMode.OpenOrCreate,
                FileAccess.Write, FileShare.None, 1, FileOptions.DeleteOnClose);
        }

        static void Closed(string path)
        {
            if (!File.Exists(path)) return;
            using (File.Open(path, FileMode.Open, FileAccess.Read, FileShare.None)) { }
        }

        sealed class Entry
        {
            public string Key, Old, Next, Dest, Fresh, Saved;
            // One of the two programs that a virus scanner may block or take away at any moment: in the package, in place and as
            // a copy. That never stops the other files, and it is always said (Note).
            public Helper Tool;
            public bool Dropped { get { return Tool!=null && Tool.Dropped(Old); } }
            // Why there is no new one: "-" not in the package, Unread blocked there, Taken right after it was put in place.
            // null: there is one.
            public string Lack;
            public const string Taken = "taken";
            // the old one is no longer in its place
            public bool Went;
            // while it is brought back: the old one never went, or there is no copy of it to bring back
            public bool Stays, Lost;
            // what is in its place afterwards. null: as it was before the update
            public string Left;
            public string State(string path) { return Tool!=null ? Helper.State(path) : Files.State(path); }
            public bool Shut(string state) { return Tool!=null && (state=="-" || state==Helper.Unread); }
            public void Free() { if (Tool!=null) Helper.Try(Dest, () => Closed(Dest)); else Closed(Dest); }
            public void Number(string dir,int i) { Saved=Files.At(dir, i+".bak"); Fresh=Files.At(dir, i+".new"); }
        }

        Entry Make(string dir, string key, int i)
        {
            bool config=LmbConfig.Managed(key);
            var row = new Entry { Key=key, Tool=Helper.Of(key), Next=config?null:payload.Next(key),
                Dest=config?null:Files.At(root, Payload.Relative(key)) };
            row.Number(dir, i);
            return row;
        }

        public string Install()
        {
            return Install(LmbConfig.Inspect(new Installation(root)));
        }

        internal string Install(LmbConfig approved)
        {
            payload.Verify(true);
            Note = null;
            stuck.Clear();
            using (Writer())
            {
                if (Interrupted()) throw new IOException("Recover the interrupted installation first.");
                Closed(Files.At(root, "vise_core.dll"));
                var target = new Installation(root);
                var keys = payload.Select(target);
                var config=LmbConfig.Inspect(target);
                if (config.Dest!=null) Closed(Files.At(target.LmbRoot,".launcher-start.lock"));
                if (config.Dest!=approved.Dest || config.Old!=approved.Old || config.Next!=approved.Next)
                    throw new IOException("LMB settings changed. Review the destination again.");
                if (keys.Count == 0 && !config.Changed) return null;
                string id = DateTime.UtcNow.ToString("yyyyMMddHHmmssfffffff", System.Globalization.CultureInfo.InvariantCulture)
                    + "-" + Guid.NewGuid().ToString("N");
                string dir = Files.At(history, id);
                var found = new List<Entry>();
                if (config.Changed)
                {
                    var settings=Make(dir,config.Key,0);
                    settings.Dest=config.Dest;
                    settings.Old=config.Old;
                    settings.Next=config.Next;
                    Closed(settings.Dest);
                    found.Add(settings);
                }
                // The two helpers are the last files: whatever stops the installation before their turn leaves the old ones in place.
                foreach (string key in keys.OrderBy(Helper.Turn))
                {
                    var row = Make(dir, key, found.Count);
                    row.Free();
                    row.Old = row.State(row.Dest);
                    found.Add(row);
                }
                Directory.CreateDirectory(dir);
                // All copies and original hashes must be ready before replacing the first file.
                var rows = new List<Entry>();
                foreach (var row in found)
                {
                    row.Number(dir, rows.Count);
                    string ready = null;
                    if (LmbConfig.Managed(row.Key)) File.WriteAllBytes(row.Fresh,config.Bytes);
                    else Payload.Use(row.Key, null, () => {
                        string from = Files.At(payload.Root, row.Key);
                        Action take = () => { File.Copy(from, row.Fresh); ready = Files.Hash(row.Fresh); };
                        if (row.Tool==null) take();
                        else if (!payload.Has(row.Tool)) row.Lack = "-";
                        else if (!Helper.Try(from, take)) row.Lack = File.Exists(from) ? Helper.Unread : "-";
                    });
                    if (row.Lack != null)
                    {
                        // Without a new one there is nothing to do, unless an old one that setup knows has to go.
                        if (Remove(row.Fresh) && !row.Tool.Knows(row.Old)) continue;
                    }
                    else if ((ready ?? Files.Hash(row.Fresh)) != row.Next) throw new IOException("Package changed.");
                    rows.Add(row);
                    if (row.Old == "-" || row.Dropped) continue;
                    Action copy = () => File.Copy(row.Dest, row.Saved), same = () => {
                        if (Files.Hash(row.Saved) != row.Old) throw new IOException("File changed during backup.");
                    };
                    if (row.Tool==null) { copy(); same(); }
                    else if (!Helper.Try(row.Dest, copy) || !Helper.Try(row.Saved, same))
                    {
                        row.Old = Helper.Unread;
                        if (!Remove(row.Saved)) stuck.Add(row.Saved, row.Tool);
                    }
                }
                if (rows.Count == 0)
                {
                    try { Directory.Delete(dir); }
                    catch (IOException) { }
                    catch (UnauthorizedAccessException) { }
                    Note = Lacking(found, false, false);
                    return null;
                }
                var pending = Files.At(dir,"pending.txt");
                var manifest = rows.Select(r=>r.Key+" "+r.Old+" "+r.Next).ToArray();
                File.WriteAllLines(Files.At(dir,"writing.txt"), manifest, Encoding.UTF8);
                File.Move(Files.At(dir,"writing.txt"), pending);
                bool nothing;
                try
                {
                    foreach (var row in rows)
                    {
                        Directory.CreateDirectory(Path.GetDirectoryName(row.Dest));
                        Files.NoLinks(row.Dest);
                        string state = row.State(row.Dest);
                        if (state != row.Old && !row.Shut(state) && row.Old != Helper.Unread)
                            throw new IOException("File changed: "+row.Dest);
                        string written = null;
                        Action put = () => {
                            if (row.Tool!=null) { written = Put(row, state); return; }
                            if (row.Old == "-") File.Move(row.Fresh, row.Dest);
                            else File.Replace(row.Fresh, row.Dest, null);
                            written = Files.Hash(row.Dest);
                        };
                        if (LmbConfig.Managed(row.Key)) put(); else Payload.Use(row.Key, row.Dest, put);
                        if (written != row.Next && row.Lack == null) throw new IOException("Write failed: "+row.Dest);
                    }
                    // Only a helper was new, and a scanner took it: then there is no update that could be undone.
                    nothing = rows.All(r=>r.Lack!=null && r.State(r.Dest)==r.Old);
                    File.Move(pending, Files.At(dir, nothing ? "restored.txt" : "installed.txt"));
                }
                catch (Exception failure)
                {
                    try { Restore(dir); }
                    catch (Exception rollback)
                    {
                        throw new IOException("Install stopped. Close the game and use Recover. "+failure.Message+
                            "\n"+rollback.Message+"\nBackup: "+dir);
                    }
                    throw new IOException("Rolled back the failed install. "+failure.Message+(Note==null?"":"\n\n"+Note));
                }
                string lacking = Lacking(found, !nothing, false);
                if (nothing) { Note = lacking; return null; }
                Sweep(rows);
                var said = new[] { lacking, LeftOut(found), Note }.Where(s=>s!=null).ToArray();
                Note = said.Length==0 ? null : String.Join("\n\n", said);
                return dir;
            }
        }

        // What setup did with the helpers, for the message at the end. null: nothing to say.
        public string Note { get; private set; }

        // One of the two helpers. The new one has to be in order before the old one goes, and a blocked file cannot be replaced in
        // one step. A scanner may take the new one at any moment: then there is none (Lack), and an old one that setup knows goes
        // all the same. It never stays with a newer version, as the new one never stays with an older one (Back).
        static string Put(Entry row,string state)
        {
            string written = null;
            row.Went = row.Lack == null && !row.Shut(state) && Helper.Swap(row.Fresh, row.Dest, state);
            if (!row.Went)
            {
                if (row.Lack == null && !Helper.Try(row.Fresh, () => {
                    if (Files.Hash(row.Fresh) != row.Next) throw new IOException("Package changed.");
                })) row.Lack = Entry.Taken;
                if (row.Lack != null && !row.Tool.Knows(row.Old)) return null;
                if (!Remove(row.Dest))
                {
                    // A scanner that blocks the old one may refuse to delete it too. Then it stays, and setup says so.
                    if (row.State(row.Dest) == Helper.Unread) { row.Lack = row.Lack ?? Entry.Taken; return null; }
                    File.Delete(row.Dest);
                }
                row.Went = true;
                if (row.Lack == null && !Helper.Try(row.Fresh, () => File.Move(row.Fresh, row.Dest))) row.Lack = Entry.Taken;
            }
            if (row.Lack == null && !Helper.Try(row.Dest, () => written = Files.Hash(row.Dest))) row.Lack = Entry.Taken;
            return written;
        }

        static string Some(ICollection<Helper> list, string one, string two)
        {
            return list.Count==0 ? null : String.Format(list.Count==1 ? one : two, Helper.Names(list));
        }

        static string Join(IEnumerable<string> said)
        {
            string text = String.Join(" ", said.Where(s=>s!=null));
            return text=="" ? null : text;
        }

        // New: what is in its place now is the one of this package
        sealed class Gap { public Helper Tool; public string Lack, Here; public bool Goes, New; }

        // The helpers that are not in the game after an installation, or will not be. rows: null before it
        List<Gap> Gaps(List<Entry> rows)
        {
            var gaps = new List<Gap>();
            foreach (var tool in Helper.All.OrderBy(h=>h.Name,StringComparer.Ordinal))
            {
                if (!payload.Has(tool)) continue;
                string next = payload.Next(tool.Key), here;
                try { here = Helper.State(Files.At(root, Payload.Relative(tool.Key))); }
                catch (IOException) { continue; }
                var row = rows==null ? null : rows.FirstOrDefault(r=>r.Tool==tool);
                string lack = row!=null ? row.Lack ?? Entry.Taken : payload.Lack(tool);
                if (here!=next && lack!=null) gaps.Add(new Gap { Tool=tool, Lack=lack, Here=here, New=row!=null && row.Went,
                    Goes=row!=null ? row.Went && row.Dropped : rows==null && tool.Knows(here) });
            }
            return gaps;
        }

        // Which helpers are not installed, why, and what is missing without them. One text for a file that a scanner took and for
        // a package that never had it: setup cannot tell the two apart. more: other files are installed. brief: for the window.
        string Lacking(List<Entry> rows, bool more, bool brief)
        {
            var gaps = Gaps(rows);
            if (gaps.Count==0) return null;
            bool done = rows!=null;
            Func<Func<Gap,bool>,List<Helper>> which = f => gaps.Where(f).Select(g=>g.Tool).ToList();
            var none = which(g=>g.Lack=="-");
            var without = which(g=>g.Here=="-" || g.Here==Helper.Unread || g.Goes);
            string it = gaps.Count==1 ? "it" : "them", left = done ? "left" : "leaves";
            var said = new List<string> {
                Some(none, "{0} is not in this package.", "{0} are not in this package."),
                Some(which(g=>g.Lack==Helper.Unread), "Windows does not let setup read {0}.", "Windows does not let setup read {0}."),
                Some(which(g=>g.Lack==Entry.Taken), "{0} was blocked or taken away during the installation.",
                    "{0} were blocked or taken away during the installation."),
                !more ? "Everything else is up to date." : done ? "Everything else is installed." : "Everything else gets installed.",
                without.Count==0 ? null : "Without "+(without.Count==gaps.Count ? it : Helper.Names(without))+", Modmee cannot "+Helper.Cannots(without)+"." };
            if (!brief)
            {
                said.Add(Some(which(g=>g.Goes), "The old {0} "+(done ? "went" : "goes")+" too: it does not fit this version.",
                    "The old {0} "+(done ? "went" : "go")+" too: they do not fit this version."));
                said.Add(Some(which(g=>g.Here==Helper.Unread && !g.New), "The {0} in your game is blocked, and setup "+left+" it there.",
                    "The {0} in your game are blocked, and setup "+left+" them there."));
                said.Add(Some(which(g=>g.Here!="-" && g.Here!=Helper.Unread && !g.Goes), "Setup does not know the {0} in your game and "+left+" it there.",
                    "Setup does not know the {0} in your game and "+left+" them there."));
            }
            said.Add(none.Count==0 ? "Most often a virus scanner does this." :
                Some(none, "If your ZIP should have it, a virus scanner most likely took it away.", "If your ZIP should have them, a virus scanner most likely took them away."));
            if (done) said.Add("To add "+it+" later, run setup from a complete ZIP of this version.");
            return Join(said);
        }

        // The same before the installation. null: the package has what the game needs.
        public string Missing(bool more, bool brief) { return Lacking(null, more, brief); }

        // A helper that this version does not have, and what becomes of an old one in the game. No scanner has anything to do with
        // that, so nothing here talks about one. rows: null before the installation. null: there is none in the game
        string LeftOut(List<Entry> rows)
        {
            var said = new List<string>();
            foreach (var tool in Helper.All.Where(h=>!payload.Has(h)))
            {
                string here;
                try { here = Helper.State(Files.At(root, Payload.Relative(tool.Key))); }
                catch (IOException) { continue; }
                bool went = rows!=null && rows.Any(r=>r.Tool==tool && r.Went);
                if (here=="-" && !went) continue;
                said.Add(tool.Name+" is not part of this version"+(went ? ", so the old one went." : tool.Knows(here) ? ", so the old one goes." :
                    (here==Helper.Unread ? ". The one in your game is blocked, and setup " : ". Setup does not know the one in your game and ")+
                    (rows!=null ? "left" : "leaves")+" it there."));
                if (tool==Helper.Online) said.Add("F5 > Models works without it. Downloads there need your own Sketchfab API token.");
            }
            return Join(said);
        }

        // The same before the installation
        public string Dropped() { return LeftOut(null); }

        // Old helpers and their state, in the words of a sentence. done: after the installation
        static string NotKept(IEnumerable<KeyValuePair<Helper,string>> old, bool done)
        {
            Func<bool,string> part = unread => {
                var list = old.Where(o=>(o.Value==Helper.Unread)==unread).Select(o=>o.Key).ToList();
                if (list.Count==0) return null;
                bool one = list.Count==1;
                string titles = Helper.Titles(list);
                return "T"+titles.Substring(1)+(done ? one ? " was" : " were" : one ? " is" : " are")+" not kept in the backup, because "+
                    (unread ? (one ? "it is" : "they are")+" blocked, most often by a virus scanner." : Why(list));
            };
            return Join(new[] { part(false), part(true) });
        }

        // True for each old one that setup knows: it says nothing about the one in front of the player
        static string Why(ICollection<Helper> list) { return "some virus scanners block older versions of "+(list.Count==1 ? "it." : "them."); }

        // The old helpers in the game that this installation replaces without a copy
        List<KeyValuePair<Helper,string>> Bare()
        {
            return Helper.All.OrderBy(h=>h.Name,StringComparer.Ordinal)
                .Select(h=>new KeyValuePair<Helper,string>(h, Helper.State(Files.At(root, Payload.Relative(h.Key)))))
                .Where(p=>p.Key.Dropped(p.Value) && payload.Changes(p.Key, p.Value)).ToList();
        }

        public string Unkept() { return NotKept(Bare(), false); }
        public string Except() { var bare = Bare(); return bare.Count==0 ? "" : ", except the old "+Helper.Names(bare.Select(p=>p.Key)); }

        // Files in Modmee-backups that could not be deleted
        readonly Dictionary<string,Helper> stuck = new Dictionary<string,Helper>();

        static bool Remove(string path)
        {
            try { File.Delete(path); return true; }
            catch (IOException) { return false; }
            catch (UnauthorizedAccessException) { return false; }
        }

        // Older setups kept copies of the old helpers. The journal beside a copy says what it is, so none is opened. A backup that
        // is not exactly as those setups left it is not touched, and nothing here can stop a finished installation.
        void Sweep(List<Entry> rows)
        {
            var bare = rows.Where(r=>r.Went && r.Dropped).OrderBy(r=>r.Tool.Name,StringComparer.Ordinal).ToList();
            string unkept = bare.Count==0 ? null :
                NotKept(bare.Select(r=>new KeyValuePair<Helper,string>(r.Tool,r.Old)), true)+" Undo last install brings back everything else.";
            var gone = new List<Helper>();
            try
            {
                foreach (var dir in Directory.GetDirectories(history))
                foreach (var copy in OldCopies(dir))
                {
                    bool may = true;
                    try { Helper.Ask(copy.Key); }
                    catch (IOException) { may = false; }
                    catch (UnauthorizedAccessException) { may = false; }
                    if (may && Remove(copy.Key)) gone.Add(copy.Value); else stuck[copy.Key] = copy.Value;
                }
            }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
            Func<int,string> copies = n => n==1 ? " copy" : " copies";
            Func<IEnumerable<Helper>,List<Helper>> which = list => list.Distinct().OrderBy(h=>h.Name,StringComparer.Ordinal).ToList();
            Note = unkept;
            if (gone.Count > 0)
            {
                var kinds = which(gone);
                string of = !kinds.SequenceEqual(bare.Select(r=>r.Tool)) ? Helper.Titles(kinds) : kinds.Count==1 ? "it" : "them";
                Note = unkept!=null ? unkept+" Setup also deleted "+gone.Count+" older"+copies(gone.Count)+" of "+of+" from Modmee-backups." :
                    "Setup deleted "+gone.Count+copies(gone.Count)+" of "+of+" from Modmee-backups, because "+Why(kinds);
            }
            if (stuck.Count > 0)
            {
                var kinds = which(stuck.Values);
                Note = (Note ?? "Setup deletes the copies of "+Helper.Titles(kinds)+" from Modmee-backups, because "+Why(kinds))+"\n\n"+
                    stuck.Count+copies(stuck.Count)+" could not be deleted. You can delete "+(stuck.Count==1 ? "it" : "them")+" yourself:\n"+String.Join("\n",stuck.Keys);
            }
        }

        // The copies of old helpers that setup knows, in one finished backup
        static List<KeyValuePair<string,Helper>> OldCopies(string dir)
        {
            var copies = new List<KeyValuePair<string,Helper>>();
            var none = new List<KeyValuePair<string,Helper>>();
            if (!Regex.IsMatch(Path.GetFileName(dir), @"^\d{21}-[a-f0-9]{32}$")) return none;
            try
            {
                string installed = Files.At(dir,"installed.txt"), restored = Files.At(dir,"restored.txt");
                if (File.Exists(Files.At(dir,"pending.txt")) || File.Exists(installed)==File.Exists(restored)) return none;
                string journal = File.Exists(installed) ? installed : restored;
                if (new FileInfo(journal).Length > 32768) return none;
                var seen = new HashSet<string>();
                foreach (var line in File.ReadAllLines(journal))
                {
                    var parts = line.Split(' ');
                    long size;
                    if (parts.Length != 3 || !Regex.IsMatch(parts[1], "^(-|[0-9a-f]{64})$") || !Regex.IsMatch(parts[2], "^[0-9a-f]{64}$") ||
                        !seen.Add(parts[0])) return none;
                    var tool = Helper.Of(parts[0]);
                    if (tool == null || !tool.Known.TryGetValue(parts[1], out size)) continue;
                    string saved = Files.At(dir,(seen.Count-1)+".bak");
                    if (File.Exists(saved) && new FileInfo(saved).Length == size) copies.Add(new KeyValuePair<string,Helper>(saved, tool));
                }
                return copies;
            }
            catch (IOException) { return none; }
            catch (UnauthorizedAccessException) { return none; }
        }

        // LMB may reserialize lmb.toml on first launch. A later edit must
        // neither be overwritten nor prevent uninstalling the editor.
        public string KeptConfig { get; private set; }

        public void Undo(string expected)
        {
            Stuck = false;
            using (Writer())
            {
                string dir = Last();
                if (dir == null || !String.Equals(dir, expected, StringComparison.OrdinalIgnoreCase))
                    throw new IOException("Backup changed. Refresh the installation.");
                Closed(Files.At(root,"vise_core.dll"));
                KeptConfig=null;
                try { Restore(dir,true); }
                catch (Exception e) { Stuck = !began && !InUse(e) && Interrupted(); throw; }
            }
        }

        // Recover of a stopped operation was refused before it touched a file, and trying again changes nothing: a list that is cut
        // off, a copy that is gone, a file that somebody changed since. Install waits for Recover, so without another way there
        // is no way on at all. The window offers SetAside then.
        public bool Stuck { get; private set; }
        bool began; // Restore is past its checks: from there on files change

        // Another program has a file open (32, 33), most often the game: closing it helps, and nothing else is needed. Or Windows lets
        // nobody at the file (5: a virus scanner holds it back, or setup has no rights there): Install would stop at the same file.
        static bool InUse(Exception e)
        {
            return e is UnauthorizedAccessException || e.HResult == unchecked((int)0x80070020) || e.HResult == unchecked((int)0x80070021);
        }

        public const string Aside = "Modmee-backups-old";

        // The question before SetAside. reason: what Recover said
        public static string AsideQuestion(string reason)
        {
            return "Setup cannot bring the previous files back:\n\n"+reason+"\n\n"+
                "You can go on without them. Setup then moves the backup of the stopped operation to "+Aside+", next to Modmee-backups. "+
                "Nothing is deleted, and no file of the game changes. After that, Install Modmee works again and puts all files of this version in place.\n\n"+
                "Move the backup now? With Cancel everything stays as it is, and you can try Recover again.";
        }

        // Takes the backup of a stopped operation out of the way, as it is. Files of the game stay as they are.
        public string SetAside(string expected)
        {
            using (Writer())
            {
                string dir = Last();
                if (dir == null || !String.Equals(dir, expected, StringComparison.OrdinalIgnoreCase) || !Interrupted())
                    throw new IOException("Backup changed. Refresh the installation.");
                string old = Files.At(root, Aside), to = Files.At(old, Path.GetFileName(dir));
                Directory.CreateDirectory(old);
                Directory.Move(dir, to);
                Stuck = false;
                return to;
            }
        }

        void Restore(string dir,bool undo=false)
        {
            Note = null;
            began = false;
            string journal = Files.At(dir, "pending.txt");
            if (!File.Exists(journal)) journal = Files.At(dir, "installed.txt");
            if (new FileInfo(journal).Length > 32768) throw new IOException("Invalid journal.");
            var rows = new List<Entry>();
            foreach (var line in File.ReadAllLines(journal))
            {
                var parts = line.Split(' ');
                if (parts.Length != 3 || !Regex.IsMatch(parts[1], "^(-|[0-9a-f]{64})$") ||
                    rows.Any(r=>r.Key==parts[0])) throw new IOException("Invalid backup entry.");
                var row = Make(dir, parts[0], rows.Count);
                if (LmbConfig.Managed(row.Key))
                {
                    if (rows.Count!=0) throw new IOException("Unexpected LMB journal entry.");
                    row.Dest=LmbConfig.RestorePath(new Installation(root),row.Key,row.Saved,parts[1],parts[2]);
                    row.Next=parts[2];
                }
                // Stopped half-way by another version of setup: its list says what it put there. To send the player back to that one
                // is no way on: it does not start when a scanner took a file out of its package, and Install waits for Recover.
                if (row.Next != parts[2] && Path.GetFileName(journal) != "pending.txt")
                    throw new IOException("Use the original version of the installer to undo these files.");
                row.Next = parts[2];
                row.Old = parts[1];
                string current = row.State(row.Dest);
                if (row.Old != "-")
                {
                    string saved = row.State(row.Saved);
                    row.Lost = row.Shut(saved) || row.Old == Helper.Unread;
                    // Nobody needs the copy of a file that is still, or again, the old one. Without the other copies there is no way
                    // back, and a cut-off update then says how to go on.
                    if (!row.Lost && saved != row.Old && current != row.Old)
                        throw new IOException("Original backup missing or changed: "+row.Saved+(Path.GetFileName(journal) == "installed.txt" ? "" :
                            "\n\nSetup cannot go back without it. To install again instead, move this folder out of Modmee-backups:\n"+dir));
                }
                // Which one is a blocked helper in place? The old one, as long as the new one still waits in the backup. And when the
                // old one could not be read, whatever is there now and is not the new one stays.
                row.Stays = row.Tool!=null && current != "-" &&
                    (current == Helper.Unread ? File.Exists(row.Fresh) : row.Old == Helper.Unread && current != parts[2]);
                // A file that is simply gone is no newer edit: it is put back. The launcher's settings are not ours, and Undo leaves
                // them as they are.
                bool settings = undo && LmbConfig.Managed(row.Key);
                if (current != row.Old && !row.Stays && !row.Shut(current) && (current != "-" || settings))
                {
                    if (current != parts[2])
                    {
                        if (!settings)
                            throw new IOException("A newer edit is present. Kept "+row.Dest+
                                "\n\nTo go back all the same, move that file to another folder and start again.");
                        KeptConfig=row.Dest;
                    }
                    else row.Free();
                }
                rows.Add(row);
            }
            if (rows.Count == 0) throw new IOException("Empty backup journal.");
            began = true;
            if (Path.GetFileName(journal) == "installed.txt")
            {
                string pending = Files.At(dir,"pending.txt");
                File.Move(journal,pending);
                journal = pending;
            }
            rows.Reverse();
            foreach (var row in rows)
            {
                if (undo && row.Dest==KeptConfig) continue;
                Files.NoLinks(row.Dest);
                if (row.Tool!=null) { Back(dir, row); continue; }
                var current = Files.State(row.Dest);
                if (current == row.Old) continue;
                if (current != row.Next && current != "-") throw new IOException("File changed. Kept "+row.Dest);
                if (row.Old == "-")
                {
                    // Keep files added by this installation in the backup instead of deleting them.
                    File.Move(row.Dest, Files.At(dir, Guid.NewGuid().ToString("N")+".removed"));
                }
                else
                {
                    var temp = Files.At(dir,Guid.NewGuid().ToString("N")+".restore");
                    File.Copy(row.Saved,temp);
                    if (Files.Hash(temp) != row.Old) throw new IOException("Backup changed.");
                    // Windows replaces no read-only file. What is in place now is the file of the update, unchanged.
                    Writable(temp);
                    if (current == "-") Place(temp,row.Dest);
                    else { Writable(row.Dest); File.Replace(temp,row.Dest,null); }
                }
                if (Files.State(row.Dest) != row.Old) throw new IOException("Restore failed. Retry recovery.");
            }
            File.Move(journal,Files.At(dir,"restored.txt"));
            Note = NotBack(rows);
        }

        static void Writable(string path)
        {
            var kind = File.GetAttributes(path);
            if ((kind & FileAttributes.ReadOnly) != 0) File.SetAttributes(path, kind & ~FileAttributes.ReadOnly);
        }

        // Puts a file where none is. Its folder can be gone too.
        static void Place(string from, string to)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(to));
            File.Move(from, to);
        }

        // The old helper comes back when there is a copy of it. The new one never stays with an older version: its F5 would start
        // a program that it does not know, without the file it says in plain words what is missing.
        void Back(string dir,Entry row)
        {
            string current = row.State(row.Dest);
            if (row.Stays) return;
            if (current != row.Old && current != row.Next && !row.Shut(current)) throw new IOException("File changed. Kept "+row.Dest);
            if (current != row.Old && row.Old != "-" && !row.Lost)
            {
                var temp = Files.At(dir,Guid.NewGuid().ToString("N")+".restore");
                Action copy = () => {
                    File.Copy(row.Saved,temp);
                    if (Files.Hash(temp) != row.Old) throw new IOException("Backup changed.");
                    Writable(temp);
                }, put = () => {
                    if (File.Exists(temp)) Place(temp,row.Dest);
                    if (Files.Hash(row.Dest) != row.Old) throw new IOException("Restore failed. Retry recovery.");
                };
                // Read-only files: as in Restore. When Windows does not let setup change that, the next step says so.
                if (current == row.Next)
                    try { Writable(row.Dest); }
                    catch (IOException) { }
                    catch (UnauthorizedAccessException) { }
                // A blocked file cannot be replaced in one step. When Windows stops halfway, the place is empty and the copy still there.
                if (!Helper.Try(row.Saved, copy) || current == Helper.Unread && !Remove(row.Dest) ||
                    current == row.Next && !Helper.Swap(temp, row.Dest, current) && File.Exists(row.Dest) ||
                    !Helper.Try(row.Dest, put)) Remove(temp);
                current = row.State(row.Dest);
            }
            if (current == row.Next && current != row.Old)
            {
                Helper.Try(row.Dest, () => File.Move(row.Dest, Files.At(dir,Guid.NewGuid().ToString("N")+".removed")));
                current = row.State(row.Dest);
            }
            if (current != row.Old || current == Helper.Unread) row.Left = current;
        }

        // The helpers that are not as they were before the update, and how to get them back
        static string NotBack(IEnumerable<Entry> rows)
        {
            var open = rows.Where(r=>r.Left!=null).OrderBy(r=>r.Tool.Name,StringComparer.Ordinal).ToList();
            Func<Func<Entry,bool>,List<Helper>> which = f => open.Where(f).Select(r=>r.Tool).ToList();
            var lost = which(r=>r.Old!="-" && !r.Dropped);
            var gone = which(r=>r.Left=="-");
            string them = lost.Count==1 ? "it" : "them";
            return Join(new[] {
                NotKept(open.Where(r=>r.Dropped).Select(r=>new KeyValuePair<Helper,string>(r.Tool,r.Old)), true),
                lost.Count==0 ? null : "Setup could not bring back "+Helper.Titles(lost)+". Most often a virus scanner took "+them+" away or blocks "+them+".",
                Some(which(r=>r.Left!="-"), "{0} in plugins\\modmee_core is blocked, most often by a virus scanner, so setup left it there.",
                    "{0} in plugins\\modmee_core are blocked, most often by a virus scanner, so setup left them there."),
                gone.Count==0 ? null : "Without "+(gone.Count==1 ? "it" : "them")+" the older version cannot "+Helper.Befores(gone)+
                    (gone.Count==1 ? ", and F5 says that this file is missing. To get it back, " : ". F5 says that these files are missing. To get them back, ")+
                    "install that version from its own ZIP." });
        }
    }
}
