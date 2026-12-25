// SPDX-License-Identifier: GPL-3.0-or-later
// Setup and the two programs that a virus scanner may block or take away (modmee_garment.exe, modmee_online.exe): the real setup
// code on made-up folders and made-up packages. installer_backup.py compiles this with the sources; on Windows it is also
// compiled against the finished Install Modmee.exe. Every "program" here is a line of text, and a scanner is a function that
// setup asks before it touches one. Nothing outside the current folder is read or written.
// The groups up to Sweeps run once for each of the two. Without is about a package that lacks one of them, or both.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using Modmee.Setup;

class InstallerBackup
{
    const string Plugin = "editor/plugins/modmee.asi", Core = "editor/plugins/modmee_core/modmee_core.dll",
        Data = "editor/plugins/modmee_core/character.bin", Garment = "editor/plugins/modmee_core/modmee_garment.exe",
        Online = "editor/plugins/modmee_core/modmee_online.exe", Unread = "0000000000000000000000000000000000000000000000000000000000000000";
    // The program that this round is about. The names below say converter for both.
    static string Converter = Garment, Name = "modmee_garment.exe", Title = "the old converter (modmee_garment.exe)";
    static string Place { get { return "plugins/modmee_core/" + Name; } }
    const string Old1 = "old converter, the first", Old2 = "old converter, number two", Old3 = "old converter, version three",
        New = "the converter of this version", Own = "a converter that somebody built", Last = "the converter of the version before this one";
    // SHA-256 and size of the two in the public ZIP of the version before this one
    static string LastVersion { get { return Converter == Garment ? "0.42.7" : "0.42.4"; } }
    static string LastHash { get { return Converter == Garment ? "ab9902915de700d88d2c2eba7092b532b719abe42b675798460482af32845004" :
        "31ec2184ac9e0bb65249ce79ede053bde2a9b1dce2561071d05483d79d54e7eb"; } }
    static long LastSize { get { return Converter == Garment ? 2000896 : 775680; } }
    const BindingFlags Hidden = BindingFlags.Static | BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public;
    // OldConverter: the setup before this one, which knew only the converter. null: one that has no rule at all
    static readonly Type Rules = typeof(Payload).Assembly.GetType("Modmee.Setup.Helper") ?? typeof(Payload).Assembly.GetType("Modmee.Setup.OldConverter");
    static readonly Dictionary<string, long> Nothing = new Dictionary<string, long>();
    static string work;
    static int wrong, ran;
    static Payload files;

    static void Case(string label, Action body)
    {
        ran++;
        string fault = null;
        try { body(); }
        catch (Exception e) { fault = e is TargetInvocationException && e.InnerException != null ? e.InnerException.ToString() : e.Message; }
        finally { Scanner(null); }
        if (fault != null) wrong++;
        if (Converter != Garment) label = Name + ": " + label.Replace("converter", "program");
        Console.WriteLine((fault == null ? "ok     " : "WRONG  ") + label + (fault == null ? "" : "  | " + fault.Replace("\r", "").Replace("\n", " / ")));
    }

    static void Need(bool ok, string what) { if (!ok) throw new Exception(what); }

    static string Refused(Action step, string what)
    {
        try { step(); }
        catch (IOException e) { return e.Message; }
        catch (UnauthorizedAccessException e) { return e.Message; }
        throw new Exception("went through: " + what);
    }

    static string Put(string root, string name, string text)
    {
        string path = Path.Combine(root, name.Replace('/', Path.DirectorySeparatorChar));
        Directory.CreateDirectory(Path.GetDirectoryName(path));
        File.WriteAllText(path, text, new UTF8Encoding(false));
        return path;
    }

    static string At(string root, string name) { return Path.Combine(root, name.Replace('/', Path.DirectorySeparatorChar)); }
    static bool Is(string root, string name, string text) { return File.Exists(At(root, name)) && File.ReadAllText(At(root, name)) == text; }
    static string Relative(string key) { return key.Substring(key.IndexOf('/') + 1); }

    static string Hash(string text)
    {
        string path = Path.Combine(work, "text.tmp");
        File.WriteAllText(path, text, new UTF8Encoding(false));
        return Files.Hash(path);
    }

    // The list of old ones for the program of this round
    static Dictionary<string, long> Known()
    {
        if (Rules == null) return Nothing;
        var of = Rules.GetMethod("Of", Hidden);
        if (of == null && Converter != Garment) return Nothing;
        return (Dictionary<string, long>)Rules.GetField("Known", Hidden).GetValue(of == null ? null : of.Invoke(null, new object[] { Converter }));
    }

    static void Know(string text) { Known()[Hash(text)] = Encoding.UTF8.GetByteCount(text); }

    static void About(string key)
    {
        Converter = key; Name = key.Substring(key.LastIndexOf('/') + 1);
        Title = (key == Garment ? "the old converter (" : "the old download program (") + Name + ")";
    }

    // Stands in the place of Windows whenever setup is about to touch a converter
    static void Scanner(Action<string> answer)
    {
        if (Rules != null) Rules.GetField("Ask", Hidden).SetValue(null, answer ?? delegate { });
        else if (answer != null) throw new Exception("this setup has no way around a converter it may not read");
    }

    // What Windows answers: 225 and 226 name a virus, 5 is a refusal, 32 and 33 a file in use
    static Exception Virus(int code)
    {
        if (code == 5) return new UnauthorizedAccessException("Access to the path is denied.");
        return new IOException(code < 200 ? "The process cannot access the file because it is being used by another process." :
            "Operation did not complete successfully because the file contains a virus or potentially unwanted software.", unchecked((int)0x80070000) | code);
    }

    static string Note(Transaction tx)
    {
        var said = typeof(Transaction).GetProperty("Note");
        return said == null ? null : (string)said.GetValue(tx, null);
    }

    static void Says(string words, string[] needed, params string[] never)
    {
        string flat = (words ?? "(nothing)").Replace("\r", "").Replace("\n", " ");
        foreach (var n in needed) Need(flat.IndexOf(n, StringComparison.OrdinalIgnoreCase) >= 0, "not said: " + n + ". It says: " + flat);
        foreach (var n in never.Concat(new[] { "trojan", "turn off", "switch off", "disable", "exclusion", "exception", "whitelist" }))
            Need(flat.IndexOf(n, StringComparison.OrdinalIgnoreCase) < 0, "should not say: " + n + ". It says: " + flat);
    }

    static Payload Package(string name, params string[] content)
    {
        string folder = Path.Combine(work, "packages", name);
        Directory.CreateDirectory(folder);
        var package = new Payload(folder);
        var expected = (Dictionary<string, string>)typeof(Payload).GetField("Expected", Hidden).GetValue(package);
        expected.Clear();
        foreach (var file in content)
        {
            int cut = file.IndexOf('=');
            expected[file.Substring(0, cut)] = Files.Hash(Put(folder, file.Substring(0, cut), file.Substring(cut + 1)));
        }
        return package;
    }

    static string Fresh(string name, string converter)
    {
        string root = Path.Combine(work, "games", name);
        Put(root, "vise_core.dll", "old runtime");
        Put(root, "vise-bundle.json", "{\"platform\":\"windows-x64\",\"version\":\"0.5.2\",\"core_library\":\"vise_core.dll\"," +
            "\"schema\":\"vise.bundle_manifest.v1\",\"target_build\":\"1.0.2.1\"}");
        Put(root, "plugins/vise-menu.asi", "menu");
        Put(root, "plugins/modmee.ini", "my settings");
        Put(root, "plugins/modmee.asi", "old plugin");
        Put(root, "plugins/modmee_core/modmee_core.dll", "old core");
        if (converter != null) Put(root, Place, converter);
        return root;
    }

    // Everything but the backups: name and content
    static List<string> Snapshot(string root)
    {
        string kept = Path.DirectorySeparatorChar + "Modmee-backups" + Path.DirectorySeparatorChar;
        return Directory.GetFiles(root, "*", SearchOption.AllDirectories).Where(f => !f.Contains(kept))
            .OrderBy(f => f, StringComparer.Ordinal).Select(f => f.Substring(root.Length + 1).Replace('\\', '/') + " " + Files.Hash(f)).ToList();
    }

    static List<string> Backups(string root)
    {
        string history = Path.Combine(root, "Modmee-backups");
        if (!Directory.Exists(history)) return new List<string>();
        return Directory.GetFiles(history, "*", SearchOption.AllDirectories).OrderBy(f => f, StringComparer.Ordinal)
            .Select(f => f.Substring(history.Length + 1).Replace('\\', '/') + " " + Files.Hash(f)).ToList();
    }

    static int Copies(string root, string text) { string hash = Hash(text); return Backups(root).Count(f => f.EndsWith(" " + hash)); }

    static void Same(IEnumerable<string> now, IEnumerable<string> then, string what)
    {
        var more = now.Except(then).ToArray(); var less = then.Except(now).ToArray();
        Need(more.Length == 0 && less.Length == 0, what + ": new or changed: " + String.Join(", ", more) + " | missing: " + String.Join(", ", less));
    }

    static IEnumerable<string> Without(IEnumerable<string> shot, string name) { return shot.Where(f => !f.StartsWith(name + " ")); }

    static string[] Journal(string dir, string name) { return File.ReadAllLines(Path.Combine(dir, name)); }

    // What the setups of 0.40.0 to 0.42.4 did with every file they changed, in their order and with their names
    static string OldSetup(string root, int number, string journal, params string[] content)
    {
        string dir = Path.Combine(root, "Modmee-backups", "2026122" + number + "1020301234567-" + new string((char)('a' + number), 32).Substring(0, 32));
        Need(Path.GetFileName(dir).Length == 54, "the name of the folder");
        Directory.CreateDirectory(dir);
        var lines = new List<string>();
        foreach (var file in content)
        {
            int cut = file.IndexOf('=');
            string key = file.Substring(0, cut), text = file.Substring(cut + 1), dest = key.StartsWith("lmb/") ?
                Path.Combine(root, "..", "..", Relative(key)) : At(root, Relative(key));
            string old = File.Exists(dest) ? Files.Hash(dest) : "-";
            if (old != "-") File.Copy(dest, Path.Combine(dir, lines.Count + ".bak"));
            Directory.CreateDirectory(Path.GetDirectoryName(dest));
            File.WriteAllText(dest, text, new UTF8Encoding(false));
            lines.Add(key + " " + old + " " + Files.Hash(dest));
        }
        File.WriteAllLines(Path.Combine(dir, journal), lines.ToArray(), Encoding.UTF8);
        return dir;
    }

    static string[] Lost { get { return new[] { Name, "was not kept in the backup", "because some virus scanners block older versions of it" }; } }
    static string[] Shut { get { return new[] { Name, "was not kept in the backup, because", "virus scanner", "block" }; } }
    static readonly string[] Missing = { "F5 says that this file is missing", "its own ZIP" };

    static void Updates()
    {
        Case("an old converter is replaced without a copy, everything else is in the backup", () => {
            string root = Fresh("plain", Old1);
            var tx = new Transaction(files, root);
            string dir = tx.Install();
            Need(files.Select(new Installation(root)).Count == 0, "the update is not complete");
            Need(Is(root, Place, New), "the new converter is not there");
            Need(Copies(root, Old1) == 0, "a copy of the old converter lies in Modmee-backups");
            Need(Copies(root, "old plugin") == 1 && Copies(root, "old core") == 1, "another file is missing in the backup");
            Need(Journal(dir, "installed.txt").Contains(Converter + " " + Hash(Old1) + " " + Hash(New)), "the journal does not name the old converter");
            Says(Note(tx), Lost, "deleted");
        });
        Case("undo works without it: the rest is back, the new converter does not stay with the old version", () => {
            string root = Fresh("undo", Old1);
            var before = Snapshot(root);
            var tx = new Transaction(files, root);
            tx.Undo(tx.Install());
            Same(Snapshot(root), Without(before, Place), "after undo");
            Need(Copies(root, Old1) == 0 && Copies(root, New) == 1, "the new converter is not kept as a file that this update added");
            Says(Note(tx), Lost.Concat(Missing).ToArray());
            Need(tx.Last() == null, "the update can be undone twice");
        });
        Case("the old version can be updated again after that, and undone again", () => {
            string root = Fresh("again", Old1);
            var tx = new Transaction(files, root);
            tx.Undo(tx.Install());
            var before = Snapshot(root);
            tx.Undo(tx.Install());
            Same(Snapshot(root), before, "the second round");
            Need(Note(tx) == null, "it still talks about a converter that was not there: " + Note(tx));
        });
        Case("any other converter is backed up and comes back", () => {
            string root = Fresh("own", Own);
            var before = Snapshot(root);
            var tx = new Transaction(files, root);
            string dir = tx.Install();
            Need(Copies(root, Own) == 1, "no copy of a converter that is not on the list");
            Need(Note(tx) == null, "it says: " + Note(tx));
            tx.Undo(dir);
            Same(Snapshot(root), before, "after undo");
            Need(Note(tx) == null, "it says: " + Note(tx));
        });
        Case("a first install has no old converter, and undo takes everything away again", () => {
            string root = Fresh("first", null);
            var before = Snapshot(root);
            var tx = new Transaction(files, root);
            tx.Undo(tx.Install());
            Same(Snapshot(root), before, "after undo");
            Need(Note(tx) == null, "it says: " + Note(tx));
        });
        Case("an old converter that somebody put back is left alone by undo", () => {
            string root = Fresh("putback", Old1);
            var before = Snapshot(root);
            var tx = new Transaction(files, root);
            string dir = tx.Install();
            Put(root, Place, Old1);
            tx.Undo(dir);
            Same(Snapshot(root), before, "after undo");
            Need(Note(tx) == null, "it says: " + Note(tx));
        });
        Case("a later edit of the converter stops undo, as for every other file", () => {
            string root = Fresh("edited", Old1);
            var tx = new Transaction(files, root);
            string dir = tx.Install();
            Put(root, Place, Own);
            var now = Snapshot(root);
            Says(Refused(() => tx.Undo(dir), "a later edit"), new[] { "A newer edit is present", Name });
            Same(Snapshot(root), now, "nothing may change");
        });
        Case("undo does not need the new converter either", () => {
            string root = Fresh("taken", Old1);
            var before = Snapshot(root);
            var tx = new Transaction(files, root);
            string dir = tx.Install();
            File.Delete(At(root, Place));
            tx.Undo(dir);
            Same(Snapshot(root), Without(before, Place), "after undo");
            Says(Note(tx), Lost.Concat(Missing).ToArray());
        });
        Case("a scanner took the new converter: a copy of the one before still comes back", () => {
            string root = Fresh("takenown", Own);
            var before = Snapshot(root);
            var tx = new Transaction(files, root);
            string dir = tx.Install();
            File.Delete(At(root, Place));
            tx.Undo(dir);
            Same(Snapshot(root), before, "after undo");
            Need(Note(tx) == null, "it says: " + Note(tx));
        });
        Case("a scanner took the copy out of the backup: undo brings the rest back and says it", () => {
            string root = Fresh("copytaken", Own);
            var before = Snapshot(root);
            var tx = new Transaction(files, root);
            string dir = tx.Install();
            File.Delete(Directory.GetFiles(dir, "*.bak").Single(f => File.ReadAllText(f) == Own));
            tx.Undo(dir);
            Same(Snapshot(root), Without(before, Place), "after undo");
            Says(Note(tx), Missing.Concat(new[] { "could not bring back " + Title, "Most often a virus scanner" }).ToArray(), "not kept");
        });
        Case("a changed copy of the converter stops undo, as for every other file", () => {
            string root = Fresh("copychanged", Own);
            var tx = new Transaction(files, root);
            string dir = tx.Install();
            File.WriteAllText(Directory.GetFiles(dir, "*.bak").Single(f => File.ReadAllText(f) == Own), "something else");
            var now = Snapshot(root);
            Says(Refused(() => tx.Undo(dir), "a changed copy"), new[] { "Original backup missing or changed" });
            Same(Snapshot(root), now, "nothing may change");
        });
        Case("another file without its copy still stops undo", () => {
            string root = Fresh("nocopy", Old1);
            var tx = new Transaction(files, root);
            string dir = tx.Install();
            int core = Array.FindIndex(Journal(dir, "installed.txt"), l => l.StartsWith(Core + " "));
            File.Delete(Path.Combine(dir, core + ".bak"));
            var now = Snapshot(root);
            Says(Refused(() => tx.Undo(dir), "a missing copy"), new[] { "Original backup missing or changed", core + ".bak" });
            Same(Snapshot(root), now, "nothing may change");
        });
    }

    // The update that nearly everybody makes. A line of text cannot have the hash of the real converter, so it takes the place of
    // the real entry of the list for the time of this case. Without that entry the update makes a copy, as setup would.
    static void Before()
    {
        Case("an update from " + LastVersion + ": no copy of its converter, the window says it, undo brings back the rest", () => {
            long size;
            bool listed = Known().TryGetValue(LastHash, out size);
            if (listed) { Known().Remove(LastHash); Know(Last); }
            try
            {
                string root = Fresh("last", Last);
                var before = Snapshot(root);
                var tx = new Transaction(files, root);
                string dir = tx.Install();
                Need(files.Select(new Installation(root)).Count == 0 && Is(root, Place, New), "the update is not complete");
                Need(Copies(root, Last) == 0, "a copy of the converter of " + LastVersion + " lies in Modmee-backups");
                Need(Copies(root, "old plugin") == 1 && Copies(root, "old core") == 1, "another file is missing in the backup");
                Says(Note(tx), Lost, "deleted");
                tx.Undo(dir);
                Same(Snapshot(root), Without(before, Place), "after undo");
                Says(Note(tx), Lost.Concat(Missing).ToArray());
                Need(size == LastSize, "the size on the list: " + size);
            }
            finally { if (listed) { Known().Remove(Hash(Last)); Known()[LastHash] = size; } }
        });
        Case("a copy of the converter of " + LastVersion + " that an older setup kept is found by its real hash and goes", () => {
            string root = Fresh("lastcopy", Own);
            string dir = OldSetup(root, 1, "installed.txt", Plugin + "=plugin 1", Core + "=core 1", Converter + "=" + New), list = Path.Combine(dir, "installed.txt");
            File.WriteAllLines(list, File.ReadAllLines(list).Select(l => l.Replace(Hash(Own), LastHash)).ToArray(), Encoding.UTF8);
            using (var copy = new FileStream(Path.Combine(dir, "2.bak"), FileMode.Create)) copy.SetLength(LastSize);
            var before = Backups(root);
            var tx = new Transaction(files, root);
            string id = Path.GetFileName(tx.Install());
            Need(!File.Exists(Path.Combine(dir, "2.bak")), "the copy is still there");
            Same(Backups(root).Where(f => !f.StartsWith(id)), Without(before, Path.GetFileName(dir) + "/2.bak"), "the older backup");
            Says(Note(tx), new[] { "Setup deleted 1 copy of " + Title + " from Modmee-backups, because some virus scanners block older versions of it." });
        });
    }

    // A normal file of Modmee that is simply gone (somebody deleted it, a scanner took it, Windows stopped between taking the old
    // one away and putting the new one there) is no newer edit. Up to 0.42.5 setup took it for one: then neither Undo nor Recover
    // went through, and after a cut-off update every installation asked for Recover first.
    static string Later(string name, bool cut, out string dir, out List<string> before)
    {
        string root = Fresh(name, Own);
        Put(root, Relative(Data), "older data");
        before = Snapshot(root);
        dir = new Transaction(files, root).Install();
        if (cut) File.Move(Path.Combine(dir, "installed.txt"), Path.Combine(dir, "pending.txt"));
        return root;
    }

    // Setup is asked again as somebody would who starts it once more, and the way is free for an installation after that
    static void Back(string root, List<string> before, string what)
    {
        var tx = new Transaction(files, root);
        tx.Undo(tx.Last());
        Same(Snapshot(root), before, what);
        Need(Note(tx) == null && tx.KeptConfig == null, "it says: " + Note(tx) + tx.KeptConfig);
        Need(!tx.Interrupted() && new Transaction(files, root).Install() != null && files.Select(new Installation(root)).Count == 0,
            "no installation after it");
    }

    static void Gone()
    {
        string[] names = { Relative(Plugin), Relative(Core), Relative(Data) };
        foreach (bool cut in new[] { false, true })
        {
            string way = cut ? "Recover after a cut-off update" : "Undo", tag = cut ? "cut" : "undo";
            string dir; List<string> before;
            foreach (string name in names)
                Case(way + ", and " + name + " is gone: it is put back like the rest", () => {
                    string root = Later("gone" + tag + Path.GetFileNameWithoutExtension(name), cut, out dir, out before);
                    File.Delete(At(root, name));
                    Back(root, before, "after " + way);
                });
            Case(way + ", and every file of Modmee is gone with its folder: all of them are put back", () => {
                string root = Later("folder" + tag, cut, out dir, out before);
                Directory.Delete(At(root, "plugins/modmee_core"), true);
                File.Delete(At(root, Relative(Plugin)));
                Back(root, before, "after " + way);
            });
            Case(way + ", and files that this update added are gone with their folder: nothing is made up for them", () => {
                string root = Fresh("added" + tag, null);
                Directory.Delete(At(root, "plugins/modmee_core"), true);
                before = Snapshot(root);
                dir = new Transaction(files, root).Install();
                if (cut) File.Move(Path.Combine(dir, "installed.txt"), Path.Combine(dir, "pending.txt"));
                Directory.Delete(At(root, "plugins/modmee_core"), true);
                var tx = new Transaction(files, root);
                tx.Undo(tx.Last());
                Same(Snapshot(root), before, "after " + way);
                Need(!Directory.Exists(At(root, "plugins/modmee_core")), "an empty folder was made");
            });
            Case(way + ", and a file was changed: never overwritten, and moved out of the way it is gone too, so the rest comes back", () => {
                string root = Later("changed" + tag, cut, out dir, out before), core = At(root, Relative(Core)), away = Path.Combine(work, "my core " + tag + ".dll");
                Put(root, Relative(Core), "a core that somebody built");
                File.Delete(At(root, Relative(Plugin)));
                var now = Snapshot(root);
                for (int i = 0; i < 2; i++)
                {
                    var tx = new Transaction(files, root);
                    Says(Refused(() => tx.Undo(tx.Last()), "a changed file"), new[] { "A newer edit is present. Kept " + core, "move that file to another folder" });
                    Same(Snapshot(root), now, "nothing may change");
                    Need(File.Exists(Path.Combine(dir, cut ? "pending.txt" : "installed.txt")), "the backup counts as something else now");
                }
                File.Move(core, away);
                Back(root, before, "after " + way);
                Need(Holds(away, "a core that somebody built"), "the changed file");
            });
            Case(way + ", and a changed file is open in another program: nothing changes, and it is not overwritten later either", () => {
                string root = Later("locked" + tag, cut, out dir, out before), core = At(root, Relative(Core));
                Put(root, Relative(Core), "a core that somebody built");
                var now = Snapshot(root);
                var tx = new Transaction(files, root);
                using (File.Open(core, FileMode.Open, FileAccess.ReadWrite, FileShare.None)) Refused(() => tx.Undo(tx.Last()), "a file in use");
                Same(Snapshot(root), now, "nothing may change");
                Says(Refused(() => tx.Undo(tx.Last()), "a changed file"), new[] { "A newer edit is present. Kept " + core });
                Same(Snapshot(root), now, "nothing may change");
            });
            // Windows replaces no read-only file, and a copy of one is read-only as well. mono on Linux replaces it all the same, so there
            // these cases say nothing: they have to be run on Windows too.
            foreach (bool copies in new[] { false, true })
                Case(way + ", and the files of the update are read-only" + (copies ? ", and the copies too" : "") + ": the old ones come back all the same", () => {
                    string root = Later("readonly" + tag + copies, cut, out dir, out before);
                    foreach (string name in names.Concat(new[] { Place })) File.SetAttributes(At(root, name), FileAttributes.ReadOnly);
                    if (copies) foreach (string copy in Directory.GetFiles(dir, "*.bak")) File.SetAttributes(copy, FileAttributes.ReadOnly);
                    Back(root, before, "after " + way);
                });
            Case(way + ", the file is gone and its copy is read-only: it is put back", () => {
                string root = Later("copyreadonly" + tag, cut, out dir, out before);
                foreach (string copy in Directory.GetFiles(dir, "*.bak")) File.SetAttributes(copy, FileAttributes.ReadOnly);
                foreach (string name in names) File.Delete(At(root, name));
                Back(root, before, "after " + way);
            });
            Case(way + ", and the file is gone and its copy too: nothing changes, and it says what to do", () => {
                string root = Later("nocopies" + tag, cut, out dir, out before);
                string copy = Path.Combine(dir, Array.FindIndex(Journal(dir, cut ? "pending.txt" : "installed.txt"), l => l.StartsWith(Core + " ")) + ".bak");
                File.Delete(At(root, Relative(Core)));
                File.Delete(copy);
                var now = Snapshot(root);
                var tx = new Transaction(files, root);
                string said = Refused(() => tx.Undo(tx.Last()), "no copy");
                Says(said, new[] { "Original backup missing or changed: " + copy });
                Same(Snapshot(root), now, "nothing may change");
                Need(cut == said.Contains("move this folder out of Modmee-backups:\n" + dir), "the way out: " + said);
                // what it says works: without that folder nothing is cut off any more, and an installation puts every file in its place
                if (cut) Directory.Move(dir, Path.Combine(work, "moved " + tag));
                tx = new Transaction(files, root);
                Need(!tx.Interrupted() && tx.Install() != null && files.Select(new Installation(root)).Count == 0, "no installation after it");
            });
            Case(way + " was cut off itself, at any step: started again it goes on", () => {
                for (int done = 0; ; done++)
                {
                    string root = Later("twice" + tag + done, cut, out dir, out before);
                    string list = Path.Combine(dir, cut ? "pending.txt" : "installed.txt");
                    var rows = File.ReadAllLines(list).Select(l => l.Split(' ')).ToArray();
                    if (done == rows.Length) { Need(done > 3, "too few files"); break; }
                    if (!cut) File.Move(list, Path.Combine(dir, "pending.txt"));
                    // setup goes from the last file to the first: "done" of them are back, and the next one is taken away and not there yet
                    for (int i = 0; i <= done; i++)
                    {
                        int row = rows.Length - 1 - i;
                        string dest = At(root, Relative(rows[row][0])), copy = Path.Combine(dir, row + ".bak");
                        File.Delete(dest);
                        if (rows[row][1] == "-") continue;
                        if (i < done) File.Copy(copy, dest); else File.Copy(copy, Path.Combine(dir, new string('e', 32) + ".restore"));
                    }
                    Back(root, before, "stopped after " + done);
                }
            });
        }
        Case("an update stops before a file has its turn, and the copy of that file is gone: nobody needs it, and Recover goes through", () => {
            string dir; List<string> before;
            string root = Later("unneeded", true, out dir, out before);
            int row = Array.FindIndex(Journal(dir, "pending.txt"), l => l.StartsWith(Core + " "));
            File.Copy(Path.Combine(dir, row + ".bak"), At(root, Relative(Core)), true);
            File.Delete(Path.Combine(dir, row + ".bak"));
            Back(root, before, "after Recover");
        });
    }

    static bool Holds(string path, string text) { return File.Exists(path) && File.ReadAllText(path) == text; }

    // File.Replace takes the file in place away, and then it puts the new one there. When Windows cannot do the second half, it says
    // 1176 or 1177. After 1177 the file it took away is still in the folder, under a name that Windows made up.
    static Exception Half(int code, string path)
    {
        if (code == 1177) File.Move(path, path + "~RF1a2b3c4.TMP"); else File.Delete(path);
        return new IOException("Unable to move the replacement file to the file to be replaced.", unchecked((int)0x80070000) | code);
    }

    static void Halfway()
    {
        foreach (int code in new[] { 1176, 1177 })
        {
            foreach (var old in new[] { Old1, Own })
                Case("Windows takes " + (old == Own ? "a converter that is not on the list" : "the old converter") + " away and cannot put the new one there (" +
                    code + "): the update is complete, and nothing is left under another name", () => {
                    string name = "half" + code + (old == Own ? "own" : "old"), root = Fresh(name, old), easy = Fresh(name + "easy", old), place = At(root, Place);
                    // a copy that the player made stays
                    foreach (var game in new[] { root, easy }) Put(game, "plugins/modmee_core/copy of " + Name, old);
                    var before = Snapshot(root);
                    new Transaction(files, easy).Install();
                    int asked = 0;
                    // when the other files are new, setup looks at the old one and then replaces it: the second question
                    Scanner(path => { if (path == place && Is(root, "plugins/modmee.asi", "new plugin") && asked++ == 1) throw Half(code, path); });
                    var tx = new Transaction(files, root);
                    string dir = tx.Install();
                    Need(asked > 1, "setup never got that far");
                    Same(Snapshot(root), Snapshot(easy), "not the same as after an update where all goes well");
                    Need(Is(root, Place, New) && Copies(root, old) == (old == Own ? 1 : 0), "the new one, or the copy of the old one");
                    if (old == Own) Need(Note(tx) == null, "it says: " + Note(tx)); else Says(Note(tx), Lost, "during the installation");
                    Scanner(null);
                    tx.Undo(dir);
                    Same(Snapshot(root), old == Own ? before : Without(before, Place), "after undo");
                });
            Case("Windows takes the old converter away (" + code + "), and a scanner takes the new one before it is there: the update goes on and says it", () => {
                string root = Fresh("halftaken" + code, Old1), place = At(root, Place);
                var before = Snapshot(root);
                int asked = 0;
                Scanner(path => {
                    if (path == place && Is(root, "plugins/modmee.asi", "new plugin") && asked++ == 1) throw Half(code, path);
                    if (asked > 1 && path.EndsWith(".new")) { File.Delete(path); throw Virus(225); }
                });
                var tx = new Transaction(files, root);
                string dir = tx.Install();
                Need(asked > 1 && !File.Exists(place), "the converter is there");
                Need(Directory.GetFiles(Path.GetDirectoryName(place)).All(f => !Path.GetFileName(f).StartsWith(Name)), "the old one is left under another name");
                Says(Note(tx), new[] { Name + " was blocked or taken away during the installation", "The old " + Name + " went too" });
                Scanner(null);
                tx.Undo(dir);
                Same(Snapshot(root), Without(before, Place), "after undo");
            });
            Case("the same error while undo brings back a converter that is not on the list (" + code + ")", () => {
                string root = Fresh("halfundo" + code, Own), place = At(root, Place);
                var before = Snapshot(root);
                var tx = new Transaction(files, root);
                string dir = tx.Install();
                int asked = 0;
                // undo looks at it, asks whether it is in use, looks again and then replaces it: the fourth question
                Scanner(path => { if (path == place && asked++ == 3) throw Half(code, path); });
                tx.Undo(dir);
                Need(asked > 3, "undo never got that far");
                Same(Snapshot(root), before, "after undo");
                Need(Note(tx) == null, "it says: " + Note(tx));
            });
        }
    }

    static void Scanners()
    {
        foreach (int code in new[] { 225, 226, 5 })
            Case("Windows does not let setup read the old converter (" + code + "): the update goes through", () => {
                string root = Fresh("shut" + code, Own);
                var before = Snapshot(root);
                Scanner(path => { if (Holds(path, Own)) throw Virus(code); });
                var tx = new Transaction(files, root);
                Need(files.Select(new Installation(root)).Contains(Converter), "the page before the update stops");
                string dir = tx.Install();
                Need(files.Select(new Installation(root)).Count == 0 && Is(root, Place, New), "the update is not complete");
                Need(Copies(root, Own) == 0, "a copy of a file that the scanner blocks");
                Need(Journal(dir, "installed.txt").Contains(Converter + " " + Unread + " " + Hash(New)), "the journal does not say that it was not read");
                Says(Note(tx), Shut);
                tx.Undo(dir);
                Same(Snapshot(root), Without(before, Place), "after undo");
                Says(Note(tx), Shut.Concat(Missing).ToArray());
            });
        // The scanner can wake up at any moment: before the n-th time that setup touches the file
        foreach (var kind in new[] { "blocks", "takes away", "blocks and then takes away" })
        foreach (var old in new[] { Old1, Own })
            Case("a scanner " + kind + (old == Own ? " a converter that is not on the list" : " the old converter") + ", at any moment", () => {
                for (int n = 0; ; n++)
                {
                    string root = Fresh("moment-" + kind.Replace(" ", "") + (old == Own ? "-own" : "") + n, old);
                    var before = Snapshot(root);
                    int seen = 0;
                    Scanner(path => {
                        if (!Holds(path, old) || seen++ < n) return;
                        if (kind != "blocks") File.Delete(path);
                        if (kind != "takes away") throw Virus(kind == "blocks" ? 225 : 226);
                    });
                    var tx = new Transaction(files, root);
                    string dir = tx.Install();
                    Need(files.Select(new Installation(root)).Count == 0 && Is(root, Place, New), "moment " + n + ": the update is not complete");
                    Need(Copies(root, Old1) == 0, "moment " + n + ": a copy of the old converter");
                    Scanner(null);
                    bool kept = Copies(root, old) == 1;
                    tx.Undo(dir);
                    Same(Snapshot(root), kept ? before : Without(before, Place), "moment " + n + ": after undo");
                    if (seen <= n) { Need(n > 1, "setup never asked"); break; }
                }
            });
        Case("the scanner blocks the new converter after the update: undo brings the rest back and leaves it alone", () => {
            string root = Fresh("shutnew", Old1);
            var before = Snapshot(root);
            var tx = new Transaction(files, root);
            string dir = tx.Install();
            Scanner(path => { if (Holds(path, New)) throw Virus(225); });
            tx.Undo(dir);
            Same(Without(Snapshot(root), Place), Without(before, Place), "after undo");
            Need(Is(root, Place, New), "the blocked file was moved");
            Says(Note(tx), Lost.Concat(new[] { "so setup left it there" }).ToArray());
        });
        Case("an old converter in use still stops the update, and nothing changes", () => {
            foreach (int code in new[] { 32, 33 })
            {
                string root = Fresh("denied" + code, Old1);
                var before = Snapshot(root);
                Scanner(path => { if (Holds(path, Old1)) throw Virus(code); });
                var tx = new Transaction(files, root);
                Refused(() => tx.Install(), "error " + code);
                Scanner(null);
                Same(Snapshot(root), before, "error " + code);
                Need(tx.Last() == null, "error " + code + ": a journal without an update");
            }
        });
        Case("held open by another program: the same, with a real refusal of the system", () => {
            string root = Fresh("held", Old1);
            var before = Snapshot(root);
            var tx = new Transaction(files, root);
            using (new FileStream(At(root, Place), FileMode.Open, FileAccess.Read, FileShare.Read))
                Refused(() => tx.Install(), "a file in use");
            Same(Snapshot(root), before, "nothing may change");
        });
    }

    static string Pending(string root)
    {
        return Directory.GetFiles(Path.Combine(root, "Modmee-backups"), "pending.txt", SearchOption.AllDirectories).Select(Path.GetDirectoryName).SingleOrDefault();
    }

    static void Stops()
    {
        Case("something else fails in the middle: rolled back, and the old converter was never touched", () => {
            string root = Fresh("middle", Old1);
            Put(root, "profiles", "a file where setup needs a folder");
            var before = Snapshot(root);
            var tx = new Transaction(files, root);
            Says(Refused(() => tx.Install(), "a blocked folder"), new[] { "Rolled back the failed install" }, "not kept");
            Same(Snapshot(root), before, "after the rollback");
            Need(Directory.GetFiles(Path.Combine(root, "Modmee-backups"), "restored.txt", SearchOption.AllDirectories).Length == 1, "it stopped before the first file");
            Need(Copies(root, Old1) == 0, "a copy of the old converter lies in Modmee-backups");
            Need(Note(tx) == null, "it says: " + Note(tx));
        });
        Case("the same with a converter that cannot be read", () => {
            string root = Fresh("middleshut", Own);
            Put(root, "profiles", "a file where setup needs a folder");
            var before = Snapshot(root);
            Scanner(path => { if (Holds(path, Own)) throw Virus(225); });
            var tx = new Transaction(files, root);
            Says(Refused(() => tx.Install(), "a blocked folder"), new[] { "Rolled back the failed install" }, "not kept");
            Same(Snapshot(root), before, "after the rollback");
        });
        foreach (bool shut in new[] { false, true })
            Case("the new converter disappears before it is in place: the update goes on without it" + (shut ? ", and an old one that cannot be read stays" : ""), () => {
                string root = Fresh("gone" + shut, Old1);
                var before = Snapshot(root);
                Scanner(path => {
                    if (!Holds(path, Old1)) return;
                    string pending = Pending(root);
                    if (pending != null) foreach (var file in Directory.GetFiles(pending, "*.new")) File.Delete(file);
                    if (shut) throw Virus(225);
                });
                var tx = new Transaction(files, root);
                string dir = tx.Install();
                Says(Note(tx), new[] { Name, "blocked or taken away", "Everything else is installed", "Modmee cannot", shut ? "is blocked, and setup left it there" : "went too" });
                Scanner(null);
                Need(shut ? Is(root, Place, Old1) : !File.Exists(At(root, Place)), "the program: " + (File.Exists(At(root, Place)) ? "there" : "gone"));
                Same(files.Select(new Installation(root)), new[] { Converter }, "what is left to do");
                Need(Copies(root, Old1) == 0, "a copy of the old converter");
                tx.Undo(dir);
                Same(Snapshot(root), shut ? before : Without(before, Place), "after undo");
            });
        // The other files must come back whatever a scanner does with the new converter
        foreach (var old in new[] { Old1, Own, null })
        foreach (var kind in new[] { "blocks", "takes away" })
            Case("a scanner " + kind + " the new converter the moment it is in place, " +
                (old == null ? "first install" : old == Own ? "the one before is backed up" : "the one before is an old one") + ": all other files come back", () => {
                string root = Fresh("newborn-" + kind.Replace(" ", "") + (old == null ? "-first" : old == Own ? "-own" : ""), old);
                var before = Snapshot(root);
                string place = At(root, Place);
                Scanner(path => {
                    if (path != place || !Holds(path, New)) return;
                    if (kind == "blocks") throw Virus(225);
                    File.Delete(path);
                });
                // the last look of the installation itself has no such question: the file in the place of the journal stops it
                Action<string> ask = (Action<string>)Rules.GetField("Ask", Hidden).GetValue(null);
                Scanner(path => {
                    if (path == place && Pending(root) != null && old != null && Holds(path, old)) Directory.CreateDirectory(Path.Combine(Pending(root), "installed.txt"));
                    if (path == place && Pending(root) != null && old == null && !File.Exists(path)) Directory.CreateDirectory(Path.Combine(Pending(root), "installed.txt"));
                    ask(path);
                });
                var tx = new Transaction(files, root);
                string said = Refused(() => tx.Install(), "no journal");
                Scanner(null);
                bool left = kind == "blocks" && old != Own;
                Same(Without(Snapshot(root), Place), Without(before, Place), "after the rollback");
                Need(old == Own ? Is(root, Place, Own) : left == File.Exists(place), "the converter: " + (File.Exists(place) ? File.ReadAllText(place) : "none"));
                Says(said, new[] { "Rolled back the failed install" }.Concat(old == Old1 ? Lost : new string[0]).Concat(old == Old1 && !left ? Missing : new string[0])
                    .Concat(left ? new[] { Name, "so setup left it there" } : new string[0]).ToArray(),
                    old == Own ? "scanner" : "Setup could not bring back");
            });
        Case("the very last step fails, after the old converter went: rolled back, and setup says that it is gone", () => {
            string root = Fresh("last", Old1);
            var before = Snapshot(root);
            Scanner(path => { if (Holds(path, Old1) && Pending(root) != null) Directory.CreateDirectory(Path.Combine(Pending(root), "installed.txt")); });
            var tx = new Transaction(files, root);
            string said = Refused(() => tx.Install(), "no journal");
            Says(said, Lost.Concat(Missing).Concat(new[] { "Rolled back the failed install" }).ToArray());
            Same(Snapshot(root), Without(before, Place), "after the rollback");
            Need(Copies(root, Old1) == 0, "a copy of the old converter lies in Modmee-backups");
        });
        Case("the computer stops at any step: Recover brings back what there is", () => {
            var olds = new Dictionary<string, string> { { Plugin, "old plugin" }, { Core, "old core" }, { Converter, Old1 } };
            for (int done = 0; ; done++)
            {
                string root = Fresh("crash" + done, Old1);
                var before = Snapshot(root);
                var tx = new Transaction(files, root);
                string dir = tx.Install();
                var rows = Journal(dir, "installed.txt").Select(l => l.Split(' ')).ToArray();
                Need(rows.Last()[0] == Converter, "the converter is not the last file of the update");
                if (done > rows.Length + 1) break;
                // rows.Length: stopped between taking the old converter away and putting the new one in; + 1: every file is new
                for (int i = Math.Min(done, rows.Length); i < rows.Length; i++)
                {
                    string dest = At(root, Relative(rows[i][0]));
                    File.Move(dest, Path.Combine(dir, i + ".new"));
                    if (olds.ContainsKey(rows[i][0])) File.WriteAllText(dest, olds[rows[i][0]], new UTF8Encoding(false));
                }
                if (done == rows.Length) File.Move(At(root, Place), Path.Combine(dir, (rows.Length - 1) + ".new"));
                File.Move(Path.Combine(dir, "installed.txt"), Path.Combine(dir, "pending.txt"));
                tx = new Transaction(files, root);
                Need(tx.Interrupted(), "not interrupted");
                Refused(() => tx.Install(), "an update over an interrupted one");
                tx.Undo(tx.Last());
                bool there = done < rows.Length;
                Same(Snapshot(root), there ? before : Without(before, Place), "stopped after " + done);
                if (there) Need(Note(tx) == null, "it says: " + Note(tx)); else Says(Note(tx), Lost.Concat(Missing).ToArray());
                Need(Copies(root, Old1) == 0, "a copy of the old converter lies in Modmee-backups");
            }
        });
        // Up to 0.42.6 Recover asked for "the original version of the installer". That one does not start when a scanner took a file
        // out of its package, and Install is off as long as something is half-way: there was no way on.
        foreach (var old in new[] { Own, null })
            Case("another version of setup was stopped at any step" + (old == null ? ", first install" : "") + ": Recover of this one goes back, and then it installs", () => {
                for (int done = 0; done <= 3; done++)
                {
                    string root = Fresh("other" + done + (old == null ? "-first" : ""), old);
                    if (old == null) foreach (var key in new[] { Plugin, Core }) File.Delete(At(root, Relative(key)));
                    var before = Snapshot(root);
                    var was = new[] { Plugin, Core, Converter }.Select(key => File.Exists(At(root, Relative(key))) ? File.ReadAllText(At(root, Relative(key))) : null).ToArray();
                    string dir = OldSetup(root, 1, "pending.txt", Plugin + "=plugin of the version before", Core + "=core of the version before", Converter + "=" + Last);
                    for (int i = done; i < 3; i++)  // these it never got to
                    {
                        string dest = At(root, Relative(new[] { Plugin, Core, Converter }[i]));
                        File.Move(dest, Path.Combine(dir, i + ".new"));
                        if (was[i] != null) File.WriteAllText(dest, was[i], new UTF8Encoding(false));
                    }
                    var tx = new Transaction(files, root);
                    Need(tx.Interrupted(), "not interrupted");
                    Says(Refused(() => tx.Install(), "an update over an interrupted one"), new[] { "Recover the interrupted installation first" });
                    if (done == 3)
                    {
                        // what somebody changed since is still nobody's to replace
                        File.WriteAllText(At(root, Relative(Core)), "a core that somebody built");
                        Says(Refused(() => tx.Undo(tx.Last()), "Recover over a later edit"), new[] { "A newer edit is present" });
                        Need(Is(root, Relative(Core), "a core that somebody built") && Is(root, Relative(Plugin), "plugin of the version before"), "it changed something all the same");
                        File.WriteAllText(At(root, Relative(Core)), "core of the version before", new UTF8Encoding(false));
                    }
                    tx.Undo(tx.Last());
                    Same(Snapshot(root), before, "stopped after " + done);
                    Need(Note(tx) == null && !tx.Interrupted(), "it says: " + Note(tx));
                    tx.Install();
                    Need(Is(root, Relative(Plugin), "new plugin") && Is(root, Relative(Core), "new core") && Is(root, Place, New) && Is(root, "plugins/modmee.ini", "my settings"), "not installed");
                    tx.Undo(tx.Last());
                    Same(Snapshot(root), before, "Undo after it");
                }
            });
        Case("a finished update of another version of setup: its own setup takes it back, as before", () => {
            string root = Fresh("otherdone", Own);
            OldSetup(root, 1, "installed.txt", Plugin + "=plugin of the version before", Core + "=core of the version before");
            var after = Snapshot(root);
            var tx = new Transaction(files, root);
            Says(Refused(() => tx.Undo(tx.Last()), "Undo of another version"), new[] { "Use the original version of the installer" });
            Same(Snapshot(root), after, "after it");
        });
        Case("a file that changes while setup works: stopped, and Recover works after it", () => {
            string root = Fresh("recover", Old1);
            string data = Put(root, Relative(Data), "older data");
            var before = Snapshot(root);
            // at the turn of the converter, the last file: another program has it open, and a file that is new already gets another content
            Scanner(path => {
                if (!Holds(path, Old1) || Pending(root) == null) return;
                File.WriteAllText(data, "changed by somebody");
                throw Virus(32);
            });
            var tx = new Transaction(files, root);
            Says(Refused(() => tx.Install(), "a file that changes"), new[] { "use Recover" }, "not kept");
            Need(tx.Interrupted() && Is(root, Place, Old1), "the old converter is gone although its turn never came to an end");
            Scanner(null);
            Refused(() => tx.Undo(tx.Last()), "Recover over a later edit");
            File.WriteAllText(data, "new data", new UTF8Encoding(false));
            tx.Undo(tx.Last());
            Same(Snapshot(root), before, "after Recover");
        });
    }

    static void Chains()
    {
        Case("three updates, two by old setups: their copies of old converters go, nothing else", () => {
            string root = Fresh("chain", Old1);
            string one = OldSetup(root, 1, "installed.txt", Plugin + "=plugin 1", Core + "=core 1", Converter + "=" + Old2);
            string two = OldSetup(root, 2, "installed.txt", Plugin + "=plugin 2", Core + "=core 2", Converter + "=" + Old3, "editor/plugins/modmee_core/character.bin=new file");
            Need(Copies(root, Old1) == 1 && Copies(root, Old2) == 1, "the test's own folders");
            var before = Backups(root);
            var tx = new Transaction(files, root);
            string dir = tx.Install();
            Need(Copies(root, Old1) + Copies(root, Old2) + Copies(root, Old3) == 0, "a copy of an old converter is still in Modmee-backups");
            string id = Path.GetFileName(dir) + "/";
            Same(Backups(root).Where(f => !f.StartsWith(id)),
                before.Where(f => !f.StartsWith(Path.GetFileName(one) + "/2.bak ") && !f.StartsWith(Path.GetFileName(two) + "/2.bak ")), "the older backups");
            Says(Note(tx), Lost.Concat(new[] { "deleted 2 older copies" }).ToArray());
            tx.Undo(dir);
            Need(Is(root, "plugins/modmee.asi", "plugin 2") && Is(root, "plugins/modmee_core/modmee_core.dll", "core 2") && !File.Exists(At(root, Place)), "after undo");
            Says(Refused(() => tx.Undo(tx.Last()), "the update of another setup"), new[] { "Use the original version of the installer" });
        });
        Case("three updates by this setup, undone one after the other", () => {
            string root = Fresh("steps", Old1);
            var v1 = Package("v1", Plugin + "=plugin 1", Core + "=core 1", Converter + "=" + Old2);
            var v2 = Package("v2", Plugin + "=plugin 2", Core + "=core 2", Converter + "=" + Old3);
            var zero = Snapshot(root);
            string a = new Transaction(v1, root).Install(); var first = Snapshot(root);
            System.Threading.Thread.Sleep(20);
            string b = new Transaction(v2, root).Install(); var second = Snapshot(root);
            System.Threading.Thread.Sleep(20);
            string c = new Transaction(files, root).Install();
            Need(Copies(root, Old1) + Copies(root, Old2) + Copies(root, Old3) == 0, "a copy of an old converter");
            new Transaction(files, root).Undo(c); Same(Snapshot(root), Without(second, Place), "back to the second");
            new Transaction(v2, root).Undo(b); Same(Snapshot(root), Without(first, Place), "back to the first");
            new Transaction(v1, root).Undo(a); Same(Snapshot(root), Without(zero, Place), "back to the start");
        });
    }

    static void Lmb()
    {
        Func<string, string> runner = name => {
            string home = Path.Combine(work, "games", name);
            Fresh(name + "/bin/vise", Old1);
            foreach (var file in new[] { "larp-launcher.exe", "launcher.cmd", "bin/larp.exe", "bin/launcher.ps1", "bin/launch.ps1", "bin/mods/vise_loader.dll" })
                Put(home, file, "marker");
            Put(home, "bin/version.json", "{\"version\":\"v0.6.3\"}");
            Put(home, "env.ini", "# mine\nLARP_TTAS_SPINFIX=1\n");
            return home;
        };
        Case("on LMB: the launcher's settings are the first file, the converter is the last", () => {
            string home = runner("lmb"), root = At(home, "bin/vise");
            var before = Snapshot(home);
            var tx = new Transaction(files, root);
            string dir = tx.Install();
            var rows = Journal(dir, "installed.txt");
            Need(rows[0].StartsWith("lmb/env.ini ") && rows.Last().StartsWith(Converter + " "), "the order: " + String.Join(" | ", rows));
            Need(Is(home, "env.ini", "# mine\nLARP_TTAS_SPINFIX=0\n") && File.Exists(Path.Combine(dir, "0.bak")), "the settings");
            Need(Copies(root, Old1) == 0, "a copy of the old converter");
            tx.Undo(dir);
            Same(Without(Snapshot(home), "bin/vise/" + Place), Without(before, "bin/vise/" + Place), "after undo");
            Need(!File.Exists(At(root, Place)) && tx.KeptConfig == null, "after undo");
            Says(Note(tx), Lost.Concat(Missing).ToArray());
        });
        Case("on LMB: settings that the launcher changed later are kept, and the note about the converter comes too", () => {
            string home = runner("lmbkept"), root = At(home, "bin/vise");
            var tx = new Transaction(files, root);
            string dir = tx.Install();
            Put(home, "env.ini", "# mine\nLARP_TTAS_SPINFIX=0\nOTHER=2\n");
            tx.Undo(dir);
            Need(tx.KeptConfig != null && Is(home, "env.ini", "# mine\nLARP_TTAS_SPINFIX=0\nOTHER=2\n"), "a later edit of the settings");
            Need(Is(root, "plugins/modmee.asi", "old plugin"), "the rest did not come back");
            Says(Note(tx), Lost.Concat(Missing).ToArray());
        });
        Case("on LMB: the copy in an older backup has another number there, and only it goes", () => {
            string home = runner("lmbold"), root = At(home, "bin/vise");
            string old = OldSetup(root, 1, "installed.txt", "lmb/env.ini=# mine\nLARP_TTAS_SPINFIX=0\n", Plugin + "=plugin 1", Core + "=core 1", Converter + "=" + Old2);
            var before = Backups(root);
            var tx = new Transaction(files, root);
            string dir = tx.Install();
            Same(Backups(root).Where(f => !f.StartsWith(Path.GetFileName(dir))), Without(before, Path.GetFileName(old) + "/3.bak"), "the older backup");
            Need(File.Exists(Path.Combine(old, "0.bak")), "the copy of the settings");
            Says(Note(tx), new[] { "deleted 1 older copy of it" });
        });
    }

    static void Sweeps()
    {
        // one older backup that is not in order: what is in it stays, whatever it is
        Action<string, Action<string>> untouched = (label, spoil) => Case("older backup, " + label + ": nothing in it is touched", () => {
            string root = Fresh("sweep-" + label.Replace(' ', '-').Replace(",", ""), Old1);
            string dir = OldSetup(root, 1, "installed.txt", Plugin + "=plugin 1", Core + "=core 1", Converter + "=" + Old2);
            string good = OldSetup(root, 3, "restored.txt", Plugin + "=plugin 3", Core + "=core 3", Converter + "=" + Old3);
            spoil(dir);
            var before = Backups(root);
            var tx = new Transaction(files, root);
            string id = Path.GetFileName(tx.Install());
            Same(Backups(root).Where(f => !f.StartsWith(id)), Without(before, Path.GetFileName(good) + "/2.bak"), "the older backups");
            Says(Note(tx), new[] { "deleted 1 older copy of it" });
        });
        Action<string, Func<string[], string[]>> edit = (dir, change) => {
            string path = Path.Combine(dir, "installed.txt");
            File.WriteAllLines(path, change(File.ReadAllLines(path)), Encoding.UTF8);
        };
        untouched("no journal", dir => File.Delete(Path.Combine(dir, "installed.txt")));
        untouched("only a half written journal", dir => File.Move(Path.Combine(dir, "installed.txt"), Path.Combine(dir, "writing.txt")));
        untouched("a journal cut off in the middle", dir => {
            string path = Path.Combine(dir, "installed.txt"), text = File.ReadAllText(path);
            File.WriteAllText(path, text.Substring(0, text.Length - 40));
        });
        untouched("an empty journal", dir => File.WriteAllText(Path.Combine(dir, "installed.txt"), ""));
        untouched("a journal with a line too many", dir => edit(dir, l => l.Concat(new[] { "and something else in here" }).ToArray()));
        untouched("a journal that names the file twice", dir => edit(dir, l => l.Concat(new[] { l[2] }).ToArray()));
        untouched("a journal that is too long", dir => edit(dir, l => l.Concat(new[] { new string('x', 33000) }).ToArray()));
        untouched("two journals", dir => File.Copy(Path.Combine(dir, "installed.txt"), Path.Combine(dir, "restored.txt")));
        untouched("a converter that is not on the list", dir => edit(dir, l => new[] { l[0], l[1], Converter + " " + Hash(Own) + " " + Hash(Old2) }));
        untouched("the hash of an old converter beside another file", dir => edit(dir, l => new[] { l[0], l[1], "editor/plugins/modmee_core/character.bin " + Hash(Old1) + " " + Hash(Old2) }));
        untouched("another file in the place of the copy", dir => File.WriteAllText(Path.Combine(dir, "2.bak"), "something that somebody keeps here"));
        untouched("a folder in the place of the copy", dir => { File.Delete(Path.Combine(dir, "2.bak")); Put(dir, "2.bak/mine.txt", "mine"); });
        untouched("the copy is gone already", dir => File.Delete(Path.Combine(dir, "2.bak")));
        untouched("a folder of another name", dir => Directory.Move(dir, Path.Combine(Path.GetDirectoryName(dir), "my own copy")));

        Case("a copy that cannot be deleted does not stop the update, and setup names it", () => {
            string root = Fresh("stuck", Old1);
            string one = OldSetup(root, 1, "installed.txt", Plugin + "=plugin 1", Core + "=core 1", Converter + "=" + Old2);
            string two = OldSetup(root, 2, "restored.txt", Plugin + "=plugin 2", Core + "=core 2", Converter + "=" + Old3);
            Scanner(path => { if (path.StartsWith(one)) throw new UnauthorizedAccessException("Access to the path is denied."); });
            var tx = new Transaction(files, root);
            Need(tx.Install() != null && files.Select(new Installation(root)).Count == 0, "the update");
            Need(File.Exists(Path.Combine(one, "2.bak")) && !File.Exists(Path.Combine(two, "2.bak")), "which copy is left");
            Says(Note(tx), Lost.Concat(new[] { "deleted 1 older copy of it", "1 copy could not be deleted", Path.Combine(one, "2.bak") }).ToArray());
        });
        Case("the same when nothing else is said about the converter: the sentence begins in the same way", () => {
            string root = Fresh("stuckonly", Old1);
            string dir = OldSetup(root, 1, "installed.txt", Plugin + "=plugin 1", Core + "=core 1", Converter + "=" + New);
            Scanner(path => { if (path.StartsWith(dir)) throw new UnauthorizedAccessException("Access to the path is denied."); });
            var tx = new Transaction(files, root);
            Need(tx.Install() != null && File.Exists(Path.Combine(dir, "2.bak")), "the update, and the copy stays");
            Says(Note(tx), new[] { "Setup deletes the copies of " + Title + " from Modmee-backups, because some virus scanners block older versions of it.",
                "1 copy could not be deleted. You can delete it yourself:", Path.Combine(dir, "2.bak") }, "not kept", "deleted 1");
        });
        Case("no older backup is opened: only its journal is read", () => {
            string root = Fresh("closed", Old1);
            string dir = OldSetup(root, 1, "installed.txt", Plugin + "=plugin 1", Core + "=core 1", Converter + "=" + Old2);
            // the size fits, the content does not: a program that looked inside would leave it
            File.WriteAllText(Path.Combine(dir, "2.bak"), new string('?', Encoding.UTF8.GetByteCount(Old1)), new UTF8Encoding(false));
            var tx = new Transaction(files, root);
            tx.Install();
            Need(!File.Exists(Path.Combine(dir, "2.bak")), "the copy was opened, or not found");
        });
        Case("copies go too when the converter itself is new already, and nothing goes without an update", () => {
            string root = Fresh("already", Old1);
            OldSetup(root, 1, "installed.txt", Plugin + "=plugin 1", Core + "=core 1", Converter + "=" + New);
            var tx = new Transaction(files, root);
            string mine = tx.Install();
            Need(!Journal(mine, "installed.txt").Any(l => l.StartsWith(Converter)), "the converter was replaced by itself");
            Need(Copies(root, Old1) == 0, "the copy is still there");
            Says(Note(tx), new[] { "deleted 1 copy of " + Title, "because some virus scanners block older versions of it" }, "not kept");
            string late = OldSetup(root, 4, "restored.txt", Converter + "=" + New);
            File.WriteAllText(Path.Combine(late, "0.bak"), Old3, new UTF8Encoding(false));
            File.WriteAllLines(Path.Combine(late, "restored.txt"), new[] { Converter + " " + Hash(Old3) + " " + Hash(New) }, Encoding.UTF8);
            Need(tx.Install() == null && File.Exists(Path.Combine(late, "0.bak")), "a copy went although there was nothing to install");
        });
    }

    // The package may have the very converter of the version before it (0.42.8 has the one of 0.42.7). Then it is on the list of the
    // old ones too, and setup must never take it for one that has to go: it is no change, so it is not touched, and not a word about it.
    static void Twice()
    {
        Action<string, Action> both = (label, body) => Case("the converter of the package is on the list itself: " + label, () => {
            Know(New);
            try { body(); }
            finally { Known().Remove(Hash(New)); }
        });
        Func<string, Payload> lacks = name => {
            var package = Package(name, Plugin + "=new plugin", Core + "=new core", Data + "=new data", Converter + "=" + New,
                "editor/profiles/input.txt=new profile", "editor/plugins/modmee_people.txt=new people", "editor/plugins/modmee_src_shape.txt=new shape");
            File.Delete(Path.Combine(work, "packages", name, Converter.Replace('/', Path.DirectorySeparatorChar)));
            return package;
        };
        var day = new DateTime(2026, 12, 25, 3, 0, 0, DateTimeKind.Utc);
        both("an update from the version before leaves it alone, and so does undo", () => {
            string root = Fresh("twice", New), place = At(root, Place);
            File.SetLastWriteTimeUtc(place, day);
            var before = Snapshot(root);
            var tx = new Transaction(files, root);
            Need(Call(tx, "Unkept") == null && (string)Call(tx, "Except") == "" && Ahead(tx, true, false) == null && Call(tx, "Dropped") == null, "the window says something about it");
            string dir = tx.Install();
            Need(files.Select(new Installation(root)).Count == 0 && Copies(root, "old core") == 1, "the update is not complete");
            Need(Is(root, Place, New) && File.GetLastWriteTimeUtc(place) == day, "it was touched");
            Need(!Journal(dir, "installed.txt").Any(l => l.StartsWith(Converter + " ")) && Copies(root, New) == 0, "it is in the backup");
            Need(Note(tx) == null, "it says: " + Note(tx));
            Need(tx.Install() == null && Is(root, Place, New), "a second time");
            tx.Undo(dir);
            Same(Snapshot(root), before, "after undo");
            Need(File.GetLastWriteTimeUtc(place) == day && Note(tx) == null, "undo touched it, or says: " + Note(tx));
        });
        both("an older one is replaced by it, undo takes it away, and it comes again", () => {
            string root = Fresh("twiceold", Old1);
            var before = Snapshot(root);
            var tx = new Transaction(files, root);
            string dir = tx.Install();
            Need(files.Select(new Installation(root)).Count == 0 && Is(root, Place, New), "the update is not complete");
            Says(Note(tx), Lost, "deleted");
            tx.Undo(dir);
            Same(Snapshot(root), Without(before, Place), "after undo");
            Says(Note(tx), Lost.Concat(Missing).ToArray());
            tx.Install();
            Need(files.Select(new Installation(root)).Count == 0 && Is(root, Place, New) && Note(tx) == null, "the second update: " + Note(tx));
        });
        both("one that somebody built is kept in the backup and comes back", () => {
            string root = Fresh("twiceown", Own);
            var before = Snapshot(root);
            var tx = new Transaction(files, root);
            string dir = tx.Install();
            Need(Is(root, Place, New) && Copies(root, Own) == 1 && Note(tx) == null, "no copy of it, or it says: " + Note(tx));
            tx.Undo(dir);
            Same(Snapshot(root), before, "after undo");
        });
        both("a scanner took it out of the package, and the one in the game stays", () => {
            var package = lacks("twicelacks");
            string root = Fresh("twicelacks", New);
            var before = Snapshot(root);
            var tx = new Transaction(package, root);
            Need(Ahead(tx, true, false) == null && (string)Call(tx, "Except") == "", "the window says before that it is missing: " + Ahead(tx, true, false));
            string dir = tx.Install();
            Need(Is(root, Place, New) && Is(root, "plugins/modmee_core/modmee_core.dll", "new core"), "it went, or the update is not complete");
            Need(Note(tx) == null, "it says: " + Note(tx));
            tx.Undo(dir);
            Same(Snapshot(root), before, "after undo");
        });
        foreach (int each in new[] { 225, 226, 5 })
        {
            int code = each;
            both("a scanner blocks it in the package (" + code + "), and the one in the game stays", () => {
                string root = Fresh("twiceshut" + code, New), packed = Path.Combine(work, "packages", "this");
                int asked = 0;
                Scanner(path => { if (path.StartsWith(packed) && path.EndsWith(Name)) { asked++; throw Virus(code); } });
                var tx = new Transaction(files, root);
                tx.Install();
                Scanner(null);
                Need(asked > 0, "the scanner was never asked");
                Need(Is(root, Place, New) && Is(root, "plugins/modmee_core/modmee_core.dll", "new core"), "it went, or the update is not complete");
                Need(Note(tx) == null, "it says: " + Note(tx));
            });
        }
        both("a scanner took it out of the package, and an older one in the game goes, as before", () => {
            string root = Fresh("twicegoes", Old1);
            var tx = new Transaction(lacks("twicegoes"), root);
            tx.Install();
            Need(!File.Exists(At(root, Place)) && Is(root, "plugins/modmee_core/modmee_core.dll", "new core"), "the old one stays beside the new version");
            Need(Note(tx) != null, "it says nothing");
        });
        both("a scanner took it out of the game, and setup brings it again", () => {
            string root = Fresh("twicetaken", New);
            var tx = new Transaction(files, root);
            tx.Install();
            File.Delete(At(root, Place));
            Need(tx.Install() != null && Is(root, Place, New) && Note(tx) == null, "it is not there again, or it says: " + Note(tx));
        });
    }

    static void List()
    {
        Case("the list: every one of the public versions, and no file of this package but the converter that is the one of the version before, byte for byte", () => {
            Need(Rules != null, "there is no list");
            var list = Known().ToArray();
            Need(list.Length == (Converter == Garment ? 13 : 1), list.Length + " on the list");
            Need(list.All(k => k.Key.Length == 64 && k.Key.All(c => "0123456789abcdef".IndexOf(c) >= 0) && k.Value > 700000 && k.Value < 2200000), "a hash or a size");
            var own = (Dictionary<string, string>)typeof(Payload).GetField("Expected", Hidden).GetValue(new Payload(work));
            Need(own.ContainsKey(Garment) && !own.ContainsKey(Online), "this version has the converter and no modmee_online.exe");
            // 0.42.8 took over the converter of 0.42.7 (KEPT in tools/release_pe.py). What setup does with one that is on the list
            // and in the package at once: Twice.
            Need(own.All(f => !Known().ContainsKey(f.Value) || f.Key == Garment && Converter == Garment && f.Value == LastHash), "a file of this package is on the list");
        });
    }

    // ---- A package that lacks one of the two programs, or both

    static readonly string[] Both = { Garment, Online };
    const string NewOnline = "new online";

    static string Short(string key) { return key.Substring(key.LastIndexOf('/') + 1); }
    static string Text(string key) { return key == Garment ? New : NewOnline; }
    static string Cannot(string key) { return key == Garment ? "import clothes or models" : "open the sign-in window of F5 > Models"; }
    static string Before(string key) { return key == Garment ? "import clothes or models" : "search, sign in or download in F5 > Models"; }

    // The whole package of this version. gone: what a scanner took out of it, or what the ZIP never had
    static Payload Whole(string name, params string[] gone)
    {
        var package = Package(name, Plugin + "=new plugin", Core + "=new core", Data + "=new data", Garment + "=" + New, Online + "=" + NewOnline,
            "editor/profiles/input.txt=new profile", "editor/plugins/modmee_people.txt=new people", "editor/plugins/modmee_src_shape.txt=new shape");
        foreach (var key in gone) File.Delete(At(package.Root, key));
        return package;
    }

    static string Game(string name, string garment, string online)
    {
        string root = Fresh(name, garment);
        Put(root, Relative(Data), "old data");
        if (online != null) Put(root, Relative(Online), online);
        return root;
    }

    static object Call(object thing, string name, params object[] with)
    {
        var step = thing.GetType().GetMethod(name, with.Select(w => w.GetType()).ToArray());
        Need(step != null, "this setup has no " + name);
        try { return step.Invoke(thing, with); }
        catch (TargetInvocationException e) { throw e.InnerException; }
    }

    // What the window says before the installation. more: other files are installed. brief: on the page, otherwise in the question
    static string Ahead(Transaction tx, bool more, bool brief) { return (string)Call(tx, "Missing", more, brief); }

    static void NotThere(string root, IEnumerable<string> keys)
    {
        foreach (var key in keys) Need(!File.Exists(At(root, Relative(key))), Short(key) + " is there");
    }

    static void Without()
    {
        var whole = Whole("whole");
        string model = Game("model", Old1, Old2);
        new Transaction(whole, model).Install();
        var complete = Snapshot(model);
        Func<IEnumerable<string>, string[], IEnumerable<string>> less = (shot, keys) => keys.Aggregate(shot, (s, key) => Without(s, Relative(key)));
        Func<string, string[], string> tag = (name, keys) => name + String.Concat(keys.Select(key => Short(key).Substring(6, 2)));

        foreach (var gone in new[] { new[] { Online }, new[] { Garment }, Both })
        {
            string names = String.Join(" and ", gone.Select(Short)), them = gone.Length == 1 ? "it" : "them";
            var cannot = gone.Select(Cannot).ToArray();
            foreach (int code in new[] { 0, 225, 226, 5 })
                Case(names + (code == 0 ? " missing in the package" : " blocked in the package (" + code + ")") +
                    ": everything else is installed, and it is said before and after", () => {
                    var package = Whole(tag("lacks" + code, gone), code == 0 ? gone : new string[0]);
                    string root = Game(tag("lacks" + code, gone), Old1, Old2);
                    var before = Snapshot(root);
                    if (code != 0) Scanner(path => { if (gone.Any(key => path == At(package.Root, key))) throw Virus(code); });
                    var tx = new Transaction(package, root);
                    var why = cannot.Concat(new[] { names, "virus scanner", " too: ", code == 0 ? "not in this package" : "Windows does not let setup read " + names,
                        gone.Length == 1 ? "it does not fit this version" : "they do not fit this version" }).ToArray();
                    string never = code == 0 ? "does not let setup read" : "in this package";
                    Says(Ahead(tx, true, false), why.Concat(new[] { "Everything else gets installed." }).ToArray(), never, "is installed", "To add ");
                    Says(Ahead(tx, true, true), new[] { names, "Everything else gets installed." }.Concat(cannot).ToArray(), never);
                    // the strict check asks Windows and not the scanner of this test (a real refusal: tests/installer_windows.cs)
                    if (code == 0) Refused(() => package.Verify(), "the strict check of --verify");
                    string dir = tx.Install();
                    Need(dir != null, "no installation");
                    Says(Note(tx), why.Concat(new[] { "Everything else is installed.", "To add " + them + " later, run setup from a complete ZIP of this version." }).ToArray(), never, "gets installed");
                    Need(package.Select(new Installation(root)).Count == 0, "something is left to do");
                    Same(Snapshot(root), less(complete, gone), "after the update");
                    Need(Copies(root, Old1) + Copies(root, Old2) == 0, "a copy of an old program");
                    Need(Copies(root, "old plugin") + Copies(root, "old core") + Copies(root, "old data") == 3, "another file is missing in the backup");
                    Need(Journal(dir, "installed.txt").All(l => System.Text.RegularExpressions.Regex.IsMatch(l, "^\\S+ (-|[0-9a-f]{64}) [0-9a-f]{64}$")), "the form of the journal");
                    tx.Undo(dir);
                    Scanner(null);
                    Same(Snapshot(root), less(before, Both), "after undo");
                    Says(Note(tx), new[] { "were not kept in the backup", "modmee_garment.exe", "modmee_online.exe", "To get them back, install that version from its own ZIP." });
                });
            Case("the complete package after one without " + names + ": the window offers it, and only the missing file is added", () => {
                string root = Game(tag("later", gone), Old1, Old2);
                var before = Snapshot(root);
                string first = new Transaction(Whole(tag("later", gone), gone), root).Install();
                var now = Snapshot(root);
                Same(whole.Select(new Installation(root)), gone, "what it offers");
                var tx = new Transaction(whole, root);
                Need(Ahead(tx, true, false) == null, "it says: " + Ahead(tx, true, false));
                string dir = tx.Install();
                Need(Note(tx) == null, "it says: " + Note(tx));
                Same(Journal(dir, "installed.txt").Select(l => l.Split(' ')[0]), gone, "what it added");
                Same(Snapshot(root), complete, "after it");
                tx.Undo(tx.Last());
                Same(Snapshot(root), now, "after undo of the second one");
                Need(Note(tx) == null, "it says: " + Note(tx));
                // the setup of a later version reads what this one wrote, and leaves the undo to this one, as before
                var next = new Transaction(Package("next", Plugin + "=next plugin", Core + "=next core", Data + "=next data", Garment + "=next converter", Online + "=next online",
                    "editor/profiles/input.txt=next", "editor/plugins/modmee_people.txt=next", "editor/plugins/modmee_src_shape.txt=next"), root);
                Need(next.Last() == first && !next.Interrupted(), "Undo last install does not mean the first one");
                Says(Refused(() => next.Undo(first), "undo by another version"), new[] { "Use the original version of the installer to undo these files" });
                Same(Snapshot(root), now, "nothing may change");
                tx.Undo(first);
                Same(Snapshot(root), less(before, Both), "after undo of the first one");
            });
            Case("a first install from a package without " + names + ": not a word about an old one, and undo takes everything away again", () => {
                string root = Fresh(tag("firstwithout", gone), null);
                var before = Snapshot(root);
                var tx = new Transaction(Whole(tag("first", gone), gone), root);
                Says(Ahead(tx, true, false), new[] { names, "Everything else gets installed." }.Concat(cannot).ToArray(), "the old", "does not fit", "do not fit", "in your game");
                string dir = tx.Install();
                Says(Note(tx), new[] { names, "Everything else is installed." }.Concat(cannot).ToArray(), "the old", "does not fit", "do not fit", "in your game", "backup");
                NotThere(root, gone);
                tx.Undo(dir);
                Same(Snapshot(root), before, "after undo");
                Need(Note(tx) == null, "it says: " + Note(tx));
            });
            Case("the package has no " + names + ", and setup does not know what is in the game: it stays, and nothing is missing then", () => {
                string root = Game(tag("unknown", gone), gone.Contains(Garment) ? Own : Old1, gone.Contains(Online) ? Own + " too" : Old2);
                var before = Snapshot(root);
                var tx = new Transaction(Whole(tag("unknown", gone), gone), root);
                Says(Ahead(tx, true, false), new[] { "Setup does not know the " + names + " in your game and leaves " + them + " there." }, " too: ", "Modmee cannot");
                string dir = tx.Install();
                Says(Note(tx), new[] { "Setup does not know the " + names + " in your game and left " + them + " there.", "To add " }, " too: ", "Modmee cannot");
                foreach (var key in gone) Need(Snapshot(root).Intersect(before).Any(f => f.StartsWith(Relative(key) + " ")), Short(key) + " was touched");
                Need(!Journal(dir, "installed.txt").Any(l => gone.Contains(l.Split(' ')[0])), "a file that stays is in the journal");
                Need(!Directory.GetFiles(dir, "*.new").Any(), "a file that nobody needs in the backup");
                tx.Undo(dir);
                Same(Snapshot(root), less(before, Both.Except(gone).ToArray()), "after undo");
            });
            Case("the package has no " + names + ", and the scanner blocks the old one in the game: it stays there, and that is said", () => {
                string root = Game(tag("blocked", gone), Old1, Old2);
                var before = Snapshot(root);
                Scanner(path => { if (gone.Any(key => path == At(root, Relative(key)))) throw Virus(225); });
                var tx = new Transaction(Whole(tag("blocked", gone), gone), root);
                Says(Ahead(tx, true, false), new[] { "blocked, and setup leaves " + them + " there" }.Concat(cannot).ToArray(), " too: ", "does not know");
                string dir = tx.Install();
                Says(Note(tx), new[] { "blocked, and setup left " + them + " there" }.Concat(cannot).ToArray(), " too: ", "does not know");
                tx.Undo(dir);
                Scanner(null);
                Same(Snapshot(root), less(before, Both.Except(gone).ToArray()), "after undo");
            });
            Case("nothing else is new, and the package has no " + names + " either: said, and nothing changes", () => {
                string root = Game(tag("same", gone), Old1, Old2);
                var package = Whole(tag("same", gone), gone);
                string dir = new Transaction(package, root).Install();
                var now = Snapshot(root);
                var tx = new Transaction(package, root);
                Need(package.Select(new Installation(root)).Count == 0, "the window offers an installation that does nothing");
                Says(Ahead(tx, false, true), new[] { names, "not in this package", "Everything else is up to date." }.Concat(cannot).ToArray(), "installed");
                Need(tx.Install() == null, "an installation without a file");
                Same(Snapshot(root), now, "nothing may change");
                Need(tx.Last() == dir, "Undo last install means something else now");
            });
            Case("only an old " + names + " is left to do, and the package has no new one: it goes, and undo says how to get it back", () => {
                string root = Game(tag("late", gone), Old1, Old2);
                var package = Whole(tag("late", gone), gone);
                new Transaction(package, root).Install();
                var now = Snapshot(root);
                foreach (var key in gone) Put(root, Relative(key), Old3);
                Same(package.Select(new Installation(root)), gone, "what it offers");
                var tx = new Transaction(package, root);
                string dir = tx.Install();
                Same(Snapshot(root), now, "after it");
                Says(Note(tx), new[] { names, " too: " });
                Need(Copies(root, Old3) == 0, "a copy of an old program");
                tx.Undo(dir);
                Says(Note(tx), new[] { "not kept in the backup", "To get " + them + " back, install that version from its own ZIP." }.Concat(gone.Select(Before)).ToArray());
            });
        }
        // The scanner wakes up while setup works: before the n-th time that setup touches the new program, in the package, in the
        // folder of the backup or in its place
        foreach (var key in Both)
        foreach (var kind in new[] { "blocks", "takes away", "blocks and then takes away" })
        foreach (var old in new[] { Old1, Own, null })
            Case("a scanner " + kind + " the new " + Short(key) + " at any moment, " + (old == null ? "none in the game" : old == Own ? "one in the game that setup does not know" :
                "an old one in the game") + ": the update goes on without it", () => {
                string place = Relative(key), other = Both.Single(k => k != key);
                int last = 0;
                for (int n = 0; ; n++)
                {
                    string name = tag("wakes" + kind.Replace(" ", "") + (old == null ? "-none" : old == Own ? "-own" : "") + n, new[] { key });
                    string root = Game(name, key == Garment ? old : Old1, key == Online ? old : Old2);
                    var package = Whole(name);
                    var before = Snapshot(root);
                    int seen = 0;
                    Scanner(path => {
                        if (!Holds(path, Text(key)) || seen++ < n) return;
                        if (kind != "blocks") File.Delete(path);
                        if (kind != "takes away") throw Virus(kind == "blocks" ? 225 : 5);
                    });
                    var tx = new Transaction(package, root);
                    string dir = tx.Install(), at = "moment " + n + ": ";
                    bool hit = seen > n;
                    Need(dir != null && !tx.Interrupted(), at + "no installation");
                    Same(Without(Snapshot(root), place), Without(complete, place), at + "the other files");
                    if (hit) Says(Note(tx), new[] { Short(key), "Everything else is installed.", "To add it later", "virus scanner" });
                    else Need(Is(root, place, Text(key)), at + "the program is not there");
                    Need(Copies(root, Old1) + Copies(root, Old2) == 0, at + "a copy of an old program");
                    Need(old != Own || Is(root, place, Own) || Copies(root, Own) == 1, at + "the one that somebody built is lost");
                    Need(old != Old1 || !Is(root, place, Old1), at + "the old one stays beside a newer editor");
                    // undo with the scanner still at work: everything else comes back. Without it: this one too, if there is a copy
                    if (n % 2 == 0) Scanner(null);
                    tx.Undo(dir);
                    Scanner(null);
                    var then = less(before, Both);
                    Same(less(Snapshot(root), Both), then, at + "after undo");
                    Need(!File.Exists(At(root, Relative(other))), at + "the new " + Short(other) + " stays with the older version");
                    if (old == Own) Need(Is(root, place, Own), at + "the one that somebody built did not come back");
                    else if (File.Exists(At(root, place))) Says(Note(tx), new[] { Short(key), "blocked", "so setup left it there" });
                    if (!hit) { last = n; break; }
                }
                Need(last > 3, "setup asked only " + last + " times");
            });
        foreach (var key in Both)
        {
            Case("a wrong " + Short(key) + " in the package still stops setup, in the words as before", () => {
                var package = Whole(tag("wrong", new[] { key }));
                File.WriteAllText(At(package.Root, key), "something else");
                string root = Game(tag("wrong", new[] { key }), Old1, Old2);
                var before = Snapshot(root);
                var tx = new Transaction(package, root);
                string said = Refused(() => tx.Install(), "a wrong program");
                Need(said == Refused(() => package.Verify(), "the strict check") && said.Contains(Short(key)), "other words: " + said);
                Same(Snapshot(root), before, "nothing may change");
                Need(!Directory.Exists(Path.Combine(root, "Modmee-backups")), "a backup of nothing");
            });
            foreach (int code in new[] { 32, 33 })
                Case(Short(key) + " in the package is in use (" + code + "): setup stops, as before", () => {
                    var package = Whole(tag("inuse" + code, new[] { key }));
                    string root = Game(tag("inuse" + code, new[] { key }), Old1, Old2);
                    var before = Snapshot(root);
                    Scanner(path => { if (path == At(package.Root, key)) throw Virus(code); });
                    var tx = new Transaction(package, root);
                    Says(Refused(() => tx.Install(), "a file in use"), new[] { Short(key) }, "not in this package");
                    Need(Ahead(tx, true, false) == null, "it says: " + Ahead(tx, true, false));
                    Same(Snapshot(root), before, "nothing may change");
                });
            Case("another file is missing beside " + Short(key) + ": setup stops, in the words as before", () => {
                var package = Whole(tag("another", new[] { key }), key, Data);
                string root = Game(tag("another", new[] { key }), Old1, Old2);
                var before = Snapshot(root);
                var tx = new Transaction(package, root);
                string said = Refused(() => tx.Install(), "a package without its data");
                Need(said == Refused(() => package.Verify(), "the strict check") && said.Contains(Short(Data)), "other words: " + said);
                Same(Snapshot(root), before, "nothing may change");
            });
            Case("only " + Short(key) + " is new, and a scanner takes it at once: no installation that could be undone", () => {
                string root = Game(tag("atonce", new[] { key }), Old1, Old2), place = At(root, Relative(key));
                string dir = new Transaction(whole, root).Install();
                File.Delete(place);
                var now = Snapshot(root);
                Scanner(path => { if (path == place && File.Exists(path)) File.Delete(path); });
                var tx = new Transaction(whole, root);
                Need(tx.Install() == null, "an installation that installed nothing");
                Says(Note(tx), new[] { Short(key), "blocked or taken away during the installation", "Everything else is up to date.", Cannot(key), "To add it later" }, "installed");
                Same(Snapshot(root), now, "nothing may change");
                Need(!tx.Interrupted() && tx.Last() == dir, "Undo last install means something else now");
            });
        }
        Case("the check before the window: a helper may be missing, --verify wants every file", () => {
            foreach (var key in new[] { Garment, Online, Data, Plugin, "editor/plugins/modmee_people.txt" })
            {
                var package = Whole(tag("check", new[] { key }), key);
                Refused(() => package.Verify(), "the strict check without " + Short(key));
                if (Both.Contains(key)) Need((int)Call(package, "Verify", true) == 8, "the number of files");
                else Refused(() => Call(package, "Verify", true), "a package without " + Short(key));
            }
            Need(whole.Verify() == 8 && (int)Call(whole, "Verify", true) == 8, "a complete package");
        });
        Case("the last step fails after both old programs went: rolled back, and it is said how to get them back", () => {
            string root = Game("rollback", Old1, Old2);
            var before = Snapshot(root);
            Scanner(path => { if (Holds(path, Old1) && Pending(root) != null) Directory.CreateDirectory(Path.Combine(Pending(root), "installed.txt")); });
            var tx = new Transaction(Whole("rollback", Both), root);
            Says(Refused(() => tx.Install(), "no journal"), new[] { "Rolled back the failed install", "were not kept in the backup", "Without them the older version cannot",
                "To get them back, install that version from its own ZIP." }, "Everything else is installed");
            Same(Snapshot(root), less(before, Both), "after the rollback");
            Need(Copies(root, Old1) + Copies(root, Old2) == 0, "a copy of an old program");
        });
        Case("something else fails before their turn: rolled back, and both old programs were never touched", () => {
            string root = Game("rollbackearly", Old1, Old2);
            Put(root, "profiles", "a file where setup needs a folder");
            var before = Snapshot(root);
            var tx = new Transaction(Whole("rollbackearly", Both), root);
            Says(Refused(() => tx.Install(), "a blocked folder"), new[] { "Rolled back the failed install" }, "not kept", "Everything else is installed");
            Same(Snapshot(root), before, "after the rollback");
        });
        Case("the computer stops at any step of an update without both: Recover brings back what there is", () => {
            var olds = new Dictionary<string, string> { { Plugin, "old plugin" }, { Core, "old core" }, { Data, "old data" }, { Garment, Old1 }, { Online, Old2 } };
            var package = Whole("stops", Both);
            for (int done = 0; ; done++)
            {
                string root = Game("stops" + done, Old1, Old2);
                var before = Snapshot(root);
                string dir = new Transaction(package, root).Install();
                var keys = Journal(dir, "installed.txt").Select(l => l.Split(' ')[0]).ToArray();
                Need(keys.Skip(keys.Length - 2).SequenceEqual(new[] { Online, Garment }), "the two are not the last files of the update");
                if (done > keys.Length) break;
                for (int i = done; i < keys.Length; i++)
                {
                    string dest = At(root, Relative(keys[i]));
                    if (File.Exists(dest)) File.Move(dest, Path.Combine(dir, i + ".new"));
                    if (olds.ContainsKey(keys[i])) File.WriteAllText(dest, olds[keys[i]], new UTF8Encoding(false));
                }
                File.Move(Path.Combine(dir, "installed.txt"), Path.Combine(dir, "pending.txt"));
                var tx = new Transaction(done % 2 == 0 ? package : whole, root);
                Need(tx.Interrupted(), "not interrupted");
                tx.Undo(tx.Last());
                var went = keys.Take(done).Where(key => Both.Contains(key)).ToArray();
                Same(Snapshot(root), less(before, went), "stopped after " + done);
                if (went.Length == 0) Need(Note(tx) == null, "it says: " + Note(tx));
                else Says(Note(tx), went.Select(Short).Concat(new[] { "not kept in the backup", "install that version from its own ZIP." }).ToArray());
            }
        });
        Case("copies of both old programs from older setups go together, and the words fit both", () => {
            string root = Game("sweepboth", Old1, Old2);
            OldSetup(root, 1, "installed.txt", Plugin + "=plugin 1", Garment + "=" + Old2, Online + "=" + Old3);
            OldSetup(root, 2, "installed.txt", Core + "=core 2", Garment + "=" + Own, Online + "=" + Own + " too");
            Need(Copies(root, Old1) == 1 && Copies(root, Old2) == 2 && Copies(root, Old3) == 1, "the copies of the older setups");
            var tx = new Transaction(whole, root);
            tx.Install();
            Need(Copies(root, Old1) + Copies(root, Old2) + Copies(root, Old3) == 0, "a copy of an old program is left");
            Need(Copies(root, Own) == 1 && Copies(root, Own + " too") == 1, "the two that somebody built are not in the backup");
            Says(Note(tx), new[] { "Setup deleted 4 copies of the old converter (modmee_garment.exe) and the old download program (modmee_online.exe) from Modmee-backups",
                "older versions of them" });
        });
        Case("the page says which copies are not made: none, one, both", () => {
            Func<string, string, string, string> page = (name, garment, online) => (string)Call(new Transaction(whole, Game(name, garment, online)), "Except");
            Need(page("page0", Own, null) == "", "one that is backed up");
            Need(page("page1", Old1, Own) == ", except the old modmee_garment.exe", page("page1b", Old1, Own));
            Need(page("page2", null, Old2) == ", except the old modmee_online.exe", page("page2b", null, Old2));
            Need(page("page3", Old1, Old2) == ", except the old modmee_garment.exe and modmee_online.exe", page("page3b", Old1, Old2));
        });
    }

    static int Main(string[] args)
    {
        string start = Path.Combine(Path.GetFullPath(args.Length > 0 ? args[0] : "."), "backup-" + Guid.NewGuid().ToString("N").Substring(0, 6));
        foreach (var key in new[] { Garment, Online })
        {
            work = Path.Combine(start, key == Garment ? "garment" : "online");
            Directory.CreateDirectory(work);
            About(key);
            List();
            foreach (var old in new[] { Old1, Old2, Old3 }) Know(old);
            files = Package("this", new[] { Plugin + "=new plugin", Core + "=new core", Data + "=new data", key + "=" + New,
                "editor/profiles/input.txt=new profile", "editor/plugins/modmee_people.txt=new people", "editor/plugins/modmee_src_shape.txt=new shape" }.Concat(key == Garment ? new[] { Online + "=new online" } : new string[0]).ToArray());
            Updates();
            Gone();
            Before();
            Scanners();
            Halfway();
            Stops();
            Chains();
            Lmb();
            Sweeps();
            Twice();
        }
        About(Garment);
        work = Path.Combine(start, "both");
        Directory.CreateDirectory(work);
        Without();
        Console.WriteLine(wrong == 0 ? "PASS " + ran + " checks of old converters in backups" : wrong + " of " + ran + " WRONG");
        return wrong == 0 ? 0 : 1;
    }
}
