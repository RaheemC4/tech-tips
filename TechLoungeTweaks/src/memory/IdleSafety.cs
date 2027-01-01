using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Text;
using Microsoft.Win32;
using TechLounge;

namespace TechLoungeMemory {
static class IdleSafety {
    internal const long Limit=512L*1048576;
    internal static readonly TimeSpan Cooldown=TimeSpan.FromMinutes(30);
    internal static bool Pressure(ulong total,ulong available){
        return total>0 && available<=(decimal)total*0.15m;
    }
    internal static bool Ready(long bytes,uint idle,int state,TimeSpan elapsed){
        // Treat anomalous, apparently future input ticks conservatively.
        return bytes>=Limit && idle>=60000 && idle<=Int32.MaxValue && state==5 && elapsed>=Cooldown;
    }
    struct Input {public uint size,tick;}
    [DllImport("user32.dll")] static extern bool GetLastInputInfo(ref Input input);
    [DllImport("shell32.dll")] static extern int SHQueryUserNotificationState(out int state);
    internal static bool Quiet(long bytes,TimeSpan elapsed){
        var input=new Input{size=8};
        int state;
        var ram=MemoryNative.Sample();
        return Pressure(ram.total,ram.available) && GetLastInputInfo(ref input) &&
            SHQueryUserNotificationState(out state)==0 &&
            Ready(bytes,unchecked((uint)Environment.TickCount-input.tick),state,elapsed);
    }

    internal struct Rect {public int left,top,right,bottom;}
    delegate bool MonitorVisitor(IntPtr monitor,IntPtr dc,ref Rect bounds,IntPtr data);
    delegate bool Visitor(IntPtr window,IntPtr data);
    [DllImport("user32.dll")] static extern bool EnumDisplayMonitors(IntPtr dc,IntPtr clip,MonitorVisitor visit,IntPtr data);
    [DllImport("user32.dll")] static extern bool EnumWindows(Visitor visit,IntPtr data);
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr window,out int pid);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr window);
    [DllImport("user32.dll")] static extern bool IsIconic(IntPtr window);
    [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr window,out Rect bounds);
    [DllImport("user32.dll",CharSet=CharSet.Unicode)] static extern int GetClassName(IntPtr window,StringBuilder name,int length);
    [DllImport("user32.dll")] static extern IntPtr SetThreadDpiAwarenessContext(IntPtr context);
    [DllImport("dwmapi.dll")] static extern int DwmGetWindowAttribute(IntPtr window,int attribute,out int value,int size);
    internal static bool Covers(Rect window,Rect screen){
        return window.left<=screen.left && window.top<=screen.top &&
            window.right>=screen.right && window.bottom>=screen.bottom;
    }

    [DataContract] sealed class Settings {
        [DataMember] public string[] games {get;set;}
    }
    static HashSet<string> Games(){
        var games=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        using(var key=Registry.CurrentUser.OpenSubKey(@"Software\TechLoungeTweaks")){
            if(key==null)return games;
            string raw=(string)key.GetValue("PlaySettings","{}",RegistryValueOptions.DoNotExpandEnvironmentNames);
            if(raw.Length>16384)throw new InvalidDataException();
            using(var stream=new MemoryStream(Encoding.UTF8.GetBytes(raw))){
                var options=(Settings)new DataContractJsonSerializer(typeof(Settings)).ReadObject(stream);
                if(options.games!=null){
                    if(options.games.Length>40)throw new InvalidDataException();
                    foreach(string name in options.games){
                        if(String.IsNullOrEmpty(name)||Path.GetFileName(name)!=name)throw new InvalidDataException();
                        games.Add(name);
                    }
                }
            }
        }
        return games;
    }
    internal static bool SafeApp(string image,HashSet<string> games,bool foreground){
        if(String.IsNullOrEmpty(image) || games.Contains(Path.GetFileName(image)))return false;
        foreach(string part in new[]{@"\steamapps\",@"\XboxGames\",@"\Epic Games\",@"\GOG Games\",@"\Games\",@"\Riot Games\"})
            if(image.IndexOf(part,StringComparison.OrdinalIgnoreCase)>=0)return false;
        // Windowed games need not set a shell notification flag. Don't guess about an
        // unfamiliar foreground application. Wait for the user to return to Explorer.
        return !foreground || String.Equals(image,Path.Combine(Environment.GetFolderPath(
            Environment.SpecialFolder.Windows),"explorer.exe"),StringComparison.OrdinalIgnoreCase);
    }
    internal static bool DesktopSafe(int session){
        IntPtr active=GetForegroundWindow();
        if(active==IntPtr.Zero)return false;
        var games=Games();
        // Same physical pixel coordinates for every monitor, including negative origins.
        IntPtr old=SetThreadDpiAwarenessContext(new IntPtr(-4));
        if(old==IntPtr.Zero)return false;
        try{
            var screens=new List<Rect>();
            if(!EnumDisplayMonitors(IntPtr.Zero,IntPtr.Zero,delegate(IntPtr m,IntPtr dc,ref Rect area,IntPtr d){
                if(area.right<=area.left || area.bottom<=area.top)return false;
                screens.Add(area);return true;
            },IntPtr.Zero) || screens.Count==0)return false;
            bool found=false;
            return EnumWindows((window,data)=>{
                try{
                    if(!IsWindowVisible(window) || IsIconic(window))return true;
                    int cloaked,pid;
                    if(DwmGetWindowAttribute(window,14,out cloaked,4)!=0)return false;
                    if(cloaked!=0)return true;
                    if(GetWindowThreadProcessId(window,out pid)==0)return false;
                    string image;
                    using(var handle=MemoryNative.Open(pid,false))image=MemoryNative.Image(handle,pid,session);
                    if(!SafeApp(image,games,window==active))return false;
                    if(window==active)found=true;
                    Rect bounds;
                    if(!GetWindowRect(window,out bounds))return false;
                    if(!screens.Exists(screen=>Covers(bounds,screen)))return true;
                    var name=new StringBuilder(256);
                    // Explorer's actual wallpaper windows span the desktop.
                    return SafeApp(image,games,true) && GetClassName(window,name,name.Capacity)>0 &&
                        (name.ToString()=="Progman" || name.ToString()=="WorkerW");
                }catch(Exception){return false;}
            },IntPtr.Zero) && found && GetForegroundWindow()==active;
        }finally{SetThreadDpiAwarenessContext(old);}
    }
}
}
