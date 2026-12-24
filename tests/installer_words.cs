// SPDX-License-Identifier: GPL-3.0-or-later
// Driven by installer_words.py: the real file check of setup on a small package that is damaged in every way.
using System;
using System.IO;
using System.Linq;
using Modmee.Setup;

class InstallerWords
{
    static int wrong;
    static string folder;
    const string Page = "https://github.com/Modmee/modmee-character-editor/issues/116";

    static void Expect(string label, string words, string[] needed, params string[] never)
    {
        var flat = (words ?? "(nothing)").Replace("\r", "").Replace("\n", " ");
        var lost = needed.Where(n => flat.IndexOf(n, StringComparison.OrdinalIgnoreCase) < 0).ToArray();
        var extra = never.Where(n => flat.IndexOf(n, StringComparison.OrdinalIgnoreCase) >= 0).ToArray();
        bool ok = lost.Length == 0 && extra.Length == 0;
        if (!ok) wrong++;
        Console.WriteLine((ok ? "ok     " : "WRONG  ") + label + (ok ? "" : "  | says: " + flat + "  | not said: " +
            String.Join(", ", lost) + "  | should not say: " + String.Join(", ", extra)));
    }

    static string Verify()
    {
        try { new Payload(folder).Verify(); return null; }
        catch (Exception e) { return e.Message; }
    }

    // The check before the window opens. The two programs that a scanner may take away may be missing there: setup goes on without
    static string Start()
    {
        var step = typeof(Payload).GetMethod("Verify", new[] { typeof(bool) });
        if (step == null) return "this setup has only the strict check";
        try { step.Invoke(new Payload(folder), new object[] { true }); return null; }
        catch (System.Reflection.TargetInvocationException e) { return e.InnerException.Message; }
    }

    static string At(string key) { return Path.Combine(folder, key.Replace('/', Path.DirectorySeparatorChar)); }

    // What Windows answers cannot be made here, so it is handed to the function that finds the words
    static string Blocked(int error, string text, string dest = null)
    {
        var words = typeof(Payload).Assembly.GetType("Modmee.Setup.PackageFault");
        if (words == null) return null;
        return (string)words.GetMethod("Blocked").Invoke(null, new object[] {
            Helper, new IOException(text, unchecked((int)0x80070000) | error), dest });
    }

    const string Helper = "editor/plugins/modmee_core/modmee_garment.exe", Online = "editor/plugins/modmee_core/modmee_online.exe";

    static int Main(string[] args)
    {
        folder = args[0];
        var kept = Directory.GetFiles(folder, "*", SearchOption.AllDirectories).ToDictionary(f => f, f => File.ReadAllBytes(f));
        Action restore = () => {
            foreach (var f in kept) { Directory.CreateDirectory(Path.GetDirectoryName(f.Key)); File.WriteAllBytes(f.Key, f.Value); }
        };
        var scanner = new[] { "modmee_garment.exe", @"payload\editor\plugins\modmee_core", "virus scanner", "leave your scanner on", Page };
        var turnOff = new[] { "turn off", "disable", "switch off", "incomplete or changed", "exclusion", "exception" };

        Expect("a whole package is taken", Verify() ?? "taken", new[] { "taken" });

        File.Delete(At(Helper));
        Expect("a scanner took one file away", Verify(), scanner.Concat(new[] {
            "One file of this package is missing", "extract the whole ZIP again", "Nothing was changed in your game" }).ToArray(), turnOff);
        Expect("the window opens without it", Start() ?? "taken", new[] { "taken" });
        File.Delete(At(Online));
        Expect("and without both programs", Start() ?? "taken", new[] { "taken" });
        File.WriteAllBytes(At(Online), kept[At(Online)]);
        File.Delete(At("editor/plugins/modmee.asi"));
        foreach (var said in new[] { Verify(), Start() })
            Expect("two files are missing: both are named", said, new[] { "2 files of this package are missing",
                "modmee_garment.exe", "modmee.asi", Page }, turnOff);
        restore();

        foreach (var f in kept.Keys) File.Delete(f);
        foreach (var said in new[] { Verify(), Start() })
            Expect("started inside the ZIP: nothing is there", said, new[] { "Extract All", "start Install Modmee.exe there" },
                "scanner", "missing");
        restore();

        foreach (var key in new[] { Helper, Online })
        {
            File.WriteAllText(At(key), "of another version");
            Expect("a program of another version stops setup too", Start(), new[] { Path.GetFileName(key), "two versions", "Download the ZIP again" }, "scanner", "missing");
        }
        restore();

        File.WriteAllText(At("editor/plugins/modmee.asi"), "of another version");
        Expect("another version's file", Verify(), new[] { "modmee.asi", "two versions", "Download the ZIP again" }, "scanner", "missing");
        File.Delete(At(Helper));
        Expect("one is missing, another is changed: the missing one is named", Verify(), scanner, turnOff);
        restore();

        // held by another program: a real refusal, here as on Windows
        using (new FileStream(At(Helper), FileMode.Open, FileAccess.Read, FileShare.None))
            foreach (var said in new[] { Verify(), Start() })
                Expect("a file is still being scanned", said, new[] { "Another program has this file open", "modmee_garment.exe",
                    "Wait a minute", "Nothing was changed in your game" }, turnOff);
        Expect("and afterwards it is taken", Verify() ?? "taken", new[] { "taken" });

        Expect("Windows names a virus", Blocked(225, "Operation did not complete successfully because the file contains a virus."),
            scanner.Concat(new[] { "Your virus scanner blocks this file", "Windows says: Operation did not complete" }).ToArray(), turnOff);
        Expect("the scanner deleted it while it was read", Blocked(226, "This file contains a virus and cannot be opened."),
            scanner.Concat(new[] { "Your virus scanner blocks this file" }).ToArray(), turnOff);
        Expect("access denied", Blocked(5, "Access to the path is denied."),
            scanner.Concat(new[] { "Windows does not let setup use this file", "Most often a virus scanner does this" }).ToArray(), turnOff);

        Expect("a file already in the game's folder is named there", Blocked(225, "The file contains a virus.",
            Path.Combine("game", "plugins", "modmee_garment.exe")), new[] { "modmee_garment.exe (in " + Path.Combine("game", "plugins") + ")", Page },
            "payload");
        Expect("a full disk is not blamed on a scanner", Blocked(112, "There is not enough space on the disk."),
            new[] { "modmee_garment.exe", "Windows says: There is not enough space on the disk." }, turnOff.Concat(new[] { "scanner", Page }).ToArray());

        Console.WriteLine(wrong == 0 ? "ALL OK" : wrong + " WRONG");
        return wrong == 0 ? 0 : 1;
    }
}
