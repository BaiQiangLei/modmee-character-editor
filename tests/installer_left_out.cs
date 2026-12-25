// SPDX-License-Identifier: GPL-3.0-or-later
// 0.42.5 comes without modmee_online.exe, without the VISE update and without character.bin: the real setup code on made-up folders and
// a made-up package that has none of them. installer_left_out.py compiles this with the sources. Every "program" here is a line of text, and a scanner is a
// function that setup asks before it touches one. Nothing outside the current folder is read or written.
// Everything that is new in setup is called by its name at run time, so the same file also runs against an older setup.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.ExceptionServices;
using System.Text;
using Modmee.Setup;

class InstallerLeftOut
{
    const string Plugin = "editor/plugins/modmee.asi", Core = "editor/plugins/modmee_core/modmee_core.dll",
        Garment = "editor/plugins/modmee_core/modmee_garment.exe", Online = "editor/plugins/modmee_core/modmee_online.exe";
    const string Place = "plugins/modmee_core/modmee_online.exe", Old = "the download program of 0.42.4", Own = "a download program that somebody built",
        Converter = "the converter of this version", None = "ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff";
    static readonly string[] Back = { "F5 > Models works without it. Downloads there need your own Sketchfab API token." };
    // It is this version that does not have the program. Nothing may read as if a scanner had taken it, or as if something were broken.
    static readonly string[] Never = { "scanner", "virus", "taken away", "missing", "blocked", "turn off", "switch off", "disable", "exclusion", "trojan" };
    const BindingFlags Hidden = BindingFlags.Static | BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public;
    static string work;
    static int wrong, ran;

    static void Case(string label, Action body)
    {
        ran++;
        string fault = null;
        try { body(); }
        catch (Exception e) { fault = e.Message; }
        finally { Scanner(null); }
        if (fault != null) wrong++;
        Console.WriteLine((fault == null ? "ok     " : "WRONG  ") + label + (fault == null ? "" : "  | " + fault.Replace("\r", "").Replace("\n", " / ")));
    }

    static void Need(bool ok, string what) { if (!ok) throw new Exception(what); }

    static string Refused(Action step, string what)
    {
        try { step(); }
        catch (IOException e) { return e.Message; }
        throw new Exception("went through: " + what);
    }

    static object Call(object of, string name, params object[] with)
    {
        var step = of.GetType().GetMethods(Hidden).FirstOrDefault(m => m.Name == name && m.GetParameters().Length == with.Length &&
            m.GetParameters().Zip(with, (p, w) => p.ParameterType == w.GetType()).All(fits => fits));
        if (step == null) return null;
        try { return step.Invoke(of, with); }
        catch (TargetInvocationException e) { ExceptionDispatchInfo.Capture(e.InnerException).Throw(); throw; }
    }

    static string Install(Transaction tx) { return (string)(Call(tx, "Install") ?? Call(tx, "Install", false)); }
    static List<string> Offer(Payload package, string root) { var game = new Installation(root); return (List<string>)(Call(package, "Select", game) ?? Call(package, "Select", game, false)); }
    static string Before(Payload package, string root) { return (string)Call(new Transaction(package, root), "Dropped"); }

    static string At(string root, string name) { return Path.Combine(root, name.Replace('/', Path.DirectorySeparatorChar)); }
    static string Relative(string key) { return key.Substring(key.IndexOf('/') + 1); }

    static string Put(string root, string name, string text)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(At(root, name)));
        File.WriteAllText(At(root, name), text, new UTF8Encoding(false));
        return At(root, name);
    }

    static string Hash(string text) { return Files.Hash(Put(work, "text.tmp", text)); }

    static void Says(string words, string[] needed, params string[] never)
    {
        string flat = (words ?? "(nothing)").Replace("\r", "").Replace("\n", " ");
        foreach (var n in needed) Need(flat.IndexOf(n, StringComparison.OrdinalIgnoreCase) >= 0, "not said: " + n + ". It says: " + flat);
        foreach (var n in never) Need(flat.IndexOf(n, StringComparison.OrdinalIgnoreCase) < 0, "should not say: " + n + ". It says: " + flat);
    }

    static Dictionary<string, string> List(object of, string name) { return (Dictionary<string, string>)typeof(Payload).GetField(name, Hidden).GetValue(of); }

    // lies: also in the folder, but not on the list of the package
    static Payload Package(string name, string[] content, params string[] lies)
    {
        string folder = Path.Combine(work, "packages", name);
        Directory.CreateDirectory(folder);
        var package = new Payload(folder);
        List(package, "Expected").Clear();
        foreach (var file in content.Concat(lies))
        {
            int cut = file.IndexOf('=');
            string path = Put(folder, file.Substring(0, cut), file.Substring(cut + 1));
            if (content.Contains(file)) List(package, "Expected")[file.Substring(0, cut)] = Files.Hash(path);
        }
        return package;
    }

    static string[] This { get { return new[] { Plugin + "=new plugin", Core + "=new core", Garment + "=" + Converter }; } }

    static string Json(string version, string build = "1.0.2.1")
    {
        return "{\"platform\":\"windows-x64\",\"version\":\"" + version + "\",\"core_library\":\"vise_core.dll\",\"schema\":\"vise.bundle_manifest.v1\",\"target_build\":\"" + build + "\"}";
    }

    static string Game(string name, string online, string version = "0.5.2")
    {
        string root = Path.Combine(work, "games", name);
        Put(root, "vise_core.dll", "runtime of the player");
        Put(root, "vise-bundle.json", Json(version));
        Put(root, "plugins/vise-menu.asi", "menu of the player");
        Put(root, "plugins/modmee.ini", "my settings");
        Put(root, "plugins/modmee.asi", "old plugin");
        Put(root, "plugins/modmee_core/modmee_core.dll", "old core");
        if (online != null) Put(root, Place, online);
        return root;
    }

    // Everything but the backups: name and content
    static List<string> Snapshot(string root)
    {
        string kept = Path.DirectorySeparatorChar + "Modmee-backups" + Path.DirectorySeparatorChar;
        return Directory.GetFiles(root, "*", SearchOption.AllDirectories).Where(f => !f.Contains(kept))
            .OrderBy(f => f, StringComparer.Ordinal).Select(f => f.Substring(root.Length + 1).Replace('\\', '/') + " " + Files.Hash(f)).ToList();
    }

    static void Same(IEnumerable<string> now, IEnumerable<string> then, string what)
    {
        var more = now.Except(then).ToArray(); var less = then.Except(now).ToArray();
        Need(more.Length == 0 && less.Length == 0, what + ": new or changed: " + String.Join(", ", more) + " | missing: " + String.Join(", ", less));
    }

    static IEnumerable<string> Without(IEnumerable<string> shot, string name) { return shot.Where(f => !f.StartsWith(name + " ")); }

    static int Copies(string root, string text)
    {
        string history = Path.Combine(root, "Modmee-backups"), hash = Hash(text);
        return Directory.Exists(history) ? Directory.GetFiles(history, "*", SearchOption.AllDirectories).Count(f => Files.Hash(f) == hash) : 0;
    }

    static readonly Type Rules = typeof(Payload).Assembly.GetType("Modmee.Setup.Helper");
    static void Scanner(Action<string> answer) { Rules.GetField("Ask", Hidden).SetValue(null, answer ?? delegate { }); }
    static bool Holds(string path, string text) { return File.Exists(path) && File.ReadAllText(path) == text; }

    static Exception Virus() { return new IOException("Operation did not complete successfully because the file contains a virus.", unchecked((int)0x80070000) | 225); }

    // What an older setup wrote: a journal, the copies of what it replaced, and the new content in place
    static string OldSetup(string root, string journal, string[] content)
    {
        string dir = Path.Combine(root, "Modmee-backups", "202612201020301234567-" + new string('a', 32));
        Directory.CreateDirectory(dir);
        var lines = new List<string>();
        foreach (var file in content)
        {
            int cut = file.IndexOf('=');
            string key = file.Substring(0, cut), place = At(root, Relative(key)), old = File.Exists(place) ? Files.Hash(place) : "-";
            if (old != "-") File.Copy(place, Path.Combine(dir, lines.Count + ".bak"));
            lines.Add(key + " " + old + " " + Files.Hash(Put(root, Relative(key), file.Substring(cut + 1))));
        }
        File.WriteAllLines(Path.Combine(dir, journal), lines.ToArray(), Encoding.UTF8);
        return dir;
    }

    static void TheProgram()
    {
        var package = Package("this", This);
        string[] goes = { "modmee_online.exe is not part of this version, so the old one goes." }, went = { "modmee_online.exe is not part of this version, so the old one went." };
        Case("the package is whole without modmee_online.exe: the strict check and the one before the window", () => {
            Need(package.Verify() == 3 && (int)Call(package, "Verify", true) == 3, "the number of files");
        });
        Case("an update from 0.42.4: the old modmee_online.exe goes, no copy of it, and setup says why before and after", () => {
            string root = Game("update", Old);
            Same(Offer(package, root), new[] { Plugin, Core, Garment, Online }, "what it offers");
            Says(Before(package, root), goes.Concat(Back).ToArray(), Never);
            var tx = new Transaction(package, root);
            Need((string)Call(tx, "Missing", true, true) == null, "it says that something is missing: " + Call(tx, "Missing", true, true));
            string dir = Install(tx);
            Need(!File.Exists(At(root, Place)) && Copies(root, Old) == 0, "the old program is still there, or a copy of it");
            Need(File.ReadAllLines(Path.Combine(dir, "installed.txt")).Contains(Online + " " + Hash(Old) + " " + None), "the journal");
            Says(tx.Note, went.Concat(Back).Concat(new[] { "modmee_online.exe", "was not kept in the backup" }).ToArray(), "taken away", "missing", "blocked or");
            Says(tx.Note.Replace("\r", "").Split(new[] { "\n\n" }, StringSplitOptions.None)[0], went.Concat(Back).ToArray(), Never);
            Need(Offer(package, root).Count == 0 && Before(package, root) == null, "it is not finished after the update");
        });
        Case("undo: the rest is back, and it is said that the old program is not", () => {
            string root = Game("undo", Old);
            var before = Snapshot(root);
            var tx = new Transaction(package, root);
            tx.Undo(Install(tx));
            Same(Snapshot(root), Without(before, Place), "after undo");
            Says(tx.Note, new[] { "modmee_online.exe", "was not kept in the backup", "its own ZIP" }, "is not part of this version");
        });
        Case("a first install, and an update of a version that never had the program: not a word about it", () => {
            string root = Game("first", null);
            var before = Snapshot(root);
            var tx = new Transaction(package, root);
            Same(Offer(package, root), new[] { Plugin, Core, Garment }, "what it offers");
            Need(Before(package, root) == null, "before: " + Before(package, root));
            string dir = Install(tx);
            Need(tx.Note == null, "after: " + tx.Note);
            tx.Undo(dir);
            Same(Snapshot(root), before, "after undo");
            Need(tx.Note == null, "after undo: " + tx.Note);
        });
        Case("a modmee_online.exe that setup does not know stays, and setup says it", () => {
            string root = Game("own", Own);
            Same(Offer(package, root), new[] { Plugin, Core, Garment }, "what it offers");
            Says(Before(package, root), Back.Concat(new[] { "modmee_online.exe is not part of this version. Setup does not know the one in your game and leaves it there." }).ToArray(), Never);
            var tx = new Transaction(package, root);
            var before = Snapshot(root);
            string dir = Install(tx);
            Need(Holds(At(root, Place), Own), "it is gone");
            Says(tx.Note, Back.Concat(new[] { "Setup does not know the one in your game and left it there." }).ToArray(), Never);
            Need(Offer(package, root).Count == 0, "it is not finished after the update");
            tx.Undo(dir);
            Same(Snapshot(root), before, "after undo");
        });
        Case("one that Windows does not let setup read stays, and the update goes through", () => {
            string root = Game("shut", Old);
            Scanner(path => { if (Holds(path, Old)) throw Virus(); });
            Says(Before(package, root), Back.Concat(new[] { "modmee_online.exe is not part of this version. The one in your game is blocked, and setup leaves it there." }).ToArray(), "scanner", "taken away");
            var tx = new Transaction(package, root);
            Install(tx);
            Says(tx.Note, new[] { "The one in your game is blocked, and setup left it there." }, "scanner", "taken away");
            Scanner(null);
            Need(Holds(At(root, Place), Old) && Holds(At(root, "plugins/modmee.asi"), "new plugin"), "after the update");
        });
        Case("unpacked over the folder of 0.42.4: its modmee_online.exe is not taken, not checked and not installed", () => {
            foreach (var game in new[] { null, Old, Own })
            {
                string name = "stray" + (game == null ? "" : game == Old ? "-old" : "-own"), root = Game(name, game);
                var stray = Package(name, This, Online + "=" + Old, "runtime/vise_core.dll=another runtime");
                Need(stray.Verify() == 3, "the strict check");
                Need(Offer(stray, root).Contains(Online) == (game == Old), "what it offers");
                Install(new Transaction(stray, root));
                Need(game == Own ? Holds(At(root, Place), Own) : !File.Exists(At(root, Place)), "the program after it: " + game);
                Need(Holds(At(root, "vise_core.dll"), "runtime of the player"), "the runtime of the player changed");
            }
        });
        Case("the converter is missing in the package as well: both are said, each with its own reason", () => {
            string root = Game("both", Old);
            var tx = new Transaction(Package("both", This), root);
            File.Delete(At(Path.Combine(work, "packages", "both"), Garment));
            Need((string)Call(tx, "Missing", true, false) != null && ((string)Call(tx, "Missing", true, false)).IndexOf("modmee_online", StringComparison.Ordinal) < 0,
                "what is missing: " + Call(tx, "Missing", true, false));
            Install(tx);
            var parts = tx.Note.Replace("\r", "").Split(new[] { "\n\n" }, StringSplitOptions.None);
            Says(parts.Single(p => p.Contains("is not part of this version")), went.Concat(Back).ToArray(), Never.Concat(new[] { "modmee_garment" }).ToArray());
            Says(parts[0], new[] { "modmee_garment.exe" }, "modmee_online");
        });
        Case("a copy of the old program that an older setup kept goes too", () => {
            string root = Game("sweep", Old);
            OldSetup(root, "installed.txt", new[] { Online + "=" + Own });
            Need(Copies(root, Old) == 1, "the copy of the older setup");
            var tx = new Transaction(package, root);
            Install(tx);
            Need(Copies(root, Old) == 0, "the copy is still there");
            Says(tx.Note, new[] { "Setup deleted 1 copy of the old download program (modmee_online.exe) from Modmee-backups" });
        });
        Case("a later version that has the program again: added, and away again after its undo", () => {
            string root = Game("later", Old);
            Install(new Transaction(package, root));
            var before = Snapshot(root);
            var later = new Transaction(Package("later", new[] { Plugin + "=next plugin", Core + "=next core", Garment + "=" + Converter, Online + "=the next one" }), root);
            string dir = Install(later);
            Need(Holds(At(root, Place), "the next one"), "it was not added");
            later.Undo(dir);
            Same(Snapshot(root), before, "after undo");
        });
        Case("the computer stops at any step: Recover brings back what there is", () => {
            for (int done = 0; ; done++)
            {
                string root = Game("stops" + done, Old);
                var before = Snapshot(root);
                string dir = Install(new Transaction(package, root));
                var olds = new Dictionary<string, string> { { Plugin, "old plugin" }, { Core, "old core" }, { Online, Old } };
                var keys = File.ReadAllLines(Path.Combine(dir, "installed.txt")).Select(l => l.Split(' ')[0]).ToArray();
                if (done > keys.Length) break;
                for (int i = done; i < keys.Length; i++)
                {
                    string dest = At(root, Relative(keys[i]));
                    if (File.Exists(dest)) File.Move(dest, Path.Combine(dir, i + ".new"));
                    if (olds.ContainsKey(keys[i])) File.WriteAllText(dest, olds[keys[i]], new UTF8Encoding(false));
                }
                File.Move(Path.Combine(dir, "installed.txt"), Path.Combine(dir, "pending.txt"));
                var tx = new Transaction(package, root);
                Need(tx.Interrupted(), "not interrupted");
                tx.Undo(tx.Last());
                Same(Snapshot(root), keys.Take(done).Contains(Online) ? Without(before, Place) : before, "stopped after " + done);
            }
        });
    }

    static readonly string[] Runtime = { "runtime/vise-bundle.json=" + Json("0.8.0"), "runtime/vise_core.dll=runtime 0.8.0", "runtime/plugins/vise-menu.asi=menu 0.8.0" };

    static void TheUpdate()
    {
        var package = Package("vise", This);
        // The real files of VISE 0.8.0 are not here, so lines of text take their places on the list for this group
        var field = typeof(Payload).GetField("OldRuntime", Hidden);
        var known = field == null ? null : (Dictionary<string, string>)field.GetValue(null);
        Case("setup knows the twelve files that its older versions could bring for VISE, and only for undo", () => {
            Need(known != null && known.Count == 12 && known.All(f => f.Key.StartsWith("runtime/") && f.Value.Length == 64), "the list");
            Need(!List(package, "Expected").Keys.Any(k => k.StartsWith("runtime/")), "it is offered");
        });
        if (known != null) foreach (var file in Runtime) known[file.Substring(0, file.IndexOf('='))] = Hash(file.Substring(file.IndexOf('=') + 1));
        foreach (bool stopped in new[] { false, true })
            Case((stopped ? "Recover of a VISE update that was interrupted" : "Undo of a VISE update that an older setup made") + ": the runtime of the player is back", () => {
                string root = Game("runtime" + stopped, null, "0.5.2");
                foreach (var file in This) Put(root, Relative(file.Substring(0, file.IndexOf('='))), file.Substring(file.IndexOf('=') + 1));
                var before = Snapshot(root);
                string dir = OldSetup(root, stopped ? "pending.txt" : "installed.txt", Runtime);
                Need(new Installation(root).VersionText == "0.8.0", "the update is not in place");
                var tx = new Transaction(package, root);
                Need(tx.Last() == dir && tx.Interrupted() == stopped, "setup does not see it");
                tx.Undo(dir);
                Same(Snapshot(root), before, "after undo");
                Need(new Installation(root).VersionText == "0.5.2" && tx.Note == null, "it says: " + tx.Note);
            });
        Case("an update of the editor and VISE by another version: undone by that version, as before", () => {
            string root = Game("mixed", null);
            string dir = OldSetup(root, "installed.txt", new[] { Plugin + "=plugin of 0.42.4" }.Concat(Runtime).ToArray());
            var now = Snapshot(root);
            Says(Refused(() => new Transaction(package, root).Undo(dir), "another version's files"), new[] { "Use the original version of the installer to undo these files." });
            Same(Snapshot(root), now, "nothing may change");
        });
        Case("an update of the editor leaves every file of VISE alone, whatever its version is", () => {
            foreach (var version in new[] { "0.3.1", "0.5.2", "0.8.0", "0.9.10" })
            {
                string root = Game("leaves" + version, null, version);
                var before = Snapshot(root);
                Install(new Transaction(package, root));
                Same(Snapshot(root).Where(f => !f.Contains("modmee")), before.Where(f => !f.Contains("modmee")), version);
            }
        });
        const string newest = "The newest one is at github.com/letilav0/VISE/releases.", stays = "etup does not change it.";
        Action<string, string, string[], string[]> note = (label, json, needed, never) => Case("what it says about VISE, " + label, () => {
            string root = Game("note-" + label.Replace(' ', '-'), null);
            Put(root, "vise-bundle.json", json);
            Says(new Installation(root).Note, needed.Concat(new[] { stays }).ToArray(), never.Concat(new[] { "update", "upgrade", "box" }).ToArray());
        });
        note("an old one", Json("0.3.1"), new[] { "VISE 0.3.1 is an older version", "Custom characters need a newer one", newest }, new string[0]);
        note("0.5.2", Json("0.5.2"), new[] { "VISE 0.5.2 is an older version", newest }, new[] { "Custom characters" });
        note("0.8.0", Json("0.8.0"), new[] { "new enough" }, new[] { "letilav0" });
        note("a newer one", Json("0.9.10"), new[] { "new enough" }, new[] { "letilav0" });
        note("of another game build", Json("0.5.2", "1.0.0.0"), new[] { "another game build", newest }, new string[0]);
        note("without a version", Json("next"), new[] { "unknown", newest }, new string[0]);
    }

    // character.bin and the tools for importing whole characters are a download of their own. An older character.bin in the game stays
    // where it is: the character tools of that older version take it from there, for "Import as character" in F5 as well.
    static void TheCharacterTools()
    {
        const string Module = "editor/plugins/modmee_core/character.bin", There = "plugins/modmee_core/character.bin", Older = "the module of 0.42.4";
        const string first = "Use the original version of the installer to undo these files.";
        var package = Package("tools", This);
        Case("the list inside setup has no character.bin, and the package is complete without it", () => {
            Need(package.Verify() == 3 && !List(package, "Expected").ContainsKey(Module), "the package");
            Need(!Offer(package, Game("tools-new", null)).Contains(Module), "offered to a game without one");
        });
        Case("an older character.bin in the game: the update and its undo leave it alone", () => {
            string root = Game("tools-old", null);
            Put(root, There, Older);
            Put(root, "plugins/modmee_character_0.asi", "an imported character");
            var before = Snapshot(root);
            Need(!Offer(package, root).Contains(Module), "offered");
            string dir = Install(new Transaction(package, root));
            Need(Holds(At(root, There), Older) && Holds(At(root, "plugins/modmee_character_0.asi"), "an imported character"), "changed by the update");
            Need(Holds(At(root, "plugins/modmee_core/modmee_core.dll"), "new core") && Copies(root, Older) == 0, "the update");
            Need(!File.ReadAllText(Path.Combine(dir, "installed.txt")).Contains("character.bin"), "in the journal");
            new Transaction(package, root).Undo(dir);
            Same(Snapshot(root), before, "after undo");
        });
        // 0.42.4 writes such a journal when it brings back the one file that a scanner took
        foreach (bool stopped in new[] { false, true })
            foreach (bool alone in new[] { true, false })
                Case((stopped ? "Recover" : "Undo") + " of an older installation that brought " + (alone ? "only character.bin" : "character.bin and a file of this version") +
                        (stopped ? " and was stopped: back to what was there, and then this version installs" : ": undone by that version, as before"), () => {
                    string root = Game("tools-journal" + stopped + alone, null);
                    var before = Snapshot(root);
                    string dir = OldSetup(root, stopped ? "pending.txt" : "installed.txt",
                        (alone ? new string[0] : new[] { Plugin + "=new plugin" }).Concat(new[] { Module + "=" + Older }).ToArray());
                    var now = Snapshot(root);
                    var tx = new Transaction(package, root);
                    Need(tx.Last() == dir && tx.Interrupted() == stopped, "setup does not see it");
                    if (!stopped)
                    {
                        Says(Refused(() => tx.Undo(dir), "another version's files"), new[] { first });
                        Same(Snapshot(root), now, "nothing may change");
                        Need(File.Exists(Path.Combine(dir, "installed.txt")), "the journal is gone");
                        return;
                    }
                    // Its own setup does not start when a scanner took a file out of its package, and Install waits for Recover
                    Says(Refused(() => Install(tx), "an update over a stopped one"), new[] { "Recover the interrupted installation first" });
                    Same(Snapshot(root), now, "nothing may change before Recover");
                    tx.Undo(dir);
                    Same(Snapshot(root), before, "after Recover");
                    Need(!tx.Interrupted() && File.Exists(Path.Combine(dir, "restored.txt")), "the journal still says that it was stopped");
                    Need(Copies(root, Older) == 1, "the file that the stopped setup had brought is not in the backup");
                    Install(tx);
                    Need(Holds(At(root, "plugins/modmee.asi"), "new plugin") && Holds(At(root, "plugins/modmee_core/modmee_core.dll"), "new core") && !File.Exists(At(root, There)), "the update after it");
                });
        Case("a file that no version of Modmee had is still refused as another package's", () => {
            string root = Game("tools-foreign", null);
            string dir = OldSetup(root, "installed.txt", new[] { "editor/plugins/modmee_core/another.bin=what is this" });
            Says(Refused(() => new Transaction(package, root).Undo(dir), "a foreign file"), new[] { "Backup belongs to another package." });
        });
    }

    static int Main(string[] args)
    {
        work = Path.Combine(Path.GetFullPath(args.Length > 0 ? args[0] : "."), "leftout-" + Guid.NewGuid().ToString("N").Substring(0, 6));
        Directory.CreateDirectory(work);
        var list = Rules.GetMethod("Of", Hidden).Invoke(null, new object[] { Online });
        ((Dictionary<string, long>)Rules.GetField("Known", Hidden).GetValue(list))[Hash(Old)] = Encoding.UTF8.GetByteCount(Old);
        TheProgram();
        TheUpdate();
        TheCharacterTools();
        Console.WriteLine(wrong == 0 ? "PASS " + ran + " checks of what this version leaves out" : wrong + " of " + ran + " WRONG");
        return wrong == 0 ? 0 : 1;
    }
}
