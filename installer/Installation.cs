// SPDX-License-Identifier: GPL-3.0-or-later
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Web.Script.Serialization;

namespace Modmee.Setup
{
    public sealed class Installation
    {
        // The package brings no VISE. Setup leaves the one in the game as it is and says where the newest one is.
        const string Newest = "The newest one is at github.com/letilav0/VISE/releases.";
        public readonly string Root, Kind, VersionText, LmbRoot;
        public readonly bool IsLmb, HasSlots;
        public readonly int SlotCount;
        public readonly string Note;
        static readonly StringComparer Paths = StringComparer.OrdinalIgnoreCase;

        public override string ToString() { return Kind + "    " + Root; }

        static string Value(Dictionary<string, object> data, string field)
        {
            object value;
            return data.TryGetValue(field, out value) ? value as string : null;
        }

        public Installation(string folder)
        {
            Root = Path.GetFullPath(folder).TrimEnd('\\');
            if (Root.Length < 3 || !Directory.Exists(Root))
                throw new IOException("Select a VISE installation folder.");
            Files.NoLinks(Root);
            string core = Files.At(Root, "vise_core.dll");
            string plugins = Files.At(Root, "plugins");
            string json = Files.At(Root, "vise-bundle.json");
            if (!File.Exists(core) || !Directory.Exists(plugins) ||
                !(File.Exists(json) || File.Exists(Files.At(Root, "plugins/vise-menu.asi"))))
                throw new IOException("VISE was not found. Select the folder containing vise_core.dll and plugins.");
            var parent = Directory.GetParent(Root);
            string outer = parent.FullName;
            bool lmbTree = Paths.Equals(Path.GetFileName(Root), "vise") && Paths.Equals(parent.Name, "bin");
            bool direct = Paths.Equals(Path.GetFileName(Root), "bin");
            string home = lmbTree && parent.Parent != null ? parent.Parent.FullName : direct ? outer : null;
            bool vodka = File.Exists(Path.Combine(Root, "vodka.exe")) ||
                (home != null && File.Exists(Path.Combine(home, "vodka.exe")));
            bool desktop = home != null && File.Exists(Path.Combine(home, "larp-launcher.exe"));
            bool scripts = home != null && File.Exists(Path.Combine(home, "launcher.cmd"));
            bool runner = home != null && File.Exists(Path.Combine(home, "bin", "larp.exe"));
            bool classic = lmbTree && File.Exists(Files.At(outer, "mods/vise_loader.dll"));
            if (lmbTree && !classic && (scripts || desktop))
                throw new IOException(@"LMB is missing bin\mods\vise_loader.dll. Restore the LMB loader first.");
            // VISE can also sit beside the runtime. A loader or version number
            // alone is not enough to authorize writes above the VISE folder.
            bool scriptPair = scripts && runner && File.Exists(Path.Combine(home,"bin","launcher.ps1")) &&
                File.Exists(Path.Combine(home,"bin","launch.ps1"));
            IsLmb = classic || (direct && (desktop || scriptPair) && runner && !vodka);
            if (IsLmb && !vodka && runner && (desktop || scriptPair))
            {
                Files.At(home,"bin/larp.exe");
                if (desktop) Files.At(home,"larp-launcher.exe");
                if (scriptPair)
                {
                    Files.At(home,"launcher.cmd");
                    Files.At(home,"bin/launch.ps1");
                    Files.At(home,"bin/launcher.ps1");
                }
                LmbRoot = home;
            }
            Kind = IsLmb ? "LMB" : vodka ? "Vodka" : "VISE";
            SlotCount = Directory.GetFiles(plugins, "modmee_character_*.asi").Length;
            HasSlots = SlotCount != 0;
            VersionText = "unknown";
            Note = "The version of this VISE is unknown. Setup does not change it. " + Newest;
            if (!File.Exists(json)) return;
            if (new FileInfo(json).Length > 65536)
                throw new InvalidDataException("Unexpected VISE manifest size.");
            var data = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(File.ReadAllText(json));
            if (data == null || Value(data, "platform") != "windows-x64" ||
                Value(data, "core_library") != "vise_core.dll")
                throw new InvalidDataException("Expected a Windows x64 VISE installation.");
            Version current;
            if (!Version.TryParse(Value(data, "version"), out current)) return;
            VersionText = current.ToString();
            if (current >= new Version("0.8.0"))
                Note = "This VISE is new enough for Modmee. Setup does not change it.";
            else if (Value(data, "target_build") != "1.0.2.1" || Value(data,"schema") != "vise.bundle_manifest.v1")
                Note = "VISE " + VersionText + " is made for another game build or has another layout. Setup does not change it. " + Newest;
            else
                Note = "VISE " + VersionText + " is an older version, and setup does not change it. " + (current < new Version("0.5.2")
                    ? "Custom characters need a newer one with hook support. " : "Modmee checks features at runtime. ") + Newest;
        }

        // Only inspect the chosen folder and known layouts. Never crawl drives.
        public static List<Installation> Find(string folder, out string error)
        {
            var result = new List<Installation>();
            error = null;
            var start = new DirectoryInfo(folder);
            if (!start.Exists) { error = "Folder not found."; return result; }
            if (Paths.Equals(start.Name, "plugins") && start.Parent != null) start = start.Parent;
            var seen = new HashSet<string>(Paths);
            var prefixes = new [] { "", "vodka", "lmb", "larp", "larp-more-better" };
            foreach (var prefix in prefixes)
            foreach (var suffix in new [] { "", "bin", "bin/vise", "vise" })
            {
                var path = Path.GetFullPath(Path.Combine(start.FullName, prefix, suffix));
                if (!seen.Add(path) || !File.Exists(Path.Combine(path, "vise_core.dll"))) continue;
                try { result.Add(new Installation(path)); }
                catch (Exception e) { error = e.Message; }
            }
            // #87: a chosen folder without VISE in any known place left the window unchanged, as if the pick was ignored.
            if (result.Count == 0 && error == null)
                error = "No VISE found in the chosen folder. Select the folder that contains vise_core.dll and plugins.";
            return result;
        }

        public static List<Installation> Nearby(string folder)
        {
            var start = new DirectoryInfo(folder);
            var found = new List<Installation>();
            string ignored;
            // Do not guess between two adjacent game copies.
            foreach (var baseDir in new [] {start, start.Parent})
            {
                if (baseDir == null || baseDir.Parent == null) continue;
                foreach (var target in Find(baseDir.FullName, out ignored))
                    if (!found.Any(x => Paths.Equals(target.Root, x.Root))) found.Add(target);
            }
            return found;
        }
    }

    public static class Files
    {
        public static void NoLinks(string path)
        {
            while (!String.IsNullOrEmpty(path))
            {
                try
                {
                    if ((File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
                        throw new IOException("Choose a real folder without links or junctions. Check " + path);
                }
                catch (FileNotFoundException) { }
                catch (DirectoryNotFoundException) { }
                path = Path.GetDirectoryName(path);
            }
        }

        public static string At(string root, string name)
        {
            string path = Path.GetFullPath(Path.Combine(root, name));
            if (!path.StartsWith(root.TrimEnd('\\') + "\\", StringComparison.OrdinalIgnoreCase))
                throw new IOException("Invalid path.");
            NoLinks(path);
            return path;
        }

        public static string Hash(string path)
        {
            using (var stream = File.OpenRead(path))
            using (var sha = SHA256.Create())
                return BitConverter.ToString(sha.ComputeHash(stream)).Replace("-", "").ToLowerInvariant();
        }

        public static string State(string path)
        {
            if (Directory.Exists(path)) throw new IOException("A folder occupies " + path);
            return File.Exists(path) ? Hash(path) : "-";
        }
    }

    // F5 starts programs of its own: the converter, and up to 0.42.4 a second one that searched and downloaded in F5 > Models.
    // 0.42.5 came without it, and since 0.42.6 the editor does that itself. What is left of it, the sign-in window of Sketchfab,
    // is not in the package either (Payload.Has), and setup takes the one of 0.42.4 out of the game.
    // Several virus scanners call the converter of the versions up to 0.42.3 a virus, and one player's scanner named both programs
    // of 0.42.4 (#116, #131, #132). The game and the rest of Modmee run without them, and F5 says it when one is not there. So a
    // scanner that takes one away or blocks it, in the package, in the game or in a backup, stops nothing else: setup goes on and
    // says what is missing then. For every other file it stops, as before.
    // Setup keeps no copy of an old one either. Up to 0.42.4 it copied every file it replaced into Modmee-backups, and a scanner
    // found that program there again, freshly written.
    public sealed class Helper
    {
        internal readonly string Key, Name, Title, Cannot, Before; // Cannot: what this version cannot do without it. Before: the same for the versions up to 0.42.5
        // SHA-256 and size of the old ones in the public packages. The one of the version before this one is always the last
        // entry of both lists (tests/installer_backup.py looks at it), also when no scanner minds it: nobody needs its copy.
        // One program in two versions is one entry with both behind it. A package may have that very file itself (0.42.8 to 0.43.1 have
        // the converter of 0.42.7). Then being on the list changes nothing for it:
        // setup replaces only what differs from the package (Twice in tests/installer_backup.cs).
        internal readonly Dictionary<string, long> Known;

        Helper(string name, string title, string cannot, string before, Dictionary<string, long> known)
        {
            Key = "editor/plugins/modmee_core/" + name;
            Name = name; Title = "the old " + title + " (" + name + ")"; Cannot = cannot; Before = before; Known = known;
        }

        internal static readonly Helper Converter = new Helper("modmee_garment.exe", "converter", "import clothes or models", "import clothes or models", new Dictionary<string, long>
        {
            { "7ff2e56c51e595d51d55cff20d84d3b6457c86d21d97e8bb7a73e6e3718d5fa1", 975360 }, // 0.40.0
            { "f2edb9c433fb661e8decf3768a7da2a45e65089d103686a87ea31b2091a1b362", 975360 }, // 0.40.1
            { "69a5cf70ea2733c5b61ee535cd567f01eaa6e8d622d140ab68b9f9a5287213d7", 1298944 }, // 0.41.0
            { "1c8dde81b417f2949323ea462c94c5b4c4554f8cfcec2f43f03bd52264575c72", 1334272 }, // 0.41.1
            { "5d1a2a4f57406176c4f505318797398730064a064313f30d76da061769c7423a", 1336320 }, // 0.41.2
            { "2607bf61aa33849cfc3dde7bc9aaeda4a9138f2fba42f1245785ef225a70760c", 1605632 }, // 0.42.0
            { "8ca4b4e22f6c939746912bb191f42904d0c34fc1120b474acd63da4945685ba7", 2061312 }, // 0.42.1
            { "2b9eafc7c0f9801cc8ae998a3e3b99a40bf69326a81a7b565419e4cb12e7a462", 2098176 }, // 0.42.2
            { "4cde9f299e006a53ee65001a5036e0f935dedf30738ef8da4d89897b0dd9a80a", 2098176 }, // 0.42.3
            { "b01b6222c44e5007588dee3fa49cda793cf76d90faf6f7f188e1bbbf51a49d51", 1867264 }, // 0.42.4
            { "c728e12a182b18a603cf3910d134c10e75b12fa70203e1228c8148244fc886b9", 1868800 }, // 0.42.5
            { "b0bfcd07a06245aba87e1c615023ca57cf34a1ab97b5bc4a2fd072dc7efadacb", 1946112 }, // 0.42.6
            { "ab9902915de700d88d2c2eba7092b532b719abe42b675798460482af32845004", 2000896 }, // 0.42.7, 0.42.8, 0.42.9, 0.43.0
        });
        internal static readonly Helper Online = new Helper("modmee_online.exe", "download program", "open the sign-in window of F5 > Models", "search, sign in or download in F5 > Models", new Dictionary<string, long>
        {
            { "31ec2184ac9e0bb65249ce79ede053bde2a9b1dce2561071d05483d79d54e7eb", 775680 }, // 0.42.4
        });
        // In the order in which setup puts them in place, after all other files
        internal static readonly Helper[] All = { Online, Converter };
        internal static Helper Of(string key) { return All.FirstOrDefault(h => h.Key == key); }
        internal static int Turn(string key) { return Array.FindIndex(All, h => h.Key == key); }

        // Stands in the journal for a helper that Windows did not let setup read. It has the form of a hash.
        internal static readonly string Unread = new string('0', 64);
        // Stands there as the new content of a helper that this version does not have. No file has this hash.
        internal static readonly string None = new string('f', 64);
        // Called before setup touches a helper or a copy of one. The tests answer here in the place of a scanner.
        internal static Action<string> Ask = delegate { };

        // false: the file is gone, or Windows does not let setup have it. 225 and 226 name a virus. 5 is a plain refusal, and some
        // scanners answer with that. 1175, 1176 and 1177 come only from File.Replace (Swap). 1175: Windows could not take the old
        // file away, and both files are still where they were. 1176 and 1177: it took the old one away and could not put the new
        // one in its place. Everything else is thrown, a file in use (32, 33) too.
        internal static bool Try(string path, Action step)
        {
            try { Ask(path); step(); return true; }
            catch (FileNotFoundException) { return false; }
            catch (UnauthorizedAccessException) { return false; }
            catch (IOException e)
            {
                int code = e.HResult & 0xFFFF;
                if (code != 225 && code != 226 && code != 5 && (code < 1175 || code > 1177)) throw;
                return false;
            }
        }

        // Puts one of the two in the place of another in one step. false: see Try. After 1177 the replaced file is still in the
        // folder, under a name that Windows made up. It goes, as it does when all goes well: only a file that was not there before
        // and has the content of the replaced one (state). When that does not work, nothing else has to wait for it.
        internal static bool Swap(string fresh, string dest, string state)
        {
            var before = Beside(dest);
            if (Try(dest, () => File.Replace(fresh, dest, null))) return true;
            if (before != null)
                foreach (string path in (Beside(dest) ?? before).Except(before, StringComparer.OrdinalIgnoreCase))
                {
                    try { Ask(path); if (Files.State(path) == state) File.Delete(path); }
                    catch (IOException) { }
                    catch (UnauthorizedAccessException) { }
                }
            return false;
        }

        static string[] Beside(string path)
        {
            try { return Directory.GetFiles(Path.GetDirectoryName(path)); }
            catch (IOException) { return null; }
            catch (UnauthorizedAccessException) { return null; }
        }

        // Like Files.State, and Unread for a file that is there and blocked
        internal static string State(string path)
        {
            string found = null;
            if (Try(path, () => found = Files.State(path))) return found;
            return File.Exists(path) ? Unread : "-";
        }

        // Is it an old one that setup knows? And is this one replaced without a copy in the backup?
        internal bool Knows(string state) { return Known.ContainsKey(state); }
        internal bool Dropped(string state) { return state == Unread || Knows(state); }

        // Words for one of them or for both
        internal static string Names(IEnumerable<Helper> list) { return String.Join(" and ", list.Select(h => h.Name)); }
        internal static string Titles(IEnumerable<Helper> list) { return String.Join(" and ", list.Select(h => h.Title)); }
        internal static string Cannots(IEnumerable<Helper> list) { return String.Join(", and cannot ", list.Select(h => h.Cannot)); }
        internal static string Befores(IEnumerable<Helper> list) { return String.Join(", and cannot ", list.Select(h => h.Before)); }
    }

    // What is wrong with the files of the package, in plain words (#116, #132). Up to 0.42.4 every case read
    // "Package incomplete or changed", also when a virus scanner had taken a file away or did not let it be read.
    public sealed class PackageFault
    {
        public const string Page = "https://github.com/Modmee/modmee-character-editor/issues/116";
        const string Unchanged = "\n\nNothing was changed in your game.",
            Report = "Please leave your scanner on. Its history says what it calls the file. Write us that name:\n" + Page +
                "\n(Ctrl+C copies this message.)";
        readonly List<string> missing = new List<string>(), changed = new List<string>();
        string refused;
        Exception answer;

        public void Missing(string key) { missing.Add(key); }
        public void Changed(string key) { changed.Add(key); }
        public void Refused(string key, Exception reason) { if (refused == null) { refused = key; answer = reason; } }

        static string Name(string key)
        {
            int cut = key.LastIndexOf('/');
            return key.Substring(cut + 1) + "\n(in payload\\" + key.Substring(0, cut).Replace('/', '\\') + ")";
        }

        static string List(List<string> keys)
        {
            return String.Join("\n", keys.Take(3).Select(Name)) + (keys.Count > 3 ? "\nand " + (keys.Count - 3) + " more" : "");
        }

        // Windows does not let a file of the package be read, copied or put in place (then dest says where). The low
        // half of the result is the Windows error: 225 and 226 name a virus, 5 is a refusal, 32 and 33 a file in use.
        public static string Blocked(string key, Exception reason, string dest)
        {
            int code = reason.HResult & 0xFFFF;
            string file = (dest == null ? Name(key) : Path.GetFileName(dest) + "\n(in " + Path.GetDirectoryName(dest) + ")") +
                "\n\nWindows says: " + reason.Message.Trim();
            if (code == 225 || code == 226)
                return "Your virus scanner blocks this file:\n\n" + file + "\n\n" + Report;
            if (code == 32 || code == 33)
                return "Another program has this file open:\n\n" + file +
                    "\n\nOften that is a virus scanner that is still looking at a new file. Wait a minute, then try again.";
            if (code == 5)
                return "Windows does not let setup use this file:\n\n" + file + "\n\nMost often a virus scanner does this. " + Report;
            // a full disk, a path that is too long: what Windows says is the reason
            return "Setup could not use this file:\n\n" + file;
        }

        // null: every file is there and is the right one
        public string Words(int total)
        {
            if (refused != null) return Blocked(refused, answer, null) + Unchanged;
            if (missing.Count == total)
                return "The files that belong to setup are not here.\n\n" +
                    "Windows shows a ZIP like a folder, but a program started from there does not find its files. " +
                    "Right-click the ZIP, choose Extract All, open the new folder and start Install Modmee.exe there." + Unchanged;
            if (missing.Count > 0)
                return (missing.Count == 1 ? "One file of this package is missing:\n\n" :
                        missing.Count + " files of this package are missing:\n\n") + List(missing) +
                    "\n\nMost often a virus scanner took it away right after unpacking. " + Report +
                    "\n\nDoes its history not name it? Then extract the whole ZIP again, into a new, empty folder." + Unchanged;
            if (changed.Count > 0)
                return (changed.Count == 1 ? "One file is not the one that belongs to this package:\n\n" :
                        changed.Count + " files are not the ones that belong to this package:\n\n") + List(changed) +
                    "\n\nThe download is damaged, or files of two versions lie in one folder. " +
                    "Download the ZIP again and extract it into a new, empty folder." + Unchanged;
            return null;
        }
    }

    // The compiled resource lists every allowed destination and digest.
    // External files, including any JSON journal, cannot add destinations.
    public sealed class Payload
    {
        public readonly string Root;
        internal readonly Dictionary<string, string> Expected = new Dictionary<string, string>();
        public Payload(string folder)
        {
            Root = Path.GetFullPath(folder).TrimEnd('\\');
            using (var stream = typeof(Payload).Assembly.GetManifestResourceStream("files"))
            using (var reader = new StreamReader(stream))
            {
                string line;
                while ((line = reader.ReadLine()) != null)
                {
                    string key = line.Substring(66);
                    if (!key.StartsWith("editor/")) throw new InvalidDataException("Unknown payload.");
                    Expected.Add(key, line.Substring(0,64));
                }
            }
        }

        // VISE 0.8.0, which setup offered as an update up to 0.42.4. This package has none of these files and installs none.
        // "Undo last install" and "Recover" need the list to take back what an older setup put in place.
        static readonly Dictionary<string, string> OldRuntime = new Dictionary<string, string>
        {
            { "runtime/ViceHook.dll", "9a56c60fe01df787cb75cd68497ae23b1b31f69ba86c021b03f5092748bacc50" },
            { "runtime/licenses/Luau.txt", "c7c6f287cc2594eec205aac1a5561d2a9d12c375483aff6b32f379da99544f84" },
            { "runtime/licenses/VISE.txt", "f2abfc0f7f7168ffc35149304d20099c85cbe78c48bd64dd51b91775611e0c15" },
            { "runtime/licenses/vicehook.txt", "1ba47b69dcb204cbc3471b184aedb20ef7c903fa9dae8d0b449a8246bd106868" },
            { "runtime/plugins/vise-luau.asi", "6607aee7db670825b49363a04a9bb8a00c2858a844f25c6e91d1f2d6544dcaed" },
            { "runtime/plugins/vise-menu.asi", "3ce2e8b6577160dfaca73da21cdda606d434beefdd5f8b1ca280bf91f5dcb0a8" },
            { "runtime/plugins/vise-mnk.asi", "6d7583fd1a0a08c03e0daec527ce0602c2efa8e8c0f5bf5330abe7d695f384fa" },
            { "runtime/plugins/vise-vfs.asi", "55e9961450505f916e128784d9560af049788755eebcccbaed1de0c4409eadf7" },
            { "runtime/profiles/1.0.2.1.json", "4716aff968e8541f5920d983673c901961a6a1db96353110e928ff70d6bdfa22" },
            { "runtime/profiles/natives.1.0.2.1.json", "2ae5631f14f1c71ba3309ec6371226841128af288c10c6068c3819b2e24e15fd" },
            { "runtime/vise-bundle.json", "c24deaab54b522e05110d335b4261bee41f321dca6b0b721516fce0151b4201e" },
            { "runtime/vise_core.dll", "422a5fc3c852a1b271ede894f50059dee176d9a27e4011a2076d772f9ff51820" },
        };

        // Is this helper a part of this version? One that is not is never taken from the folder of the package either: it can only
        // lie there from another version that was unpacked to the same place.
        internal bool Has(Helper helper) { return Expected.ContainsKey(helper.Key); }

        // Files of the editor that older versions brought and this one does not. In the game they stay as they are. What an older version
        // did with them is undone by its own setup.
        static readonly string[] Former = { "editor/plugins/modmee_core/character.bin" };

        // What a journal names as the new content of a file
        internal string Next(string key)
        {
            string next;
            if (Expected.TryGetValue(key, out next) || OldRuntime.TryGetValue(key, out next)) return next;
            if (Helper.Of(key) == null && !Former.Contains(key)) throw new IOException("Backup belongs to another package.");
            return Helper.None;
        }

        public int Verify() { return Verify(false); }

        // without: a helper that is not there, or that Windows does not let setup read, is no fault. Everything else is one.
        public int Verify(bool without)
        {
            var fault = new PackageFault();
            bool stop = false;
            foreach (var key in Expected.Keys)
            {
                string path = Files.At(Root, key);
                bool helper = without && Helper.Of(key) != null;
                try
                {
                    string state = helper ? Helper.State(path) : Files.State(path);
                    if (state == Expected[key] || helper && state == Helper.Unread) continue;
                    if (state == "-") fault.Missing(key); else fault.Changed(key);
                    if (!helper || state != "-") stop = true;
                }
                catch (UnauthorizedAccessException e) { fault.Refused(key, e); stop = true; }
                catch (IOException e) { fault.Refused(key, e); stop = true; }
            }
            if (stop) throw new IOException(fault.Words(Expected.Count));
            return Expected.Count;
        }

        // null: the package has this helper. Otherwise "-" for not there and Unread for blocked. One that another program has
        // open is there: whoever uses it says that.
        internal string Lack(Helper helper)
        {
            if (!Has(helper)) return "-";
            try
            {
                string state = Helper.State(Files.At(Root, helper.Key));
                return state == "-" || state == Helper.Unread ? state : null;
            }
            catch (IOException) { return null; }
        }

        // Does an installation change this helper in the game? Without a new one, only an old one that setup knows goes: it does
        // not fit the new version. One that setup does not know stays, and so does a blocked one.
        internal bool Changes(Helper helper, string state)
        {
            return state != Next(helper.Key) && (Lack(helper) == null || helper.Knows(state));
        }

        // One step with a file of the package. When Windows refuses it, the message names the file.
        internal static void Use(string key, string dest, Action step)
        {
            try { step(); }
            catch (UnauthorizedAccessException e) { throw new IOException(PackageFault.Blocked(key, e, dest), e); }
            catch (IOException e) { throw new IOException(PackageFault.Blocked(key, e, dest), e); }
        }

        internal static string Relative(string key) { return key.Substring(key.IndexOf('/') + 1); }

        public List<string> Select(Installation target)
        {
            if (target.Root.StartsWith(Root + "\\", StringComparison.OrdinalIgnoreCase))
                throw new IOException("Select the game or VISE installation outside the package.");
            var result = new List<string>();
            foreach (string key in Expected.Keys.Union(Helper.All.Select(h=>h.Key)).OrderBy(x=>x,StringComparer.Ordinal))
            {
                string path = Files.At(target.Root, Relative(key));
                var helper = Helper.Of(key);
                if (helper != null ? Changes(helper, Helper.State(path)) : Files.State(path) != Expected[key]) result.Add(key);
            }
            return result;
        }
    }
}
