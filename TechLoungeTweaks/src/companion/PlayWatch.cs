using Microsoft.Win32;
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Runtime.InteropServices;
using System.Threading;

namespace TechLounge {
// Read-only registry checks run in the unelevated companion. No dashboard worker.
sealed class PlayWatch : IDisposable {
    [DllImport("shell32.dll")] static extern int SHQueryUserNotificationState(out int state);
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr window,out int pid);
    internal sealed class Options {
        public bool monitor=true, defer=true;
        public string[] games=new string[0], apps=new string[0];
    }
    internal sealed class Field {
        public string key {get;set;}
        public string path {get;set;}
        public string name {get;set;}
        public bool machine {get;set;}
        public object expected {get;set;}
        internal bool Matches(){
            using(var root=(machine?Registry.LocalMachine:Registry.CurrentUser).OpenSubKey(path)){
                object value=root==null?null:root.GetValue(name,null,RegistryValueOptions.DoNotExpandEnvironmentNames);
                if(value==null || expected==null)return value==null && expected==null;
                if(value is int && (expected is int || expected is long))
                    return unchecked((uint)(int)value)==Convert.ToInt64(expected);
                return value is string && root.GetValueKind(name)==RegistryValueKind.String && value.Equals(expected);
            }
        }
    }
    static readonly string[] Allowed={"OneDrive","Dropbox","GoogleDriveFS","qbittorrent","Syncthing","Everything"};
    readonly Dictionary<int,Process> changed=new Dictionary<int,Process>();
    readonly HashSet<int> overridden=new HashSet<int>();
    readonly Timer timer;
    readonly Action<int> alert;
    readonly object gate=new object();
    readonly EventWaitHandle reload;
    readonly RegisteredWaitHandle listener;
    bool stopped;
    DateTime next;
    string last="";
    internal PlayWatch(Action<int> alert){
        this.alert=alert;
        timer=new Timer(Tick,null,Timeout.Infinite,Timeout.Infinite);
        reload=new EventWaitHandle(false,EventResetMode.AutoReset,"Local\\TechLoungePlay-"+Program.Sid);
        listener=ThreadPool.RegisterWaitForSingleObject(reload,(s,t)=>{
            lock(gate)if(!stopped){next=DateTime.MinValue;timer.Change(0,Timeout.Infinite);}
        },null,Timeout.Infinite,false);
        timer.Change(15000,Timeout.Infinite);
    }
    static Options Read(){
        try{
            var raw=Program.Setting("PlaySettings","{}");
            if(raw.Length<16384){
                var o=Program.Json.Deserialize<Options>(raw);
                if(o!=null&&o.games!=null&&o.games.Length<=40&&o.apps!=null&&o.apps.Length<=Allowed.Length)return o;
            }
        }catch(Exception){}
        return new Options();
    }
    internal static bool ShouldDefer(Options options,int state,string exe){
        return options.defer && (state==3 || (exe!=null && options.games.Contains(exe,StringComparer.OrdinalIgnoreCase)));
    }
    static string Foreground(Options options){
        if(options.games.Length==0)return null;
        try{
            int pid;
            GetWindowThreadProcessId(GetForegroundWindow(),out pid);
            if(pid!=0)using(var process=Process.GetProcessById(pid))return process.ProcessName+".exe";
        }catch(Exception){}
        return null;
    }
    static int State(){
        int state;
        return SHQueryUserNotificationState(out state)==0?state:0;
    }
    internal static bool Defer(){
        var options=Read();
        return ShouldDefer(options,State(),Foreground(options));
    }
    internal static bool AllowedApp(string name){return Allowed.Contains(name);}
    internal static bool Lower(Process process){
        if(process.Handle==IntPtr.Zero || process.PriorityClass!=ProcessPriorityClass.Normal)return false;
        process.PriorityClass=ProcessPriorityClass.BelowNormal;
        return true;
    }
    internal static void Restore(Process process){
        process.Refresh();
        if(!process.HasExited && process.PriorityClass==ProcessPriorityClass.BelowNormal)
            process.PriorityClass=ProcessPriorityClass.Normal;
    }
    void Adjust(string[] selected){
        foreach(var item in changed.ToArray()){
            Process p=item.Value;
            try{
                p.Refresh();
                if(!p.HasExited){
                    if(p.PriorityClass!=ProcessPriorityClass.BelowNormal)overridden.Add(p.Id);
                    else if(selected.Contains(p.ProcessName,StringComparer.OrdinalIgnoreCase))continue;
                    else Restore(p);
                }
            }catch(Exception){continue;} // Retain the handle and retry after a transient failure.
            p.Dispose();
            changed.Remove(item.Key);
        }
        if(selected.Length==0){overridden.Clear();return;}
        // Drop overrides for apps that have exited during a long game. Avoid retaining
        // dead PIDs or applying stale exclusions to future app launches.
        var liveOverrides=overridden.Count==0?null:new HashSet<int>();
        using(var current=Process.GetCurrentProcess()){
            foreach(string name in selected.Where(AllowedApp)){
                foreach(Process p in Process.GetProcessesByName(name)){
                    bool keep=false;
                    try{
                        if(changed.ContainsKey(p.Id)||p.SessionId!=current.SessionId)continue;
                        if(overridden.Contains(p.Id)){liveOverrides.Add(p.Id);continue;}
                        // Keep the original process handle so PID reuse cannot redirect restoration.
                        if(!Lower(p))continue;
                        changed.Add(p.Id,p);
                        keep=true;
                    }catch(Exception){}finally{if(!keep)p.Dispose();}
                }
            }
        }
        if(liveOverrides!=null)overridden.IntersectWith(liveOverrides);
    }
    internal static string[] Conflicts(string raw){
        if(raw.Length>131072)return new string[0];
        var fields=Program.Json.Deserialize<Field[]>(raw);
        var issues=new HashSet<string>();
        foreach(var field in fields){
            try{
                if(!field.Matches())issues.Add(field.key);
            }catch(UnauthorizedAccessException){issues.Add(field.key);}
            catch(System.Security.SecurityException){issues.Add(field.key);}
            catch(System.IO.IOException){issues.Add(field.key);}
        }
        return issues.OrderBy(k=>k).ToArray();
    }
    void Tick(object ignored){
        lock(gate){
            if(stopped)return;
            int delay=300000;
            try{
                var options=Read();
                string exe=Foreground(options);
                if(options.apps.Length>0 && options.games.Length>0)delay=3000;
                var targets=exe!=null&&options.games.Contains(exe,StringComparer.OrdinalIgnoreCase)
                    ?options.apps.Where(name=>!String.Equals(name+".exe",exe,StringComparison.OrdinalIgnoreCase)).ToArray()
                    :new string[0];
                Adjust(targets);
                if(!options.monitor){last="";if(options.apps.Length==0)delay=Timeout.Infinite;return;}
                if(DateTime.UtcNow<next)return;
                if(ShouldDefer(options,State(),exe)){delay=Math.Min(delay,60000);return;}
                var issues=Conflicts(Program.Setting("WatchFields","[]"));
                string signature=String.Join(",",issues);
                if(signature!=last && issues.Length>0)alert(issues.Length);
                last=signature;
                next=DateTime.UtcNow.AddMinutes(5);
            }catch(Exception){delay=60000;}
            finally{timer.Change(changed.Count>0?3000:delay,Timeout.Infinite);}
        }
    }
    public void Dispose(){
        lock(gate){
            stopped=true;
            listener.Unregister(null);
            reload.Dispose();
            timer.Dispose();
            Adjust(new string[0]);
            foreach(var p in changed.Values)p.Dispose();
            changed.Clear();
        }
    }
}
}
