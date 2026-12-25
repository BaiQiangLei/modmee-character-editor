// SPDX-License-Identifier: GPL-3.0-or-later
// Recover of a stopped installation can be refused for good: the list in its backup is cut off, a copy is gone, somebody changed a
// file since. Install waits for Recover, so there was no way on at all. Now setup offers to put the backup of that operation aside.
// This runs the real Installation.cs, LmbConfig.cs and Transaction.cs on made-up folders. The new members are asked for by name, so
// that the same test also compiles with an older setup and says there what is missing.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using Modmee.Setup;

class InstallerAside
{
    const BindingFlags Hidden = BindingFlags.Static | BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public;
    const string Plugin = "editor/plugins/modmee.asi", Core = "editor/plugins/modmee_core/modmee_core.dll",
        Garment = "editor/plugins/modmee_core/modmee_garment.exe", People = "editor/plugins/modmee_people.txt";
    const string Wait = "Recover the interrupted installation first", Old = "Modmee-backups-old";
    static readonly string[] Keys = { Plugin, Core, Garment, People };
    static string work;
    static int wrong, ran;
    static Payload files;

    static void Case(string label, Action body)
    {
        ran++;
        string fault = null;
        try { body(); }
        catch (Exception e) { fault = e is TargetInvocationException && e.InnerException != null ? e.InnerException.Message : e.Message; }
        if (fault != null) wrong++;
        Console.WriteLine((fault == null ? "ok     " : "WRONG  ") + label + (fault == null ? "" : "  | " + fault.Replace("\r", "").Replace("\n", " / ")));
    }

    static void Need(bool ok, string what) { if (!ok) throw new Exception(what); }

    // The message of a refusal. null: it went through
    static string Try(Action step)
    {
        try { step(); return null; }
        catch (IOException e) { return e.Message; }
        catch (UnauthorizedAccessException e) { return e.Message; }
    }

    static string At(string root, string name) { return Path.Combine(root, name.Replace('/', Path.DirectorySeparatorChar)); }
    static string Place(string root, string key) { return At(root, key.Substring(key.IndexOf('/') + 1)); }
    static string Text(string path) { return File.Exists(path) ? File.ReadAllText(path) : null; }

    static string Put(string path, string text)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(path));
        File.WriteAllText(path, text, new UTF8Encoding(false));
        return path;
    }

    // Name and content of every file. backups: also those that setup keeps
    static List<string> Shot(string folder, bool backups)
    {
        string part = Path.DirectorySeparatorChar + "Modmee-backups";
        return Directory.GetFiles(folder, "*", SearchOption.AllDirectories).Where(f => backups || !f.Contains(part))
            .OrderBy(f => f, StringComparer.Ordinal).Select(f => f.Substring(folder.Length + 1) + " " + Files.Hash(f)).ToList();
    }

    static void Same(List<string> now, List<string> then, string what)
    {
        Need(now.SequenceEqual(then), what + ": " + String.Join(", ", now.Except(then).Concat(then.Except(now))));
    }

    static void Rights(string file, string rights)
    {
        using (var chmod = System.Diagnostics.Process.Start("chmod", rights + " \"" + file + "\"")) chmod.WaitForExit();
    }

    static bool Stuck(Transaction tx)
    {
        var stuck = typeof(Transaction).GetProperty("Stuck", Hidden);
        return stuck != null && (bool)stuck.GetValue(tx, null);
    }

    static string SetAside(Transaction tx, string dir)
    {
        return (string)typeof(Transaction).GetMethod("SetAside", Hidden).Invoke(tx, new object[] { dir });
    }

    static string Fresh(string name)
    {
        string root = Path.Combine(work, "games", name);
        Put(At(root, "vise_core.dll"), "runtime");
        Put(At(root, "vise-bundle.json"), "{\"platform\":\"windows-x64\",\"version\":\"0.8.0\",\"core_library\":\"vise_core.dll\"," +
            "\"schema\":\"vise.bundle_manifest.v1\",\"target_build\":\"1.0.2.1\"}");
        Put(At(root, "plugins/vise-menu.asi"), "menu");
        Put(At(root, "plugins/modmee.ini"), "my settings");
        Put(Place(root, Plugin), "the plugin before");
        Put(Place(root, Core), "the core before");
        return root;
    }

    // An installation of this version, stopped before its last line: every file is new, and the list still says that it is not done
    static string Stopped(string root)
    {
        string dir = new Transaction(files, root).Install();
        File.Move(Path.Combine(dir, "installed.txt"), Path.Combine(dir, "pending.txt"));
        return dir;
    }

    static bool Whole(string root) { return Keys.All(key => Text(Place(root, key)) == Text(At(files.Root, key))) && Text(At(root, "plugins/modmee.ini")) == "my settings"; }

    // Recover is refused, and trying again changes nothing. The game stays as it is, setup shows a way on, and after it Install works.
    static void LeadsOn(string root, string dir, string reason)
    {
        var now = Shot(root, false);
        var kept = Shot(dir, true);
        var tx = new Transaction(files, root);
        for (int go = 0; go < 2; go++)
        {
            string said = Try(() => tx.Undo(tx.Last()));
            Need(said != null, "Recover went through");
            Need(said.Contains(reason), "Recover says: " + said);
            Need((Try(() => tx.Install()) ?? "went through").Contains(Wait), "Install over a stopped operation");
            Need(Stuck(tx), "Recover is refused (" + said.Split('\n')[0] + "), Install waits for Recover, and setup shows no way on");
        }
        Same(Shot(root, false), now, "Recover was refused and changed files all the same");
        Same(Shot(dir, true), kept, "Recover was refused and changed the backup all the same");
        string to = SetAside(tx, dir);
        Need(to == Path.Combine(root, Old, Path.GetFileName(dir)) && !Directory.Exists(dir), "the backup is in " + to);
        Same(Shot(to, true), kept, "the backup that was put aside");
        Same(Shot(root, false), now, "files of the game after it");
        Need(!Stuck(tx) && !tx.Interrupted() && !new Transaction(files, root).Interrupted(), "still waiting for Recover");
        tx.Install();
        Need(Whole(root), "not every file of this version is in place");
        if (tx.Last() == null || !File.Exists(Path.Combine(tx.Last(), "installed.txt"))) return; // everything was in place already
        tx.Undo(tx.Last());
        Same(Shot(root, false), now, "Undo of the new installation");
        Same(Shot(to, true), kept, "the backup that was put aside, at the end");
    }

    static void Refusals()
    {
        Case("the list was cut off in the middle of a line", () => {
            string root = Fresh("cut"), dir = Stopped(root), list = Path.Combine(dir, "pending.txt");
            string text = File.ReadAllText(list);
            Put(list, text.Substring(0, text.LastIndexOf(' ')));
            LeadsOn(root, dir, "Invalid backup entry.");
        });
        Case("the list was cut off in the middle of a checksum", () => { // (which refusal it is depends on the line that it hits)
            string root = Fresh("half-line"), dir = Stopped(root), list = Path.Combine(dir, "pending.txt");
            string text = File.ReadAllText(list);
            Put(list, text.Substring(0, text.TrimEnd().Length - 20));
            LeadsOn(root, dir, "");
        });
        Case("the list is empty, as after a power cut", () => {
            string root = Fresh("empty"), dir = Stopped(root);
            Put(Path.Combine(dir, "pending.txt"), "");
            LeadsOn(root, dir, "Empty backup journal.");
        });
        Case("the list is nothing but zeros, as after a power cut", () => {
            string root = Fresh("zeros"), dir = Stopped(root);
            Put(Path.Combine(dir, "pending.txt"), new string('\0', 700));
            LeadsOn(root, dir, "Invalid backup entry.");
        });
        Case("the list is far too long", () => {
            string root = Fresh("long"), dir = Stopped(root);
            Put(Path.Combine(dir, "pending.txt"), new string('x', 40000));
            LeadsOn(root, dir, "Invalid journal.");
        });
        Case("a copy in the backup is gone", () => {
            string root = Fresh("gone"), dir = Stopped(root);
            foreach (var copy in Directory.GetFiles(dir, "*.bak").Take(1)) File.Delete(copy);
            LeadsOn(root, dir, "Original backup missing or changed");
        });
        Case("a copy in the backup is only half there", () => {
            string root = Fresh("half"), dir = Stopped(root);
            foreach (var copy in Directory.GetFiles(dir, "*.bak")) Put(copy, "the");
            LeadsOn(root, dir, "Original backup missing or changed");
        });
        Case("a folder lies where a file of the update was", () => {
            string root = Fresh("folder"), dir = Stopped(root), place = Place(root, People);
            File.Delete(place);
            Directory.CreateDirectory(place);
            var tx = new Transaction(files, root);
            string said = Try(() => tx.Undo(tx.Last()));
            Need(said != null && said.Contains("A folder occupies") && Stuck(tx), "Recover is refused (" + said + "), and setup shows no way on");
            SetAside(tx, dir);
            Need(!tx.Interrupted() && Directory.Exists(place), "after it");
        });
        Case("the list names a file that this version does not know", () => {
            string root = Fresh("unknown"), dir = Stopped(root), list = Path.Combine(dir, "pending.txt");
            File.AppendAllText(list, "editor/plugins/modmee_core/another.dll - " + new string('a', 64) + "\n");
            LeadsOn(root, dir, "Backup belongs to another package.");
        });
        Case("the list names settings of a launcher that is not there any more", () => {
            string root = Fresh("launcher"), dir = Stopped(root), list = Path.Combine(dir, "pending.txt");
            Put(list, "lmb/env.ini - " + new string('a', 64) + "\n" + File.ReadAllText(list));
            LeadsOn(root, dir, "Restore the original LMB layout before recovery.");
        });
        Case("somebody changed a file since: it stays as it is, and the installation after it keeps a copy", () => {
            string root = Fresh("edit"), dir = Stopped(root), place = Place(root, Core);
            Put(place, "a core that somebody built");
            LeadsOn(root, dir, "A newer edit is present.");
            Need(Text(place) == "a core that somebody built", "the file of the player");
            string last = new Transaction(files, root).Install();
            Need(Directory.GetFiles(last, "*.bak").Any(f => Text(f) == "a core that somebody built"), "no copy of it in Modmee-backups");
        });
        Case("the setup of another version was stopped: Recover goes back, or setup shows a way on", () => {
            string root = Fresh("other"), dir = Path.Combine(root, "Modmee-backups", "202612211020301234567-" + new string('a', 32));
            var before = Shot(root, false);
            Put(Path.Combine(dir, "0.bak"), "the plugin before");
            Put(Path.Combine(dir, "1.bak"), "the core before");
            string was = Files.Hash(Place(root, Plugin)) + " " + Files.Hash(Place(root, Core));
            Put(Place(root, Plugin), "plugin of another version");
            Put(Place(root, Core), "core of another version");
            Put(Path.Combine(dir, "pending.txt"), Plugin + " " + was.Split(' ')[0] + " " + Files.Hash(Place(root, Plugin)) + "\n" +
                Core + " " + was.Split(' ')[1] + " " + Files.Hash(Place(root, Core)) + "\n");
            var tx = new Transaction(files, root);
            string said = Try(() => tx.Undo(tx.Last()));
            if (said == null) { Same(Shot(root, false), before, "Recover"); tx.Install(); Need(Whole(root), "not installed"); }
            else LeadsOn(root, dir, "Use the original version of the installer to undo these files.");
        });
    }

    static void NotOffered()
    {
        Case("the game is still open, or a file is in use: no offer, closing it is enough", () => {
            string root = Fresh("open");
            var before = Shot(root, false);
            string dir = Stopped(root);
            var tx = new Transaction(files, root);
            foreach (var name in new[] { "vise_core.dll", "plugins/modmee_core/modmee_core.dll", "plugins/modmee.asi" })
                using (new FileStream(At(root, name), FileMode.Open, FileAccess.Read, FileShare.Read))
                    Need(Try(() => tx.Undo(tx.Last())) != null && !Stuck(tx), name + " in use");
            Need(tx.Last() == dir && tx.Interrupted(), "the backup");
            tx.Undo(tx.Last());
            Need(!Stuck(tx), "after a Recover that worked");
            Same(Shot(root, false), before, "Recover");
        });
        Case("Windows lets nobody at a file (a virus scanner, no rights): no offer, Install would stop at the same file", () => {
            var rule = typeof(Transaction).GetMethod("InUse", Hidden);
            Func<Exception, bool> waits = e => (bool)rule.Invoke(null, new object[] { e });
            Need(waits(new UnauthorizedAccessException()), "a refused file (5) counts as a Recover that never works again");
            Need(!waits(new IOException("Invalid backup entry.")), "a list that is cut off counts as a file in use");
            if (Path.DirectorySeparatorChar == '\\') return;  // the rest takes the rights of a real file away, as Linux does it
            string root = Fresh("shut"), file = Place(root, Plugin);
            var before = Shot(root, false);
            Stopped(root);
            var tx = new Transaction(files, root);
            Rights(file, "000");
            try
            {
                bool shut = false;
                try { File.ReadAllText(file); } catch (UnauthorizedAccessException) { shut = true; }
                if (!shut) { Console.WriteLine("       (rights stop nobody here: not tried on a real file)"); return; }
                Need(Try(() => tx.Undo(tx.Last())) != null && !Stuck(tx), "an offer to put the backup aside");
            }
            finally { Rights(file, "644"); }
            tx.Undo(tx.Last());
            Same(Shot(root, false), before, "Recover");
        });
        Case("another setup is at work: no offer, and nothing is put aside", () => {
            string root = Fresh("two"), dir = Stopped(root);
            Put(Path.Combine(dir, "pending.txt"), "");
            var tx = new Transaction(files, root);
            Need(Try(() => tx.Undo(dir)) != null && Stuck(tx), "setup shows no way on");
            using (new FileStream(Path.Combine(root, "Modmee-backups", "writer.lock"), FileMode.OpenOrCreate, FileAccess.Write, FileShare.None))
            {
                Need(Try(() => tx.Undo(dir)) != null && !Stuck(tx), "an offer while another setup works");
                bool refused = false;
                try { SetAside(tx, dir); } catch (TargetInvocationException e) { refused = e.InnerException is IOException; }
                Need(refused && Directory.Exists(dir) && !Directory.Exists(Path.Combine(root, Old)), "put aside while another setup works");
            }
        });
        Case("Undo of a finished installation is refused: no offer, because nothing waits for it", () => {
            string root = Fresh("finished"), dir = new Transaction(files, root).Install();
            Put(Place(root, Core), "a core that somebody built");
            var tx = new Transaction(files, root);
            Need((Try(() => tx.Undo(tx.Last())) ?? "").Contains("A newer edit is present.") && !Stuck(tx), "an offer");
            if (typeof(Transaction).GetMethod("SetAside", Hidden) == null) return;
            bool refused = false;
            try { SetAside(tx, dir); } catch (TargetInvocationException e) { refused = e.InnerException is IOException; }
            Need(refused && Directory.Exists(dir) && !Directory.Exists(Path.Combine(root, Old)), "the backup of a finished installation was put aside");
            Need(tx.Install() != null && Whole(root), "Install works without it");
        });
    }

    static void Neighbours()
    {
        Case("only the stopped operation goes: older backups stay, and so does what lies in the folder already", () => {
            string root = Fresh("neighbours");
            Put(Place(root, People), "people of a version before");
            string first = new Transaction(files, root).Install();
            Put(Place(root, People), "people of a version after it");
            string dir = Stopped(root);
            Need(dir != first, "two backups");
            Put(Path.Combine(dir, "pending.txt"), "");
            Put(At(root, Old + "/202612201020301234567-" + new string('c', 32) + "/pending.txt"), "from an earlier time");
            Put(At(root, Old + "/note.txt"), "a note of the player");
            var kept = Shot(first, true);
            var beside = Shot(Path.Combine(root, Old), true);
            var tx = new Transaction(files, root);
            Need(Try(() => tx.Undo(dir)) != null && Stuck(tx), "setup shows no way on");
            string to = SetAside(tx, dir);
            Same(Shot(first, true), kept, "the older backup");
            Need(tx.Last() == first && !tx.Interrupted(), "Undo last install means the older one again");
            Need(beside.All(line => Shot(Path.Combine(root, Old), true).Contains(line)) && Directory.GetDirectories(Path.Combine(root, Old)).Length == 2, "what lay there before");
            Need(Directory.Exists(to), "the backup");
        });
        Case("the question says what happened, what goes where, and that nothing is lost", () => {
            var ask = typeof(Transaction).GetMethod("AsideQuestion", Hidden);
            Need(ask != null, "setup has no such question");
            string text = (string)ask.Invoke(null, new object[] { "Invalid backup entry." });
            foreach (var part in new[] { "cannot bring the previous files back", "Invalid backup entry.", Old, "Nothing is deleted", "Install Modmee works again", "Cancel" })
                Need(text.Contains(part), "not said: " + part);
            Need(text.Length < 700, "too long for a message box: " + text.Length);
        });
    }

    static int Main(string[] args)
    {
        work = Path.Combine(Path.GetFullPath(args.Length > 0 ? args[0] : "."), "aside-" + Guid.NewGuid().ToString("N").Substring(0, 6));
        files = new Payload(Path.Combine(work, "package"));
        var expected = (Dictionary<string, string>)typeof(Payload).GetField("Expected", Hidden).GetValue(files);
        expected.Clear();
        foreach (var key in Keys) expected[key] = Files.Hash(Put(At(files.Root, key), "new " + key));
        Refusals();
        NotOffered();
        Neighbours();
        Console.WriteLine(wrong == 0 ? "PASS " + ran + " checks of the way on" : wrong + " of " + ran + " WRONG");
        return wrong == 0 ? 0 : 1;
    }
}
