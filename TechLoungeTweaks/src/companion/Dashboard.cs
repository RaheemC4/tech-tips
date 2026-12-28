using System;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using Microsoft.Win32.SafeHandles;

namespace TechLounge {
static class Dashboard {
    [DllImport("user32.dll")] static extern bool IsIconic(IntPtr window);
    [DllImport("user32.dll")] static extern bool ShowWindowAsync(IntPtr window, int command);
    [DllImport("user32.dll")] static extern IntPtr GetLastActivePopup(IntPtr owner);
    [DllImport("kernel32.dll")] static extern SafeProcessHandle OpenProcess(uint access, bool inherit, uint pid);
    [DllImport("kernel32.dll", CharSet=CharSet.Unicode)]
    static extern bool QueryFullProcessImageName(SafeProcessHandle process, uint flags, StringBuilder path, ref int length);

    // Worker processes share the executable. Only reuse a visible dashboard from this install.
    internal static IntPtr Find(string exe) {
        IntPtr window=IntPtr.Zero;
        while((window=TrayShell.FindWindowEx(IntPtr.Zero,window,null,"Tech Lounge Tweaks"))!=IntPtr.Zero) {
            if(!TrayShell.IsWindowVisible(window))continue;
            uint pid=TrayShell.Owner(window);
            if(pid==0)continue;
            using(var process=OpenProcess(0x1000,false,pid)) { // PROCESS_QUERY_LIMITED_INFORMATION
                var path=new StringBuilder(1024);
                int length=path.Capacity;
                if(!process.IsInvalid && QueryFullProcessImageName(process,0,path,ref length) &&
                   String.Equals(path.ToString(),exe,StringComparison.OrdinalIgnoreCase))return window;
            }
        }
        return IntPtr.Zero;
    }

    internal static ProcessStartInfo Launch(string exe,bool updates,bool inspect=false,string view="Devices") {
        string route=view=="History"?"--inspect --history":view=="Settings"?"--inspect --settings":"--inspect";
        return new ProcessStartInfo(exe,inspect?route:updates?"--updates":""){
            UseShellExecute=true,Verb="runas",WorkingDirectory=Path.GetDirectoryName(exe)
        };
    }

    static bool requesting;
    static Process pending;
    static readonly Stopwatch elapsed=new Stopwatch();
    internal static bool Open(string folder,bool updates=false,Action starting=null,bool inspect=false,
                              string view="Devices",System.Threading.EventWaitHandle signal=null) {
        if(requesting)return false;
        string exe=Path.Combine(folder,"TechLoungeTweaks.exe");
        IntPtr window=updates?IntPtr.Zero:Find(exe);
        if(pending!=null) {
            // Cover rapid clicks while WebView2 is still hidden. A failed launch can be retried.
            if(window==IntPtr.Zero && elapsed.ElapsedMilliseconds<15000 && !pending.HasExited){
                if(starting!=null)starting();
                return true;
            }
            pending.Dispose();
            pending=null;
        }
        if(window!=IntPtr.Zero) {
            if(inspect && signal!=null)signal.Set();
            if(IsIconic(window))ShowWindowAsync(window,9); // SW_RESTORE
            var popup=GetLastActivePopup(window);
            TrayShell.SetForegroundWindow(TrayShell.IsWindowVisible(popup)?popup:window);
            return false;
        }
        requesting=true;
        try {
            if(starting!=null)starting();
            pending=Process.Start(Launch(exe,updates,inspect,view));
            elapsed.Restart();
            return pending!=null;
        } catch(Win32Exception error) {
            if(error.NativeErrorCode!=1223)throw; // User cancelled the Windows permission prompt.
            return false;
        } finally {requesting=false;}
    }
}
}
