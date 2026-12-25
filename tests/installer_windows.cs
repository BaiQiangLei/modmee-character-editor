// SPDX-License-Identifier: GPL-3.0-or-later
// Run in a disposable working directory. No installed game is required or launched.
using System;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Security.AccessControl;
using System.Windows.Forms;
using Modmee.Setup;

class InstallerTests
{
    static int checks;
    static string fixtures, work;
    static Payload files;
    static string[] ours;    // the files of the package as they lie in the game: plugins\modmee.asi

    static void Expect(bool ok, string label)
    {
        if (!ok) throw new Exception(label);
        checks++;
    }

    static void Reject(Action operation, string label)
    {
        try { operation(); }
        catch (IOException) { checks++; return; }
        throw new Exception("Allowed " + label);
    }

    static string Copy(string id, string source)
    {
        string dest = Path.Combine(work,id);
        Directory.CreateDirectory(dest);
        foreach(var f in Directory.GetFiles(source,"*",SearchOption.AllDirectories))
        {
            var target=Path.Combine(dest,f.Substring(source.Length+1));
            Directory.CreateDirectory(Path.GetDirectoryName(target));
            File.Copy(f,target);
        }
        return dest;
    }

    static string Fresh(string name, string layout)
    {
        return Copy(name,Path.Combine(fixtures,layout));
    }

    static string[] Snapshot(string root)
    {
        return Directory.GetFiles(root,"*",SearchOption.AllDirectories)
            .Where(f=>!f.Contains(@"\Modmee-backups\"))
            .OrderBy(f=>f,StringComparer.Ordinal).Select(f=>Files.Hash(f)+" "+f).ToArray();
    }

    static void Preview(string folder)
    {
        using(var form=new Window(files,folder))
        using(var bitmap=new Bitmap(form.Width,form.Height))
        {
            Expect(form.Controls.OfType<Button>().Any(b=>b.Enabled && b.Text=="Install Modmee"),"install button");
            Expect(!form.Controls.OfType<CheckBox>().Any(),"an offer to change VISE");
            Expect(form.Controls.OfType<TextBox>().Single().Text==Path.Combine(folder,@"bin\vise"),"destination text");
            var handle=form.Handle;
            foreach(Control control in form.Controls) handle=control.Handle;
            form.PerformLayout();
            form.DrawToBitmap(bitmap,new Rectangle(Point.Empty,form.Size));
            bitmap.Save(Path.Combine(work,"preview.png"),System.Drawing.Imaging.ImageFormat.Png);
            var button=Enumerable.Range(0,bitmap.Width/5).SelectMany(x=>Enumerable.Range(0,bitmap.Height/5)
                .Select(y=>bitmap.GetPixel(x*5,y*5))).Count(pixel=>pixel.G>220 && pixel.R<140);
            Expect(handle!=IntPtr.Zero && button>120,"installer did not paint");
        }
    }

    // The files of the editor are the only ones that an installation may touch: VISE, its settings, input files, launchers and
    // everything else that lies there stay as they are
    static bool Ours(string shot)
    {
        return ours.Any(name=>shot.EndsWith("\\"+name));
    }

    static void Exercise(string location,string label,string version)
    {
        string error;
        var target=Installation.Find(location,out error).Single();
        string dir=target.Root;
        Expect(target.Kind==label && target.VersionText==version, "wrong target: "+target);
        Expect(Installation.Find(Path.Combine(dir,"plugins"),out error).Single().Root==dir,"plugins picker");
        var p=Path.Combine(dir,"plugins");
        foreach (string file in new[]{"modmee.ini","modmee_character_2.asi","modmee.asi","profile.txt","modmee_people.txt"})
            File.WriteAllText(Path.Combine(p,file),"existing");
        var original=Snapshot(location);
        var tx=new Transaction(files,dir);
        string first=tx.Install();
        Expect(first!=null && tx.Last()==first,"backup");
        Expect(files.Select(target).Count==0,"editor files");
        Expect(tx.Install()==null && tx.Last()==first,"reinstall");
        var now=Snapshot(location);
        Expect(now.Where(s=>!Ours(s)).SequenceEqual(original.Where(s=>!Ours(s))) && now.Count(Ours)==ours.Length,
            "a file that is not the editor's changed");
        Expect(new Installation(dir).VersionText==version,"another VISE after the installation");
        tx.Undo(first);
        Expect(Snapshot(location).SequenceEqual(original),"restore exact original");
        Console.WriteLine("PASS "+label+" "+version+" editor, repeat, VISE as it was and rollback");
    }

    [STAThread]
    static int Main(string[] args)
    {
        try { Run(args); return 0; }
        catch (Exception e) { Console.Error.WriteLine(e); return 1; }
    }

    static void ShapeChecks()
    {
        string root=Path.Combine(work,"shape test"), src=Path.Combine(work,"preset.json");
        string good=@"{""schema_version"":1,""name"":""Runner"",""gender"":""female"",""morphs"":{""gcweightbelly"":-0.35,""gcmuscleback"":2,""other"":1},""bones"":{""test"":1}}";
        File.WriteAllText(src,good);
        var path=ShapeFiles.Import(root,src);
        Expect(Path.GetDirectoryName(path)==Path.Combine(root,@"plugins\modmee_shapes\female"),"female directory");
        Expect(File.ReadAllBytes(path).SequenceEqual(System.Text.Encoding.UTF8.GetBytes(
            "Modmee shape 1 female\nRunner\ngcmuscleback 1.5\ngcweightbelly -0.35\nend\n")),"normalized shared sliders");
        Expect(ShapeFiles.Import(root,src)==path,"deduplicate");
        File.WriteAllText(path,"custom");
        Reject(()=>ShapeFiles.Import(root,src),"overwrite edited shape");
        Expect(File.ReadAllText(path)=="custom","preserve edited shape");
        File.WriteAllText(src,good.Replace("female","male").Replace("gcmuscleback","gcbreasts"));
        string male=ShapeFiles.Import(root,src);
        Expect(File.ReadAllText(male)=="Modmee shape 1 male\nRunner\ngcweightbelly -0.35\nend\n","male controls");
        foreach (var bad in new [] {good.Replace(":1,",":2,"),good.Replace("female","../parent"),
            good.Replace("Runner",@"Line\nBreak"),good.Replace("-0.35","true"),good.Replace("-0.35","\"1\""),
            good.Replace("gcmuscleback","other1").Replace("gcweightbelly","other2"),"{",new string(' ',65537)}) {
            File.WriteAllText(src,bad);
            Reject(()=>ShapeFiles.Import(root,src),"invalid shape");
        }
        Expect(Directory.GetFiles(root,"*",SearchOption.AllDirectories).Length==2,"no partial imports");
        string rich=good.Replace(@"""bones"":{""test"":1}",
            @"""normal_tier"":""ripped"",""bones"":{""waist_bone_scale"":0.23,""butt_bone_scale"":1.1,""thigh_bone_scale"":2,""calf_bone_scale"":1.04,""breast_bone_scale"":1.03},""details"":{""stretchmarks"":0.4,""cellulite"":0.6,""tanlines"":0.7}");
        File.WriteAllText(src,rich);
        var full=File.ReadAllText(ShapeFiles.Import(root,src));
        Expect(full.Contains("@10 6\n@0 75\n@1 110\n@2 110\n@3 135\n@4 135\n@5 104\n@6 104\n@7 103\n@8 103\n"),"tier, all bone pairs and clamps");
        Expect(full.Contains("@11 40\n@12 60\n@13 70\nend\n"),"skin details");
        File.WriteAllText(src,rich.Replace("female","male"));
        var jason=File.ReadAllText(ShapeFiles.Import(root,src));
        Expect(jason.Contains("@10 4\n") && !jason.Contains("@7 ") && !jason.Contains("@8 "),"Jason definition and bone limits");
        File.WriteAllText(src,rich.Replace("0.23","true"));
        Reject(()=>ShapeFiles.Import(root,src),"invalid bone type");
        File.WriteAllText(src,rich.Replace("0.6","false"));
        Reject(()=>ShapeFiles.Import(root,src),"invalid detail type");
        File.WriteAllText(src,rich.Replace("0.7","2"));
        Expect(File.ReadAllText(ShapeFiles.Import(root,src)).Contains("@13 100\n"),"bounded detail");
        File.WriteAllText(src,rich.Replace(@"""tanlines"":0.7",@"""tanlines"":0.7,""tanlines_style"":""off"""));
        Expect(File.ReadAllText(ShapeFiles.Import(root,src)).Contains("@13 0\n"),"disabled tan style");
        Console.WriteLine("PASS shape schema, gender, deduplication, partial data, limits, malformed input and existing files");
    }

    const System.Reflection.BindingFlags Hidden=System.Reflection.BindingFlags.Static|System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic;

    // The grey text of the window. It has to fit above the buttons, whatever it says.
    static string Grey(Payload package,string root)
    {
        using(var form=new Window(package,root))
        {
            var note=(Label)typeof(Window).GetField("note",Hidden).GetValue(form);
            int height=TextRenderer.MeasureText(note.Text,note.Font,new Size(note.ClientSize.Width,0),TextFormatFlags.WordBreak).Height;
            Expect(height<=note.ClientSize.Height && form.Controls.OfType<Button>().All(b=>!b.Bounds.IntersectsWith(note.Bounds)),
                "the text of the window needs "+height+" of "+note.ClientSize.Height+": "+note.Text);
            Expect(form.Controls.OfType<Button>().Any(b=>b.Text=="Install Modmee" && b.Enabled)==(package.Select(new Installation(root)).Count>0),"install button");
            return note.Text;
        }
    }

    // The real package over an old one of the two programs that a scanner may block (#132): a line of text that stands on the
    // list for the time of this test. The second one is not part of this version, so the old one goes and nothing takes its place.
    static void ProgramChecks(string name,int count)
    {
        var rules=typeof(Payload).Assembly.GetType("Modmee.Setup.Helper");
        var known=(System.Collections.Generic.Dictionary<string,long>)rules.GetField("Known",Hidden)
            .GetValue(rules.GetMethod("Of",Hidden).Invoke(null,new object[]{"editor/plugins/modmee_core/"+name}));
        Expect(known.Count==count,"list of old programs: "+name);
        bool part=ours.Contains(@"plugins\modmee_core\"+name);
        Expect(part==(name!="modmee_online.exe"),"is it a part of this version: "+name);
        const string Not="modmee_online.exe is not part of this version", Later="F5 > Models works without it. Downloads there need your own Sketchfab API token.";
        string root=Fresh("old "+name,"stock052"), core=Path.Combine(root,"plugins","modmee_core"), place=Path.Combine(core,name);
        Directory.CreateDirectory(core);
        File.WriteAllText(place,"stands in for an old "+name);
        File.WriteAllText(Path.Combine(core,"modmee_core.dll"),"old core");
        string hash=Files.Hash(place);
        known.Add(hash,new FileInfo(place).Length);
        try
        {
            string older=Path.Combine(root,"Modmee-backups","202612211020301234567-"+new string('a',32));
            Directory.CreateDirectory(older);
            File.Copy(place,Path.Combine(older,"1.bak"));
            File.WriteAllText(Path.Combine(older,"0.bak"),"another file");
            File.WriteAllLines(Path.Combine(older,"installed.txt"),new[]{"editor/plugins/modmee.asi "+Files.Hash(Path.Combine(older,"0.bak"))+" "+hash,
                "editor/plugins/modmee_core/"+name+" "+hash+" "+hash},System.Text.Encoding.UTF8);
            var before=Snapshot(root);
            string first=Grey(files,root);
            Expect(first.Contains("except the old "+name+".") && first.Contains(Not+", so the old one goes.")==!part && first.Contains(Later)==!part,
                "the window before the update: "+first);
            var tx=new Transaction(files,root);
            string dir=tx.Install();
            Expect(files.Select(new Installation(root)).Count==0 && File.Exists(place)==part,"update over an old "+name);
            Expect(File.ReadAllLines(Path.Combine(dir,"installed.txt")).Reverse().Take(2).Any(l=>l.StartsWith("editor/plugins/modmee_core/"+name+" "+hash+" "+(part?"":new string('f',64)))),"the two programs are the last files");
            Expect(!Directory.GetFiles(Path.Combine(root,"Modmee-backups"),"*",SearchOption.AllDirectories).Any(f=>Files.Hash(f)==hash),"a copy of the old "+name);
            Expect(File.Exists(Path.Combine(older,"0.bak")) && File.Exists(Path.Combine(older,"installed.txt")),"another file of an older backup");
            Expect(tx.Note.Contains("was not kept in the backup") && tx.Note.Contains("deleted 1 older copy") &&
                tx.Note.Contains(Not+", so the old one went.")==!part && tx.Note.Contains(Later)==!part,"what setup says after the update: "+tx.Note);
            tx.Undo(dir);
            Expect(Snapshot(root).SequenceEqual(before.Where(s=>!s.EndsWith(place))),"undo without the old "+name);
            Expect(tx.Note.Contains("F5 says that this file is missing"),"what setup says after undo: "+tx.Note);
            string text=Grey(files,root);
            Expect(text.Contains("backed up in Modmee-backups.") && !text.Contains("except the old") && !text.Contains(Not),"the window without an old "+name);
        }
        finally { known.Remove(hash); }
        Console.WriteLine("PASS old "+name+": no copy, older copy deleted, everything else restored");
    }

    // What some scanners answer (error 5), here from Windows itself: a rule that forbids this user something
    static void Forbid(string path,FileSystemRights what,bool yes)
    {
        var no=new FileSystemAccessRule(System.Security.Principal.WindowsIdentity.GetCurrent().User,what,AccessControlType.Deny);
        bool folder=Directory.Exists(path);
        var rules=folder?(FileSystemSecurity)Directory.GetAccessControl(path):File.GetAccessControl(path);
        if(yes) rules.AddAccessRule(no); else rules.RemoveAccessRule(no);
        if(folder) Directory.SetAccessControl(path,(DirectorySecurity)rules); else File.SetAccessControl(path,(FileSecurity)rules);
    }

    // The old program in the game is blocked, and Windows does not let setup delete it either: it stays, all the rest is installed
    static void StuckChecks(string name)
    {
        string root=Fresh("stuck "+name,"stock052"), core=Path.Combine(root,"plugins","modmee_core"), place=Path.Combine(core,name);
        Directory.CreateDirectory(core);
        File.WriteAllText(place,"stands in for an old "+name);
        File.WriteAllText(Path.Combine(core,"modmee_core.dll"),"old core");
        var before=Snapshot(root);
        var tx=new Transaction(files,root);
        Forbid(place,FileSystemRights.ReadData|FileSystemRights.Delete,true);
        Forbid(core,FileSystemRights.DeleteSubdirectoriesAndFiles,true);
        try
        {
            string dir=tx.Install();
            bool part=name!="modmee_online.exe";
            Expect(dir!=null && tx.Note.Contains("Everything else is installed.")==part && tx.Note.Contains(part?"The "+name+" in your game is blocked, and setup left it there.":
                name+" is not part of this version. The one in your game is blocked, and setup left it there."),"what setup says about an old program that it cannot delete: "+tx.Note);
            Expect(files.Select(new Installation(root)).SequenceEqual(part?new[]{"editor/plugins/modmee_core/"+name}:new string[0]),"everything else is installed beside "+name);
            tx.Undo(dir);
        }
        finally
        {
            Forbid(core,FileSystemRights.DeleteSubdirectoriesAndFiles,false);
            Forbid(place,FileSystemRights.ReadData|FileSystemRights.Delete,false);
        }
        Expect(Snapshot(root).SequenceEqual(before),"undo beside an old "+name+" that cannot be deleted");
        Console.WriteLine("PASS old "+name+" that cannot be deleted: it stays, everything else is installed and undone");
    }

    // The longest text of the window: the converter is missing in the package, a modmee_online.exe that setup does not know is in the
    // game, and beside it is an LMB whose settings setup has to change
    static void LmbText()
    {
        string home=Path.Combine(work,"an LMB folder with a long name, as after unpacking a download"), root=Path.Combine(home,"bin","vise");
        Directory.CreateDirectory(Path.Combine(root,"plugins"));
        Directory.CreateDirectory(Path.Combine(home,"bin","mods"));
        foreach(var n in new[]{"larp-launcher.exe","bin/larp.exe","bin/mods/vise_loader.dll","bin/vise/vise_core.dll","bin/vise/plugins/vise-menu.asi"})
            File.WriteAllText(Path.Combine(home,n),"marker");
        File.WriteAllText(Path.Combine(home,"bin","version.json"),"{\"version\":\"0.7.0-hotfix2\",\"config_schema\":1}");
        Directory.CreateDirectory(Path.Combine(root,"plugins","modmee_core"));
        string own=Path.Combine(root,"plugins","modmee_core","modmee_online.exe");
        File.WriteAllText(own,"somebody's own");
        string text=Grey(new Payload(Path.Combine(work,"package modmee_garment.exe")),root);
        Expect(text.Contains("modmee_garment.exe is not in this package.") && text.Contains("Close LMB and the game first.") &&
            text.Contains("Setup does not know the one in your game and leaves it there."),"the window beside LMB: "+text);
        File.Delete(own);
        Expect(Grey(files,root).StartsWith("Close LMB. Setup will back up settings and set "),"the window beside LMB with a complete package");
        Console.WriteLine("PASS the longest text of the window fits, beside LMB too");
    }

    // The real package after a scanner took the converter out of it, or does not let anybody read it
    static void LackChecks(string data,string label,bool blocked,params string[] gone)
    {
        string folder=Copy("package "+label,data), root=Fresh("game "+label,"stock052");
        var lost=gone.Select(n=>Path.Combine(folder,"editor","plugins","modmee_core",n)).ToArray();
        Action<bool> shut=yes=>{ foreach(var f in lost) Forbid(f,FileSystemRights.ReadData,yes); };
        var before=Snapshot(root);
        var package=new Payload(folder);
        if(blocked) shut(true); else foreach(var f in lost) File.Delete(f);
        try
        {
            Reject(()=>package.Verify(),"--verify without "+label);
            Expect(package.Verify(true)==ours.Length,"setup starts without "+label);
            string text=Grey(package,root), names=String.Join(" and ",gone.OrderBy(n=>n,StringComparer.Ordinal));
            Expect(text.Contains(names) && text.Contains(blocked?"does not let setup read":"not in this package") && text.Contains("Everything else gets installed.") &&
                text.Contains("Close the game first."),"the window without "+label+": "+text);
            var tx=new Transaction(package,root);
            string dir=tx.Install();
            Expect(dir!=null && tx.Note.Contains(names) && tx.Note.Contains("Everything else is installed."),"what setup says after it: "+tx.Note);
            Expect(files.Select(new Installation(root)).OrderBy(k=>k,StringComparer.Ordinal).SequenceEqual(
                gone.OrderBy(n=>n,StringComparer.Ordinal).Select(n=>"editor/plugins/modmee_core/"+n)),"everything else is installed without "+label);
            Expect(package.Select(new Installation(root)).Count==0 && Grey(package,root).Contains("Everything else is up to date."),"the window after it");
            var now=Snapshot(root);
            string more=new Transaction(files,root).Install();
            Expect(files.Select(new Installation(root)).Count==0 && File.ReadAllLines(Path.Combine(more,"installed.txt")).Length==gone.Length,"the complete package adds what is missing");
            tx.Undo(more);
            Expect(Snapshot(root).SequenceEqual(now),"undo of the second one");
            tx.Undo(dir);
            Expect(Snapshot(root).SequenceEqual(before) && tx.Note==null,"undo of the first one");
        }
        finally { if(blocked) shut(false); }
        Console.WriteLine("PASS package without "+label+": everything else installed, completed later and undone");
    }

    // Up to 0.42.4 setup could also bring VISE 0.8.0. This one has none of its files, and it still takes such an update back. The files
    // here are lines of text; for the time of this test they stand on the list of what an older setup put in place.
    static void OldUpdate(bool stopped)
    {
        var known=(System.Collections.Generic.Dictionary<string,string>)typeof(Payload).GetField("OldRuntime",Hidden).GetValue(null);
        Expect(known.Count==12 && known.Keys.All(k=>k.StartsWith("runtime/")),"the list of the old VISE update");
        string root=Fresh(stopped?"old update, stopped":"old update","stock052"), dir=Path.Combine(root,"Modmee-backups","202612201020301234567-"+new string('b',32));
        var before=Snapshot(root);
        var real=known.ToDictionary(f=>f.Key,f=>f.Value);
        Directory.CreateDirectory(dir);
        try
        {
            var rows=new System.Collections.Generic.List<string>();
            foreach(string key in new[]{"runtime/plugins/vise-menu.asi","runtime/vise-bundle.json","runtime/vise_core.dll"})
            {
                string place=Path.Combine(root,key.Substring(8).Replace('/','\\')), old=Files.Hash(place), next;
                File.Copy(place,Path.Combine(dir,rows.Count+".bak"));
                if(stopped && key.EndsWith("vise_core.dll")) next=known[key];    // it stopped before the last file
                else
                {
                    File.WriteAllText(place,key.EndsWith(".json")?File.ReadAllText(place).Replace("0.5.2","0.8.0"):"stands in for "+key);
                    known[key]=next=Files.Hash(place);
                }
                rows.Add(key+" "+old+" "+next);
            }
            File.WriteAllLines(Path.Combine(dir,stopped?"pending.txt":"installed.txt"),rows,System.Text.Encoding.UTF8);
            Expect(new Installation(root).VersionText=="0.8.0","the VISE of the old update");
            var tx=new Transaction(files,root);
            Expect(tx.Last()==dir && tx.Interrupted()==stopped,"the journal of the old update");
            tx.Undo(dir);
            Expect(Snapshot(root).SequenceEqual(before) && new Installation(root).VersionText=="0.5.2","the VISE from before the old update");
        }
        finally { foreach(var f in real) known[f.Key]=f.Value; }
        Console.WriteLine("PASS "+(stopped?"interrupted ":"")+"VISE update of an older setup taken back");
    }

    static void Run(string[] args)
    {
        fixtures=Path.GetFullPath(args[0]);
        work=Path.Combine(Directory.GetCurrentDirectory(),"setup-"+Guid.NewGuid().ToString("N").Substring(0,6));
        Directory.CreateDirectory(work);
        string data=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"payload");
        files=new Payload(data);
        ours=Directory.GetFiles(data,"*",SearchOption.AllDirectories).Where(f=>!f.EndsWith("files.sha256")).Select(f=>f.Substring(data.Length+1)).ToArray();
        Expect(files.Verify()==11 && ours.Length==11 && ours.All(f=>f.StartsWith(@"editor\plugins\modmee")) && !ours.Any(f=>f.Contains("modmee_online") || f.Contains("character")),
            "payload count, no file of VISE, no download program and no character.bin");
        ours=ours.Select(f=>f.Substring(7)).ToArray();
        ShapeChecks();
        ProgramChecks("modmee_garment.exe",13);
        ProgramChecks("modmee_online.exe",1);
        LackChecks(data,"modmee_garment.exe",false,"modmee_garment.exe");
        LackChecks(data,"a blocked modmee_garment.exe",true,"modmee_garment.exe");
        LmbText();
        StuckChecks("modmee_garment.exe");
        StuckChecks("modmee_online.exe");
        var channel=System.Net.WebExceptionStatus.SecureChannelFailure;
        var trust=System.Net.WebExceptionStatus.TrustFailure;
        Expect(Pictures.FirstAttempt((System.Net.SecurityProtocolType)0)==0,"keep system TLS defaults");
        Expect(Pictures.FirstAttempt(System.Net.SecurityProtocolType.Tls)==1,"legacy host must start at TLS 1.2");
        Expect(Pictures.FirstAttempt(System.Net.SecurityProtocolType.Tls12)==1,"do not repeat TLS 1.2");
        Expect(Pictures.RetryTls(channel,0),"fallback to TLS 1.2");
        Expect(!Pictures.RetryTls(channel,1),"bounded retries");
        Expect(!Pictures.RetryTls(trust,0),"no retry for an untrusted certificate");
        Expect(!Pictures.RetryTls(System.Net.WebExceptionStatus.ProtocolError,0),"no retry on HTTP error");
        var msg=Pictures.DownloadError("python.zip",new Uri("https://example.org/private?redact"),trust);
        Expect(msg.Contains("example.org") && msg.Contains("python.zip") && !msg.Contains("private") && !msg.Contains("redact"),"local download diagnostics");
        Pictures.Verify(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"previews"));
        checks++;
        string a=Fresh("old","stock031");
        string b=Fresh("runner bin/bin","stock052");
        string c=Fresh("lmb1","lmb051"), d=Fresh("lmb2","lmb053");
        string e=Fresh("Vodka test","stock052");
        File.WriteAllText(Path.Combine(e,"vodka.exe"),"layout marker");
        string recent=Fresh("current","stock052"), newest=Fresh("newest","stock052");
        foreach(var v in new[]{new[]{recent,"0.8.0"},new[]{newest,"0.9.10"}})
        {
            string about=Path.Combine(v[0],"vise-bundle.json");
            File.WriteAllText(about,File.ReadAllText(about).Replace("0.5.2",v[1]));
        }
        Application.EnableVisualStyles();
        Preview(c);
        Exercise(a,"VISE","0.3.1");
        Exercise(Path.GetDirectoryName(b),"VISE","0.5.2");
        Exercise(c,"LMB","0.3.1"); Exercise(d,"LMB","0.3.1");
        Exercise(e,"Vodka","0.5.2"); Exercise(recent,"VISE","0.8.0"); Exercise(newest,"VISE","0.9.10");
        var custom=Fresh("custom-input","lmb053");
        var customRoot=Path.Combine(custom,@"bin\vise");
        File.WriteAllText(Path.Combine(customRoot,@"plugins\vise-mnk.asi"),"custom input");
        File.WriteAllText(Path.Combine(customRoot,@"plugins\vise-mnk.ini"),"custom bindings");
        File.WriteAllText(Path.Combine(customRoot,@"plugins\vise-menu-settings.json"),"{}");
        var originalCustom=Snapshot(custom);
        var transaction=new Transaction(files,customRoot);
        string saved=transaction.Install();
        var after=Snapshot(custom);
        Expect(originalCustom.All(s=>after.Contains(s)), "LMB input changed");
        transaction.Undo(saved);
        Expect(Snapshot(custom).SequenceEqual(originalCustom),"LMB custom input rollback");

        string error;
        Expect(Installation.Find(work,out error).Count==0 && error!=null && error.Contains("vise_core.dll"),
            "search beyond known directories says why (#87)");
        var two=Fresh("both","stock031");
        Fresh("both/bin","stock052");
        Expect(Installation.Find(two,out error).Count==2,"selecting between two installs");
        Expect(Installation.Nearby(Path.Combine(two,"unpacked")).Count==2,"nearby discovery");
        var adjacent=Fresh("games/vodka","stock052");
        File.WriteAllText(Path.Combine(adjacent,"vodka.exe"), "layout marker");
        Fresh("games/lmb","lmb053");
        var detected=Installation.Nearby(Path.Combine(work,"games","unpacked"));
        Expect(detected.Count==2 && detected.Any(t=>t.Kind=="Vodka") && detected.Any(t=>t.IsLmb),
            "adjacent Vodka and LMB");
        var test=Fresh("rollback","stock031");
        var tx=new Transaction(files,test);
        string plugin=Path.Combine(test,"plugins","modmee.asi"), file=Path.Combine(test,"plugins","modmee_core");
        File.WriteAllText(file,"blocking directory");
        var original=Snapshot(test);
        Reject(()=>tx.Install(),"partial editor install");
        Expect(!File.Exists(plugin)&&Snapshot(test).SequenceEqual(original),"partial rollback");
        Expect(Directory.GetFiles(Path.Combine(test,"Modmee-backups"),"restored.txt",SearchOption.AllDirectories).Length==1,"did not reach rollback");
        File.Move(file,Path.Combine(test,"kept.txt"));
        using(File.Open(Path.Combine(test,"vise_core.dll"),FileMode.Open,FileAccess.Read,FileShare.None))
            Reject(()=>tx.Install(),"locked VISE");
        string backup=tx.Install();
        File.Move(Path.Combine(backup,"installed.txt"),Path.Combine(backup,"pending.txt"));
        Expect(tx.Interrupted(),"interrupted state");
        Reject(()=>tx.Install(),"ignored pending restore");
        tx.Undo(backup);
        Expect(!tx.Interrupted() && !File.Exists(plugin),"interrupted recovery");
        backup=tx.Install();
        File.WriteAllText(plugin,"later edit");
        Reject(()=>tx.Undo(backup),"overwrite later edit");
        Expect(File.ReadAllText(plugin)=="later edit","edit lost");
        string tmp=Copy("bad",data);
        File.AppendAllText(Path.Combine(tmp,"editor","plugins","modmee.asi"),"tamper");
        var untouched=Snapshot(b);
        Reject(()=>new Transaction(new Payload(tmp),b).Install(),"changed payload");
        Expect(Snapshot(b).SequenceEqual(untouched),"changed target");
        // A VISE that is newer than setup knows, or one for another game build: the editor is installed, and VISE stays as it is
        foreach(var change in new[]{new[]{"0.5.2","1.0.0"},new[]{"1.0.2.1","2.0.0.1"}})
        {
            string future=Fresh("future "+change[1],"stock052"), manifest=Path.Combine(future,"vise-bundle.json");
            File.WriteAllText(manifest,File.ReadAllText(manifest).Replace(change[0],change[1]));
            var was=Snapshot(future);
            var step=new Transaction(files,future);
            string made=step.Install();
            var then=Snapshot(future);
            Expect(made!=null && was.All(s=>then.Contains(s)) && files.Select(new Installation(future)).Count==0,"the editor beside "+change[1]);
            step.Undo(made);
            Expect(Snapshot(future).SequenceEqual(was),"undo beside "+change[1]);
        }
        var clean=Fresh("clean","stock031");
        Expect(new Transaction(files,clean).Install()!=null && File.Exists(Path.Combine(clean,"plugins","modmee.asi")),"clean installation");
        OldUpdate(false);
        OldUpdate(true);
        Console.WriteLine("PASS "+checks+" installer checks including partial writes, cancellation recovery, locks, later changes and tampering");
    }
}
