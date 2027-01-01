using System;
using System.IO;
using System.Reflection;
using System.Threading;
using System.Threading.Tasks;
using System.Diagnostics;
using System.Drawing;
using System.Windows.Forms;
// Exercises the real embedded engine. Test roots are unique, never user installs.
class InstallerChecks {
    static void Locations(Assembly assembly,string root){
        var location=assembly.GetType("TechLoungeSetup.InstallLocation",true);
        var under=location.GetMethod("Under");
        string parent=Path.Combine(root,"Café Apps");
        string chosen=Path.Combine(parent,"TechLoungeTweaks");
        foreach(string folder in new[]{parent,chosen,chosen+"\\"})
            if((string)under.Invoke(null,new object[]{folder})!=chosen)throw new Exception("Wrong folder selected.");
        var normalize=location.GetMethod("Normalize");
        if((string)normalize.Invoke(null,new object[]{chosen})!=chosen)throw new Exception("Custom folder changed.");
        foreach(string path in new[]{@"C:\",@"..\app",@"C:\Apps\..\Windows",@"C:\AUX",@"C:\test. ",@"\\host\path",@"C:\test:"+new string('a',250)}){
            try{normalize.Invoke(null,new object[]{path});throw new Exception("Accepted invalid path: "+path);}
            catch(TargetInvocationException ex){if(!(ex.InnerException is IOException))throw;}
        }
        var type=assembly.GetType("TechLoungeSetup.InstallSpace",true);
        var usage=type.GetMethod("Read").Invoke(null,new object[]{chosen,false});
        if((long)type.GetField("Installed").GetValue(usage)<=0||Directory.Exists(parent))
            throw new Exception("Checking space should read the package without creating the destination.");
        type.GetField("Required").SetValue(usage,1000L);
        foreach(long free in new[]{999L,1000L,1249L,1250L,2000L}){
            type.GetField("Free").SetValue(usage,free);
            if((bool)type.GetProperty("Fits").GetValue(usage)!=(free>=1000)||
               (bool)type.GetProperty("Tight").GetValue(usage)!=(free>=1000&&free<1250))
                throw new Exception("Incorrect free-space threshold.");
        }
    }
    // Redraw a single control over stale pixels, with no help from a parent erase.
    // The four corners must reproduce the underlying window, including the artwork.
    static void Paint(Control control,Bitmap target,Color initial){
        using(var g=Graphics.FromImage(target))
        using(var paint=new PaintEventArgs(g,control.ClientRectangle)){
            g.Clear(initial);
            control.GetType().GetMethod("OnPaint",BindingFlags.NonPublic|BindingFlags.Instance)
                .Invoke(control,new object[]{paint});
        }
    }
    static void ButtonPaint(Assembly assembly,string root){
        var type=assembly.GetType("TechLoungeSetup.Installation",true);
        using(var runner=(IDisposable)Activator.CreateInstance(type,new object[]{root,false}))
        using(var form=(Form)Activator.CreateInstance(assembly.GetType("TechLoungeSetup.SetupWindow",true),new object[]{runner})){
            bool removing=(bool)type.GetField("Removing").GetValue(runner);
            const BindingFlags flags=BindingFlags.NonPublic|BindingFlags.Instance;
            var fit=form.GetType().GetMethod("Fit",flags);
            var buttons=removing?new[]{"primary","secondary","close","minimise"}:
                new[]{"primary","secondary","close","minimise","browse","reset"};
            foreach(float scale in new[]{1f,1.25f,1.5f,1.75f,2f,2.5f,3f,1f}){
                fit.Invoke(form,new object[]{scale,new Rectangle(0,0,3200,2000),new Point(1600,1000)});
                using(var parent=new Bitmap(form.Width,form.Height)){
                    Paint(form,parent,form.BackColor);
                    foreach(string name in buttons){
                        var button=(Button)form.GetType().GetField(name,flags).GetValue(form);
                        using(var image=new Bitmap(button.Width,button.Height)){
                            foreach(bool enabled in new[]{true,false}){
                                button.Enabled=enabled;
                                Paint(button,image,Color.Magenta);
                                foreach(int x in new[]{0,image.Width-1})foreach(int y in new[]{0,image.Height-1}){
                                    var expected=parent.GetPixel(button.Left+x,button.Top+y);
                                    if(image.GetPixel(x,y)!=expected)
                                        throw new Exception(form.Text+" "+button.Text+" corner at "+scale+"x did not match the background.");
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    [STAThread] static int Main(string[] args){
        string root=Path.Combine(Path.GetTempPath(),"TL-"+Guid.NewGuid().ToString("N"));Directory.CreateDirectory(root);
        try{
            var assembly=Assembly.LoadFrom(Path.GetFullPath(args[0]));var type=assembly.GetType("TechLoungeSetup.Installation",true);
            using(var helper=assembly.GetManifestResourceStream("DwmHelper")){
                if(helper==null || helper.ReadByte()!='M' || helper.ReadByte()!='Z')throw new Exception("Setup helper missing");
            }
            var provision=assembly.GetType("TechLounge.MemorySetup",true).GetMethod("CanProvision",BindingFlags.NonPublic|BindingFlags.Static);
            if((bool)provision.Invoke(null,new object[]{false,true,true}) || !(bool)provision.Invoke(null,new object[]{true,true,true}))
                throw new Exception("Silent update mishandled administrator rights");
            var hint=type.GetProperty("ExplainApproval",BindingFlags.Instance|BindingFlags.NonPublic);
            bool elevated;
            using(var identity=System.Security.Principal.WindowsIdentity.GetCurrent())
                elevated=new System.Security.Principal.WindowsPrincipal(identity).IsInRole(System.Security.Principal.WindowsBuiltInRole.Administrator);
            foreach(bool update in new[]{true,false})foreach(bool silent in new[]{true,false}){
                using(var runner=(IDisposable)Activator.CreateInstance(type,new object[]{root,update})){
                    type.GetField("Silent").SetValue(runner,silent);
                    if((bool)hint.GetValue(runner,null)!=(!update && !silent && !elevated))
                        throw new Exception("Memory setup explanation disagrees with the approval requirement");
                }
            }
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            ButtonPaint(assembly,root);
            ButtonPaint(Assembly.LoadFrom(Path.GetFullPath(args[2])),root);
            Locations(assembly,root);
            string cancelled=Path.Combine(root,"cancelled");
            using(var runner=(IDisposable)Activator.CreateInstance(type,new object[]{cancelled,true})){
                var task=Task.Run(()=>Convert.ToInt32(type.GetMethod("Run").Invoke(runner,null)));
                var deadline=DateTime.UtcNow.AddSeconds(60);bool requested=false;
                while(!task.IsCompleted&&DateTime.UtcNow<deadline){
                    int percent=(int)type.GetField("Percent").GetValue(runner);
                    if(percent>=10&&!requested){type.GetMethod("Cancel").Invoke(runner,null);requested=true;}
                    Thread.Sleep(10);
                }
                if(!task.IsCompleted)throw new Exception("Cancellation test timed out.");
                if(!requested||task.Result!=1223||File.Exists(Path.Combine(cancelled,"current.txt")))throw new Exception("Cancelled installation became current or returned success.");
            }
            string current=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs","TechLoungeTweaks","current.txt");
            var pointerStamp=File.GetLastWriteTimeUtc(current);
            string blocked=Path.Combine(root,"blocked");File.WriteAllText(blocked,"fixture");
            using(var runner=(IDisposable)Activator.CreateInstance(type,new object[]{blocked,true})){
                var task=Task.Run(()=>Convert.ToInt32(type.GetMethod("Run").Invoke(runner,null)));
                if(!task.Wait(60000))throw new Exception("Invalid-destination test timed out.");
                if(task.Result==0||File.ReadAllText(blocked)!="fixture")throw new Exception("Invalid destination was not rejected safely.");
            }
            if(File.GetLastWriteTimeUtc(current)!=pointerStamp)throw new Exception("Invalid destination modified the real installation.");
            string corrupt=Path.Combine(root,"corrupt.exe");File.Copy(args[0],corrupt);
            using(var stream=new FileStream(corrupt,FileMode.Open,FileAccess.ReadWrite)){stream.Position=stream.Length-32;int value=stream.ReadByte();stream.Position--;stream.WriteByte((byte)(value^1));}
            using(var process=Process.Start(new ProcessStartInfo(corrupt,"/S /UPDATE /D="+Path.Combine(root,"corrupt-target")){UseShellExecute=false,CreateNoWindow=true})){
                if(!process.WaitForExit(60000)||process.ExitCode==0||Directory.Exists(Path.Combine(root,"corrupt-target")))throw new Exception("Corrupt payload was executed.");
            }
            File.WriteAllText(args[1],"PASS: setup and removal button backgrounds at 100-300%, custom paths, disk space thresholds, pre-commit cancellation, invalid destinations and corrupt payload rejection.");return 0;
        }catch(Exception ex){File.WriteAllText(args[1],"FAIL: "+ex+"; test root: "+root);return 1;}
        finally{try{Directory.Delete(root,true);}catch(IOException){}catch(UnauthorizedAccessException){}}
    }
}
