using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Principal;
using System.Globalization;
using TechLounge;
using Microsoft.Win32;

[assembly: AssemblyTitle("Tech Lounge Tweaks Memory Helper")]
[assembly: AssemblyProduct("Tech Lounge Tweaks")]
[assembly: AssemblyDescription("Checks and trims Desktop Window Manager memory for the signed-in session.")]

namespace TechLoungeMemory {
// Installed by the dashboard at its existing admin boundary. No caller-supplied file, process or session.
public static class DwmCheck {
    [DllImport("user32.dll")] static extern IntPtr GetShellWindow();
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr window,out int pid);
    [DllImport("kernel32.dll",CharSet=CharSet.Unicode)] static extern bool MoveFileEx(string from,string to,int flags);
    [DllImport("ntdll.dll")] static extern int RtlGetVersion(ref VersionInfo version);
    [StructLayout(LayoutKind.Sequential,CharSet=CharSet.Unicode)]
    struct VersionInfo {
        public int size,major,minor,build,platform;
        [MarshalAs(UnmanagedType.ByValTStr,SizeConst=128)] public string servicePack;
    }
    const string Marker="TechLoungeTweaks.DwmIdle.v1";
    const string Last="last-trim";
    internal static bool Windows11(){
        var v=new VersionInfo{size=Marshal.SizeOf(typeof(VersionInfo))};
        return RtlGetVersion(ref v)==0 && v.major==10 && v.build>=22000;
    }
    public static string ShellSid(){
        int pid;
        if(GetWindowThreadProcessId(GetShellWindow(),out pid)==0)throw new IOException("Desktop unavailable.");
        using(var process=MemoryNative.Open(pid,false))
        using(var me=Process.GetCurrentProcess()){
            string image=MemoryNative.Image(process,pid,me.SessionId);
            if(!String.Equals(image,Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows),"explorer.exe"),
                              StringComparison.OrdinalIgnoreCase))throw new IOException("Cannot identify the desktop.");
            string sid=MemoryNative.Owner(process);
            if(sid==null)throw new IOException("Cannot identify the desktop user.");
            return sid;
        }
    }
    static bool Admin(){
        using(var account=WindowsIdentity.GetCurrent())return new WindowsPrincipal(account).IsInRole(WindowsBuiltInRole.Administrator);
    }
    static string Name(string sid){return "TechLoungeTweaks - DWM idle - "+sid;}
    static dynamic Find(dynamic folder,string name){
        try{return folder.GetTask(name);}
        catch(FileNotFoundException){return null;}
        catch(COMException e){if(e.HResult!=unchecked((int)0x80070002))throw;return null;}
    }
    static bool SameUser(string user,string sid){
        if(user==sid)return true;
        try{return new NTAccount(user).Translate(typeof(SecurityIdentifier)).Value==sid;}
        catch(IdentityNotMappedException){return false;}
    }
    static bool ExistingGuard(dynamic folder,string sid){
        var task=Find(folder,"DWM - Idle memory check");
        if(task==null || !task.Enabled)return false;
        var definition=task.Definition;
        if(definition.Actions.Count!=1 || definition.Triggers.Count==0 || !SameUser(definition.Principal.UserId,sid))return false;
        var action=definition.Actions.Item(1);
        if(action.Type!=0 || !String.IsNullOrEmpty((string)action.Arguments))return false;
        string directory=Path.Combine(MemoryNative.ProgramFiles,"DwmMemoryGuard");
        foreach(string file in new[]{"Guard.exe","Guard-v2.exe","Guard-v3.exe"}){
            string path=Path.Combine(directory,file);
            if(String.Equals(path,(string)action.Path,StringComparison.OrdinalIgnoreCase) && File.Exists(path)){
                MemoryNative.RequireProtected(new DirectoryInfo(directory));
                MemoryNative.RequireProtected(new FileInfo(path));
                return true;
            }
        }
        return false;
    }
    [DllImport("kernel32.dll")] static extern bool IsWow64Process2(IntPtr process,out ushort emulated,out ushort native);
    public static string StandbyTool(){
        MemoryNative.RequireProtected(new DirectoryInfo(MemoryNative.ProgramFiles));
        string directory=Path.Combine(MemoryNative.ProgramFiles,"Sysinternals");
        ushort emulated,native;
        if(!IsWow64Process2(new IntPtr(-1),out emulated,out native) || (native!=0xaa64 && native!=0x8664))return null;
        string file=Path.Combine(directory,native==0xaa64?"RAMMap64a.exe":"RAMMap64.exe");
        if(!File.Exists(file))return null;
        MemoryNative.RequireProtected(new DirectoryInfo(directory));
        MemoryNative.RequireProtected(new FileInfo(file));
        return file;
    }
    static void CheckOwner(dynamic task,string exe,string sid){
        var definition=task.Definition;
        if(definition.RegistrationInfo.Source!=Marker || definition.Actions.Count!=1 ||
           definition.Actions.Item(1).Type!=0 || definition.Actions.Item(1).Path!=exe ||
           definition.Actions.Item(1).Arguments!="--idle" || !SameUser(definition.Principal.UserId,sid))
            throw new IOException("An unrelated task uses the DWM check name.");
    }
    static bool IsDesktopUser(string sid){
        using(var account=WindowsIdentity.GetCurrent())return account.User.Value==sid;
    }
    public static string Automatic(string choice){
        if(choice!="status" && choice!="enable" && choice!="disable")throw new ArgumentException();
        if(!Windows11() || !Admin())throw new UnauthorizedAccessException();
        string sid=ShellSid();
        string result=Register(sid,MemoryNative.ProtectedExe(sid),choice);
        if((choice=="enable" && result=="on") || choice=="disable"){
            using(var key=Registry.Users.OpenSubKey(sid+@"\Software\TechLoungeTweaks",true))
                key.SetValue("AutomaticDwm",result=="on"?1:0,RegistryValueKind.DWord);
        }
        return result;
    }
    internal static bool DefaultOn(object preference,bool? taskEnabled){
        return taskEnabled!=false && (preference==null || (preference is int && (int)preference==1));
    }
    static string Register(string sid,string exe,string choice){
        dynamic scheduler=Activator.CreateInstance(Type.GetTypeFromProgID("Schedule.Service"));
        scheduler.Connect();
        var folder=scheduler.GetFolder("\\");
        var current=Find(folder,Name(sid));
        if(current!=null)CheckOwner(current,exe,sid);
        if(choice=="remove" || choice=="disable"){
            if(current!=null)folder.DeleteTask(Name(sid),0);
            return "off";
        }
        bool external=ExistingGuard(folder,sid);
        bool enabled=current!=null && current.Enabled;
        if(choice=="status"){
            if(enabled && !external)return "on";
            return external?"external":!IsDesktopUser(sid)?"standard":"off";
        }
        if(external){
            if(enabled)current.Enabled=false;
            return "external";
        }
        if(!IsDesktopUser(sid))return "standard";
        if(choice=="upgrade"){
            // Existing opt-outs, including a task disabled in Task Scheduler, win over
            // the fresh install default. Never use registry data for the action or path.
            using(var key=Registry.Users.OpenSubKey(sid+@"\Software\TechLoungeTweaks")){
                if(key==null)throw new IOException("Desktop settings unavailable.");
                if(!DefaultOn(key.GetValue("AutomaticDwm",null,RegistryValueOptions.DoNotExpandEnvironmentNames),
                              current==null?(bool?)null:enabled))return "off";
            }
        }
        if(enabled && current.Definition.Triggers.Count==1 &&
           current.Definition.Triggers.Item(1).Repetition.Interval=="PT1M")return "on";
        var task=Definition(scheduler,sid,exe);
        folder.RegisterTaskDefinition(Name(sid),task,current==null?2:4,sid,null,3,null);
        var saved=folder.GetTask(Name(sid));
        CheckOwner(saved,exe,sid);
        if(!saved.Enabled || saved.Definition.Triggers.Item(1).Repetition.Interval!="PT1M")
            throw new IOException("DWM task verification failed.");
        return "on";
    }
    internal static dynamic Definition(dynamic scheduler,string sid,string exe){
        var task=scheduler.NewTask(0);
        task.RegistrationInfo.Source=Marker;
        task.RegistrationInfo.Description="Check this session once a minute. Requires DWM at 512 MiB or more, at most 15% RAM available, 60 seconds idle and a 30-minute cooldown.";
        task.Principal.UserId=sid;
        task.Principal.LogonType=3; // interactive token, never session zero
        task.Principal.RunLevel=1;
        task.Settings.DisallowStartIfOnBatteries=false;
        task.Settings.StopIfGoingOnBatteries=false;
        task.Settings.ExecutionTimeLimit="PT1M";
        task.Settings.MultipleInstances=2;
        var trigger=task.Triggers.Create(1);
        trigger.StartBoundary=DateTime.Now.AddMinutes(1).ToString("s",CultureInfo.InvariantCulture);
        trigger.Repetition.Interval="PT1M";
        var action=task.Actions.Create(0);
        action.Path=exe;
        action.WorkingDirectory=Path.GetDirectoryName(exe);
        action.Arguments="--idle";
        return task;
    }

    static string Deploy(byte[] payload,out string sid){
        if(!Windows11() || !Admin())throw new UnauthorizedAccessException();
        sid=ShellSid();
        MemoryNative.RequireProtected(new DirectoryInfo(MemoryNative.ProgramFiles));
        string folder=MemoryNative.Folder(sid);
        MemoryNative.RequireProtected(Directory.CreateDirectory(folder));
        string exe=Path.Combine(folder,MemoryNative.FileName);
        if(File.Exists(exe))MemoryNative.RequireProtected(new FileInfo(exe));
        if(!File.Exists(exe) || !System.Linq.Enumerable.SequenceEqual(File.ReadAllBytes(exe),payload)){
            string pending=Path.Combine(folder,Guid.NewGuid().ToString("N")+".tmp");
            using(var file=new FileStream(pending,FileMode.CreateNew,FileAccess.Write,FileShare.None))
                file.Write(payload,0,payload.Length);
            try{
                MemoryNative.RequireProtected(new FileInfo(pending));
                if(!MoveFileEx(pending,exe,9))throw new IOException("Could not update the DWM helper.");
            }finally{File.Delete(pending);}
        }
        return MemoryNative.ProtectedExe(sid);
    }
    static void Finish(string sid,string exe){
        Register(sid,exe,"upgrade");
        using(var key=Registry.Users.OpenSubKey(sid+@"\Software\TechLoungeTweaks",true))
            if(key!=null)key.DeleteValue("MemorySetupPending",false);
    }
    public static void Install(byte[] payload){
        string sid;
        string exe=Deploy(payload,out sid);
        Finish(sid,exe);
    }
    public static int InstallAndReduce(byte[] payload){
        string sid;
        string exe=Deploy(payload,out sid);
        // A scheduling failure must neither block manual cleanup nor clear the pending flag.
        try{Finish(sid,exe);}catch(Exception){}
        var start=new ProcessStartInfo(exe,"--manual"){
            UseShellExecute=false,CreateNoWindow=true,WorkingDirectory=Path.GetDirectoryName(exe)};
        using(var child=Process.Start(start))return child.WaitForExit(30000)?child.ExitCode:1460;
    }
    internal static bool Reserve(string stamp,DateTime now){
        // Serialize across logons. Keep one durable timestamp, including failed attempts.
        using(var file=new FileStream(stamp,FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None)){
            if(file.Length!=0){
                if(file.Length!=8)return false;
                var buffer=new byte[8];
                if(file.Read(buffer,0,8)!=8)return false;
                var last=new DateTime(BitConverter.ToInt64(buffer,0),DateTimeKind.Utc);
                if(now-last<IdleSafety.Cooldown)return false;
            }
            file.Position=0;
            file.Write(BitConverter.GetBytes(now.Ticks),0,8);
            file.Flush(true);
            return true;
        }
    }
    static int Check(bool idle,string stamp,string sid,string exe){
        using(var me=Process.GetCurrentProcess()){
            int session=me.SessionId;
            if(session==0)return 1168;
            var processes=Process.GetProcessesByName("dwm");
            try{
                Process dwm=null;
                foreach(var p in processes){
                    if(p.SessionId!=session)continue;
                    if(dwm!=null)return 1168;
                    dwm=p;
                }
                if(dwm==null)return 1168;
                using(var query=MemoryNative.Open(dwm.Id,false)){
                    if(query.IsInvalid)return Marshal.GetLastWin32Error();
                    if(!MemoryNative.IsDwm(MemoryNative.Image(query,dwm.Id,session)))return 1168;
                    if(idle){
                        // Also honour empty timestamp files from previous versions.
                        TimeSpan elapsed=DateTime.UtcNow-File.GetLastWriteTimeUtc(stamp);
                        if(!IdleSafety.Quiet(dwm.WorkingSet64,elapsed) || Register(sid,exe,"status")!="on" ||
                           !IdleSafety.DesktopSafe(session))return 0;
                        dwm.Refresh();
                        if(!IdleSafety.Quiet(dwm.WorkingSet64,elapsed) || !Reserve(stamp,DateTime.UtcNow))return 0;
                    }
                    using(var handle=MemoryNative.Open(dwm.Id)){
                        if(handle.IsInvalid)return Marshal.GetLastWin32Error();
                        if(!MemoryNative.IsDwm(MemoryNative.Image(handle,dwm.Id,session)))return 1168;
                        return MemoryNative.Trim(handle);
                    }
                }
            }finally{foreach(var p in processes)p.Dispose();}
        }
    }
    static int Main(string[] args){
        if(args.Length!=1 || (args[0]!="--idle" && args[0]!="--manual" && args[0]!="--remove"))return 87;
        try{
            bool idle=args[0]=="--idle";
            if(idle){
                // The usual path exits before shell, process or Task Scheduler queries.
                var ram=MemoryNative.Sample();
                if(!IdleSafety.Pressure(ram.total,ram.available))return 0;
            }
            if(!Admin())return 5;
            string sid=ShellSid(),exe=MemoryNative.ProtectedExe(sid);
            if(!String.Equals(exe,Assembly.GetExecutingAssembly().Location,StringComparison.OrdinalIgnoreCase))return 5;
            string folder=Path.GetDirectoryName(exe),stamp=Path.Combine(folder,Last);
            if(args[0]=="--remove"){
                Register(sid,exe,"remove");
                File.Delete(stamp);
                // Never queue the installed filename for deletion. A reinstall may precede reboot.
                string retired=Path.Combine(folder,Guid.NewGuid().ToString("N")+".old");
                if(!MoveFileEx(exe,retired,0))return 1;
                if(!MoveFileEx(retired,null,4)){MoveFileEx(retired,exe,0);return 1;}
                MoveFileEx(folder,null,4); // only succeeds if empty at reboot
                return 0;
            }
            if(!Windows11())return 50;
            if(idle && !IsDesktopUser(sid))return 5;
            return Check(idle,stamp,sid,exe);
        }catch(UnauthorizedAccessException){return 5;}
        catch(Exception){return 1;}
    }
}
}
