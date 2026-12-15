using System;
using System.IO;
using System.Reflection;
using System.Threading;
using System.Threading.Tasks;
using System.Diagnostics;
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
    static int Main(string[] args){
        string root=Path.Combine(Path.GetTempPath(),"TL-"+Guid.NewGuid().ToString("N"));Directory.CreateDirectory(root);
        try{
            var assembly=Assembly.LoadFrom(Path.GetFullPath(args[0]));var type=assembly.GetType("TechLoungeSetup.Installation",true);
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
            File.WriteAllText(args[1],"PASS: custom paths, disk space thresholds, pre-commit cancellation, invalid destinations and corrupt payload rejection.");return 0;
        }catch(Exception ex){File.WriteAllText(args[1],"FAIL: "+ex+"; test root: "+root);return 1;}
        finally{try{Directory.Delete(root,true);}catch(IOException){}catch(UnauthorizedAccessException){}}
    }
}
