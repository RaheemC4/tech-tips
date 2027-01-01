using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Windows.Forms;

namespace TechLounge {
static class ReduceMemory {
    delegate bool Visit(IntPtr window,IntPtr data);
    [DllImport("user32.dll")] static extern bool EnumWindows(Visit visit,IntPtr data);
    [DllImport("user32.dll")] static extern IntPtr GetShellWindow();

    internal static string Result(long? before,long? after,int dwm,int apps){
        if(dwm==1223)return "Cancelled";
        if(dwm!=0 && apps==0)return "Couldn’t reduce memory";
        if(!before.HasValue || !after.HasValue)return "RAM reading unavailable";
        long freed=Math.Max(0,after.Value-before.Value);
        if(freed<1000000000)return (freed/1000000)+" MB RAM freed";
        return (freed/1000000000.0).ToString("0.#")+" GB RAM freed";
    }
    internal enum Action { InstallAndTrim, Trim, Remove }
    internal static ProcessStartInfo HelperCommand(string exe,Action action,bool elevated){
        if(action!=Action.Trim && action!=Action.Remove)throw new ArgumentOutOfRangeException("action");
        return new ProcessStartInfo(exe,action==Action.Remove?"--remove":"--manual"){
            UseShellExecute=!elevated,Verb=elevated?"":"runas",WorkingDirectory=Path.GetDirectoryName(exe),
            CreateNoWindow=true
        };
    }
    internal static int AdminAction(Action action){
        try{
            if(action==Action.InstallAndTrim)
                return MemorySetup.Provision(true,MemorySetup.Elevated());
            if(action!=Action.Trim && action!=Action.Remove)return 87;
            string exe=MemoryNative.ProtectedExe(Program.Sid);
            var start=HelperCommand(exe,action,MemorySetup.Elevated());
            // Keep the exact checked file read-only through launch. Uninstall must
            // also work with a previous version and let the helper retire itself.
            using(var file=action==Action.Trim?File.OpenRead(exe):null){
                if(file!=null && !MemorySetup.MatchesBundle(file))return 13;
                using(var child=Process.Start(start))return child.WaitForExit(30000)?child.ExitCode:1460;
            }
        }catch(Win32Exception e){return e.NativeErrorCode;}
        catch(UnauthorizedAccessException){return 5;}
        catch(IOException){return 2;}
        catch(Exception){return 1;}
    }
    internal static bool Eligible(string image,string owner,string sid){
        if(String.IsNullOrEmpty(image) || owner!=sid || String.IsNullOrEmpty(sid))return false;
        string name=Path.GetFileName(image);
        return !image.StartsWith(Environment.GetFolderPath(Environment.SpecialFolder.Windows)+"\\",StringComparison.OrdinalIgnoreCase)
            && !name.Equals("dwm.exe",StringComparison.OrdinalIgnoreCase)
            && !name.Equals("explorer.exe",StringComparison.OrdinalIgnoreCase);
    }
    static void Apps(ref int trimmed,ref int skipped){
        // Only visible top-level app windows, including minimised windows. No services or other accounts.
        var pids=new HashSet<int>();
        uint shell=TrayShell.Owner(GetShellWindow());
        using(var me=Process.GetCurrentProcess()){
            if(!EnumWindows((window,data)=>{
                uint id=TrayShell.Owner(window);
                if(id!=0 && id!=shell && id!=me.Id && TrayShell.IsWindowVisible(window))pids.Add((int)id);
                return true;
            },IntPtr.Zero)){skipped++;return;}
            foreach(int id in pids){
                try{
                    using(var process=MemoryNative.Open(id)){
                        string image=MemoryNative.Image(process,id,me.SessionId);
                        if(image==null){skipped++;continue;}
                        string owner=MemoryNative.Owner(process);
                        if(owner==null){skipped++;continue;}
                        if(!Eligible(image,owner,Program.Sid))continue;
                        if(MemoryNative.Trim(process)==0)trimmed++;else skipped++;
                    }
                }catch(Exception){skipped++;}
            }
        }
    }
    internal static int Run(){
        // Both first use and repeat clicks go straight to the fixed action.
        // Windows handles any required consent. Never add a separate confirmation here.
        var action=MemorySetup.NeedsSetup(Program.Sid)?Action.InstallAndTrim:Action.Trim;
        var start=MemoryNative.Sample();
        int dwm=AdminAction(action),apps=0,skipped=0;
        if(dwm==13){
            using(var warning=new TempNotice("Memory helper mismatch. Reopen Tech Lounge to repair it."))Application.Run(warning);
            return dwm;
        }
        if(dwm!=1223){
            try{Apps(ref apps,ref skipped);}catch(Exception){skipped++;}
        }
        var end=MemoryNative.Sample();
        long? before=start.Available,after=end.Available;
        // Keep measurements and partial results separate from the single-line notice.
        try{
            Program.Save("LastMemoryResult",Program.Json.Serialize(new {
                usedBeforeBytes=start.Used,usedAfterBytes=end.Used,
                beforeBytes=before,afterBytes=after,changeBytes=after-before,
                dwmExitCode=dwm,appsTrimmed=apps,appsSkipped=skipped
            }));
        }catch(Exception){}
        using(var notice=new TempNotice(Result(before,after,dwm,apps)))Application.Run(notice);
        return dwm!=0?dwm:skipped==0?0:299;
    }
}
}
