using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Security.Cryptography;
using System.Windows.Forms;
using TechLoungeMemory;
namespace TechLounge {
static class CompanionChecks {
    static void CheckPlayWatch(){
        var options=Program.Json.Deserialize<PlayWatch.Options>("{\"games\":[\"cs2.exe\"],\"defer\":true}");
        if(!options.monitor || !PlayWatch.ShouldDefer(options,5,"CS2.exe") || !PlayWatch.ShouldDefer(options,3,null)
            || PlayWatch.ShouldDefer(options,5,"cs2.exe.bak"))throw new Exception("Game detection mismatch");
        options.defer=false;
        if(PlayWatch.ShouldDefer(options,3,"cs2.exe"))throw new Exception("Opt-out ignored");
        foreach(string app in new[]{"Discord","obs64","Steam","explorer","NVIDIA Share","javaw"})
            if(PlayWatch.AllowedApp(app))throw new Exception("Protected app selectable");
        if(!PlayWatch.AllowedApp("OneDrive"))throw new Exception("Expected background app missing");
        string path=@"Software\TLT-Test-"+Guid.NewGuid().ToString("N");
        try{
            using(var key=Microsoft.Win32.Registry.CurrentUser.CreateSubKey(path)){
                key.SetValue("v",-1);
                var raw=Program.Json.Serialize(new[]{new {key="unsigned",path=path,name="v",expected=4294967295L},
                    new {key="changed",path=path,name="v",expected=5L}});
                var result=PlayWatch.Conflicts(raw);
                if(result.Length!=1||result[0]!="changed"||(int)key.GetValue("v")!=-1)throw new Exception("Conflict check modified or misread a value");
            }
        }finally{Microsoft.Win32.Registry.CurrentUser.DeleteSubKey(path,false);}
        // Only change this disposable test process, never a user's app.
        using(var p=Process.GetCurrentProcess()){
            var previous=p.PriorityClass;
            try{
                p.PriorityClass=ProcessPriorityClass.Normal;
                if(!PlayWatch.Lower(p) || p.PriorityClass!=ProcessPriorityClass.BelowNormal)throw new Exception("Priority not lowered");
                PlayWatch.Restore(p);
                if(p.PriorityClass!=ProcessPriorityClass.Normal)throw new Exception("Priority not restored");
                p.PriorityClass=ProcessPriorityClass.Idle;
                PlayWatch.Restore(p);
                if(p.PriorityClass!=ProcessPriorityClass.Idle||PlayWatch.Lower(p))throw new Exception("External priority overwritten");
            }finally{p.PriorityClass=previous;}
        }
    }
    [STAThread] static int Main(string[] args){
        PopupDpi.Enable();
        try {CheckPlayWatch();CheckSpeedHistory();CheckRestoreHistory();CheckTempNotice();CheckMemory();CheckDashboardLaunch();CheckUpdateBoundaries();CheckDriverLinks();CheckDriverAlerts();CheckPopupScaling();CheckButtonPainting();CheckButtonColours();CheckThemeIcons();}catch(Exception ex){File.WriteAllText(args[0],"FAIL: "+ex);return 1;}
        Application.EnableVisualStyles();int code=1;var watch=Stopwatch.StartNew();
        using(var tray=new Tray(false,connectToShell:false))using(var timer=new Timer{Interval=100}){
            foreach(string field in new[]{"icon","quit","apply","reopen","exitWindows","updateTimer","driverWatch","hardwareWatch"})
                if(typeof(Tray).GetField(field,BindingFlags.Instance|BindingFlags.NonPublic).GetValue(tray)!=null)
                    throw new Exception("Background check attached to "+field);
            tray.Run("plans",null,false);
            timer.Tick+=(s,e)=>{
                Job job=tray.Jobs["plans"];
                if(job.Running && watch.Elapsed.TotalSeconds<60)return;
                try {
                    if(job.Result==null||!job.Result.ContainsKey("plans"))throw new Exception(job.Message??"No worker result");
                    var plans=(System.Collections.IList)job.Result["plans"];
                    if(plans.Count==0)throw new Exception("No power plans returned");
                    bool active=false;foreach(var raw in plans){var plan=(Dictionary<string,object>)raw;if(Convert.ToBoolean(plan["active"]))active=true;}
                    if(!active)throw new Exception("No active plan returned");
                    var saved=job.Result;
                    for(int n=0;n<4;n++)using(var popup=new Popup(tray)){
                        popup.CreateControl();popup.Render();
                        using(var bitmap=new System.Drawing.Bitmap(popup.Width,popup.Height))popup.DrawToBitmap(bitmap,popup.ClientRectangle);
                    }
                    if(tray.Jobs["plans"].Result!=saved)throw new Exception("Popup disposal lost the completed job");
                    File.WriteAllText(args[0],"PASS: automatic GPU status, download progress, button repaint and clipping, trusted update URLs, checksums and installer extraction. Tray returned "+plans.Count+" real plans, including the active plan. Elapsed: "+watch.Elapsed.TotalSeconds.ToString("F2")+" seconds.");code=0;
                }catch(Exception ex){File.WriteAllText(args[0],"FAIL: "+ex.ToString());}
                timer.Stop();Application.ExitThread();
            };
            timer.Start();Application.Run(tray);
        }return code;
    }
    static TrayReading HomeTile(Popup popup,string route){
        foreach(Control panel in popup.Controls)foreach(Control child in panel.Controls)
            if(child is TrayReadings)foreach(TrayReading item in child.Controls)if(item.Route==route)return item;
        throw new Exception("Missing Home reading for "+route);
    }
    static void CheckSpeedHistory(){
        using(var tray=new Tray(true)){
            var snapshot=new Dictionary<string,object>{{"download_mbps",813.45},{"upload_mbps",90.2},{"idle_ms",8},{"grade","A+"}};
            foreach(var raw in new[]{"","{","[]","null",Program.Json.Serialize(snapshot)})tray.RestoreSpeedTest(raw);
            snapshot["tested_at_ms"]=DateTimeOffset.UtcNow.AddDays(1).ToUnixTimeMilliseconds();
            tray.RestoreSpeedTest(Program.Json.Serialize(snapshot));
            if(tray.Jobs.ContainsKey("connection"))throw new Exception("Invalid or future result accepted");
            var when=DateTimeOffset.UtcNow.AddDays(-1);
            snapshot["tested_at_ms"]=when.ToUnixTimeMilliseconds();
            string saved=Program.Json.Serialize(snapshot);
            tray.RestoreSpeedTest(saved);
            var last=tray.LastSpeedTest;
            if(last==null||last.Completed!=DateTimeOffset.FromUnixTimeMilliseconds((long)snapshot["tested_at_ms"]).LocalDateTime)
                throw new Exception("Saved speed test date lost");
            using(var popup=new Popup(tray)){
                tray.Window=popup;
                var tile=HomeTile(popup,"connection");
                string expected=TrayMetricCard.Number(813.45,true)+" Mbps";
                if(tile.Text!="Last test"||tile.Value!=expected)throw new Exception("Missing speed after reopening");
                foreach(var reply in new[]{
                    new Dictionary<string,object>{{"error","Interrupted"}},
                    new Dictionary<string,object>{{"download_mbps",42},{"upload_error","Offline"}}
                }){
                    var attempt=tray.Jobs["connection"]=new Job{Running=true,Result=snapshot};
                    tray.RestoreSpeedTest(saved);
                    tray.RefreshJob("connection");
                    if(!tile.Busy||tray.Jobs["connection"]!=attempt)throw new Exception("Reopening interrupted a live test");
                    tray.FinishJob("connection",attempt,reply);
                    if(tile.Busy||tile.Value!=expected||tray.LastSpeedTest!=last)throw new Exception("Incomplete test replaced a good result");
                    tray.RestoreSpeedTest(saved);
                    if(tray.Jobs["connection"]!=last)throw new Exception("Previous result lost after a failed test");
                }
                snapshot["download_mbps"]=1200;
                tray.FinishJob("connection",tray.Jobs["connection"]=new Job(),snapshot);
                tray.RestoreSpeedTest(saved);
                if(tile.Value!="1200 Mbps"||tray.Jobs["connection"]==last)throw new Exception("Newer reading lost");
            }
        }
    }
    static void CheckRestoreHistory(){
        using(var tray=new Tray(true)){
            var history=tray.RestorePoints;
            var old=new DateTime(2020,12,12,0,22,36,DateTimeKind.Local).ToUniversalTime();
            history.Remember(DateTime.UtcNow.AddDays(1));
            if(history.HasSave)throw new Exception("Accepted a future save");
            history.Remember(old);
            history.Unavailable=true;
            using(var popup=new Popup(tray)){
                tray.Window=popup;
                var tile=HomeTile(popup,"restore");
                if(tile.Value!="12 Dec 2020"||history.Caption!="Last saved 12 Dec 2020 at 12:22 AM")
                    throw new Exception("Saved point missing on a fresh Home page");
                foreach(var reply in new[]{
                    new Dictionary<string,object>{{"ok",true},{"created",false}},
                    new Dictionary<string,object>{{"ok",true}},
                    new Dictionary<string,object>{{"error","Cancelled"}}
                }){
                    var attempt=tray.Jobs["restore"]=new Job{Running=true};
                    tray.RefreshJob("restore");
                    if(!tile.Busy||tile.Value!="Saving…")throw new Exception("Restore progress missing");
                    tray.FinishJob("restore",attempt,reply);
                    if(tile.Busy||tile.Value!="12 Dec 2020")throw new Exception("Unconfirmed attempt replaced a real save");
                }
                var success=tray.Jobs["restore"]=new Job();
                tray.FinishJob("restore",success,new Dictionary<string,object>{{"ok",true},{"created",true}});
                history.Remember(old);
                string expected=success.Completed.ToString("hh:mm tt",System.Globalization.CultureInfo.InvariantCulture);
                if(tile.Value!=expected||history.Summary!=expected)throw new Exception("Latest confirmed save lost");
            }
        }
    }
    static void CheckTempNotice(){
        var data=new Dictionary<string,object>{{"files",1L},{"skipped",95}};
        if(TempNotice.Message(data)!="1 temporary file cleared")throw new Exception("Wrong file count");
        data["files"]=0L;
        if(TempNotice.Message(data)!="0 temporary files cleared")throw new Exception("Wrong empty cleanup message");
        data["files"]=27L;
        using(var notice=new TempNotice(TempNotice.Message(data))){
            if(notice.Text!="27 temporary files cleared" || notice.ShowInTaskbar ||
                notice.FormBorderStyle!=FormBorderStyle.None || notice.Controls.Count!=0)
                throw new Exception("Expected a compact result without a prompt");
            using(var bitmap=new Bitmap(notice.Width,notice.Height))notice.DrawToBitmap(bitmap,notice.ClientRectangle);
        }
        if(TempNotice.Message(new Dictionary<string,object>{{"error","denied"}}).Contains("cleared"))
            throw new Exception("A failure cannot claim a successful cleanup");
    }

    static void CheckMemoryApproval(){
        foreach(bool setup in new[]{true,false}){
            var action=setup?ReduceMemory.Action.InstallAndTrim:ReduceMemory.Action.Trim;
            foreach(var area in new[]{new Rectangle(-390,0,390,760),new Rectangle(0,0,1366,728),new Rectangle(0,0,3840,2160)}){
                foreach(float dpi in new[]{1f,1.25f,1.5f,2f,3f}){
                    using(var form=new MemoryApproval(action,dpi,area)){
                        if(!area.Contains(form.Bounds) || form.Visible || form.DialogResult!=DialogResult.None ||
                           form.AcceptButton.DialogResult!=DialogResult.OK || form.CancelButton.DialogResult!=DialogResult.Cancel)
                            throw new Exception("Invalid memory confirmation layout or button behaviour");
                        string text=form.AccessibleDescription;
                        if(text.Contains("Windows PowerShell")!=setup || text.Contains("DwmCheck.exe")==setup ||
                           text.Contains("Unknown publisher")==setup || text.Contains("Microsoft")!=setup)
                            throw new Exception("Wrong elevation target described");
                        using(var bitmap=new Bitmap(form.Width,form.Height))form.DrawToBitmap(bitmap,form.ClientRectangle);
                        foreach(Control line in form.Controls){
                            if(!form.ClientRectangle.Contains(line.Bounds))throw new Exception("Clipped confirmation control");
                            foreach(Control other in form.Controls)
                                if(other!=line && other.Bounds.IntersectsWith(line.Bounds))throw new Exception("Overlapping confirmation controls");
                        }
                    }
                }
            }
        }
        using(var original=Assembly.GetExecutingAssembly().GetManifestResourceStream("DwmHelper")){
            var bytes=new byte[original.Length];
            if(original.Read(bytes,0,bytes.Length)!=bytes.Length)throw new Exception("Short memory helper resource");
            using(var same=new MemoryStream(bytes))
                if(!MemorySetup.MatchesBundle(same))throw new Exception("Good helper rejected");
            bytes[bytes.Length-1]^=1;
            using(var changed=new MemoryStream(bytes))
                if(MemorySetup.MatchesBundle(changed))throw new Exception("Changed helper accepted");
        }
        if(ReduceMemory.AdminAction((ReduceMemory.Action)99)!=87)throw new Exception("Unexpected manual action accepted");
    }

    static void CheckMemory(){
        CheckMemoryApproval();
        foreach(bool silent in new[]{true,false})foreach(bool update in new[]{true,false}){
            if(!MemorySetup.CanProvision(true,silent,update) ||
               MemorySetup.CanProvision(false,silent,update)!=( !silent && !update))
                throw new Exception("Background update would ask for elevation");
        }
        using(var resource=Assembly.GetExecutingAssembly().GetManifestResourceStream("DwmHelper")){
            if(resource==null || resource.ReadByte()!='M' || resource.ReadByte()!='Z')
                throw new Exception("Desktop launcher lacks its own DWM setup payload");
        }
        var blocked=Path.Combine(Path.GetTempPath(),"TLT ' "+Guid.NewGuid().ToString("N")+".bin");
        try{
            File.WriteAllText(blocked,"untrusted transfer");
            string wrong=new string('0',64);
            var request=MemorySetup.Command(blocked,wrong,true,false);
            if(!request.UseShellExecute || request.Verb!="runas" ||
                request.FileName!=Path.Combine(Environment.SystemDirectory,@"WindowsPowerShell\v1.0\powershell.exe") ||
                request.Arguments.Contains(blocked))throw new Exception("Unsafe manual setup command");
            var check=MemorySetup.Command(blocked,wrong,false,true);
            if(check.UseShellExecute || check.Verb!="" || !check.CreateNoWindow)
                throw new Exception("Elevated update prompted again");
            using(var child=Process.Start(check)){
                if(!child.WaitForExit(10000) || child.ExitCode!=13)throw new Exception("Modified DWM helper not rejected");
            }
        }finally{File.Delete(blocked);}
        if(!DwmCheck.DefaultOn(null,null) || !DwmCheck.DefaultOn(1,true) ||
           DwmCheck.DefaultOn(0,null) || DwmCheck.DefaultOn(1,false) || DwmCheck.DefaultOn(null,false) ||
           DwmCheck.DefaultOn("1",null))throw new Exception("Automatic DWM setup defaults");
        const long limit=512L*1048576;
        var cooldown=TimeSpan.FromMinutes(30);
        var monitor=new IdleSafety.Rect{left=-2560,top=-240,right=0,bottom=1200};
        for(int i=-1;i<=1;i++){
            var window=monitor;window.bottom+=i;
            if(IdleSafety.Covers(window,monitor)!=(i>=0) ||
               IdleSafety.Ready(limit+i,60000,5,cooldown)!=(i>=0) ||
               IdleSafety.Ready(limit,(uint)(60000+i),5,cooldown)!=(i>=0) ||
               IdleSafety.Ready(limit,60000,5,cooldown+TimeSpan.FromTicks(i))!=(i>=0) ||
               IdleSafety.Pressure(1000000,(ulong)(150000+i))!=(i<=0))
                throw new Exception("Idle threshold mismatch");
        }
        for(int i=0;i<=7;i++)
            if(IdleSafety.Ready(limit,60000,i,cooldown)!=(i==5))
                throw new Exception("Fullscreen/notification gate mismatch");
        if(IdleSafety.Pressure(0,0)||IdleSafety.Pressure(100,101)||!IdleSafety.Pressure(100,0)||
           IdleSafety.Pressure(101,16)||!IdleSafety.Pressure(101,15)||
           IdleSafety.Ready(limit,uint.MaxValue,5,cooldown))throw new Exception("Unverified idle state");
        var games=new HashSet<string>(StringComparer.OrdinalIgnoreCase){"Sample.exe"};
        if(IdleSafety.SafeApp(null,games,false) || IdleSafety.SafeApp(@"D:\Tools\SAMPLE.EXE",games,false) ||
           IdleSafety.SafeApp(@"D:\SteamApps\common\test.exe",games,false) ||
           IdleSafety.SafeApp(@"D:\unclassified.exe",games,true) ||
           !IdleSafety.SafeApp(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows),"explorer.exe"),games,true))
            throw new Exception("Game safeguards");
        string stamp=Path.Combine(Path.GetTempPath(),Guid.NewGuid().ToString("N"));
        try{
            var now=DateTime.UtcNow;
            if(!DwmCheck.Reserve(stamp,now)||DwmCheck.Reserve(stamp,now.AddDays(-1))||
                DwmCheck.Reserve(stamp,now+cooldown-TimeSpan.FromTicks(1))||
                !DwmCheck.Reserve(stamp,now+cooldown)||!DwmCheck.Reserve(stamp,now+cooldown+cooldown+TimeSpan.FromTicks(1))||
                new FileInfo(stamp).Length!=8)throw new Exception("Attempt cooldown did not persist");
            File.WriteAllText(stamp,"bad");
            if(DwmCheck.Reserve(stamp,now))throw new Exception("Corrupt timestamp accepted");
            using(var locked=File.Open(stamp,FileMode.Open,FileAccess.ReadWrite,FileShare.None)){
                try{DwmCheck.Reserve(stamp,now);throw new Exception("Ignored locked cooldown");}
                catch(IOException){}
            }
            try{MemoryNative.RequireProtected(new FileInfo(stamp));throw new Exception("Writable helper allowed");}
            catch(UnauthorizedAccessException){}
        }finally{File.Delete(stamp);}
        var ram=MemoryNative.Sample();
        if(!ram.Available.HasValue || ram.Available+ram.Used!=(long)ram.total)throw new Exception("Missing physical RAM");
        foreach(var example in new Dictionary<long,string>{
            {-1,"0 MB RAM freed"},{0,"0 MB RAM freed"},{1,"0 MB RAM freed"},
            {999999,"0 MB RAM freed"},{1000000,"1 MB RAM freed"},{1000001,"1 MB RAM freed"},
            {333000000,"333 MB RAM freed"},{999000000,"999 MB RAM freed"},{999999999,"999 MB RAM freed"},
            {1000000000,"1 GB RAM freed"},{1000000001,"1 GB RAM freed"},
            {1001000000,"1 GB RAM freed"},{1500000000,1.5.ToString("0.#")+" GB RAM freed"}
        }){
            string result=ReduceMemory.Result(21000000000L,21000000000L+example.Key,5,2);
            if(result!=example.Value)throw new Exception("Wrong memory receipt: "+result);
        }
        if(ReduceMemory.Result(null,null,1223,0)!="Cancelled" ||
           ReduceMemory.Result(null,500,0,1)!="RAM reading unavailable" ||
           ReduceMemory.Result(100,5000000,5,0)!="Couldn’t reduce memory")
            throw new Exception("Missing readings or failed action claimed a saving");
        if(!MemoryNative.IsDwm(Path.Combine(Environment.SystemDirectory,"dwm.exe")) ||
            MemoryNative.IsDwm(Path.Combine(Program.Here,"dwm.exe")) ||
            ReduceMemory.Eligible(@"D:\Apps\dwm.exe","me","me") ||
            ReduceMemory.Eligible(@"D:\Apps\Test.exe","other","me") ||
            !ReduceMemory.Eligible(@"D:\Apps\Test.exe","me","me"))throw new Exception("Memory target mismatch");
        using(var me=Process.GetCurrentProcess())
        using(var handle=MemoryNative.Open(me.Id)){
            if(MemoryNative.Image(handle,me.Id,me.SessionId+1)!=null ||
                MemoryNative.Image(handle,me.Id,me.SessionId)==null ||
                MemoryNative.Owner(handle)!=Program.Sid || MemoryNative.Trim(handle)!=0)
                throw new Exception("Failed disposable app trim or session filter");
        }
        using(var notice=new TempNotice(ReduceMemory.Result(0,333000000,5,8)))
        using(var bitmap=new Bitmap(notice.Width,notice.Height)){
            notice.DrawToBitmap(bitmap,notice.ClientRectangle);
            if(notice.ShowInTaskbar || notice.Text!="333 MB RAM freed")throw new Exception("Memory receipt layout");
        }
    }
    static void CheckDashboardLaunch(){
        var file=Path.Combine(Program.Here,"TechLoungeTweaks.exe");
        var launch=Dashboard.Launch(file,false);
        if(Dashboard.Launch(file,false,true).Arguments!="--inspect")
            throw new Exception("Hardware inspector launch lost its route");
        if(Dashboard.Launch(file,false,true,"History").Arguments!="--inspect --history" ||
           Dashboard.Launch(file,false,true,"Settings").Arguments!="--inspect --settings" ||
           Dashboard.Launch(file,false,true,"--other").Arguments!="--inspect")throw new Exception("Inspector routes");
        HardwareWatch.Callback handler=(a,b,c,d,e)=>0;
        var handle=HardwareWatch.Subscribe(handler);
        if(handle==IntPtr.Zero)throw new Exception("PnP notification registration failed");
        HardwareWatch.Unsubscribe(handle);
        GC.KeepAlive(handler);
        if(launch.FileName!=file || launch.Arguments!="" || launch.WorkingDirectory!=Program.Here ||
           !launch.UseShellExecute || launch.Verb!="runas" || Dashboard.Launch(file,true).Arguments!="--updates")
            throw new Exception("Dashboard launch must request Windows permission directly");
        if(Dashboard.Find(Path.Combine(Program.Here,"other","TechLoungeTweaks.exe"))!=IntPtr.Zero)
            throw new Exception("Matched a dashboard from a different installation");
    }

    static void CheckDriverLinks(){
        foreach(string bad in new[]{"http://www.nvidia.com/a", "https://nvidia.com.evil.test/a", "https://user@nvidia.com/a", "https://nvidia.com:444/a", "file:///C:/driver.exe"})
            if(DriverLinks.IsOfficial(bad,"NVIDIA"))throw new Exception("Unsafe GPU link accepted: "+bad);
        if(!DriverLinks.IsOfficial("https://us.download.nvidia.com/Windows/test.exe","NVIDIA"))throw new Exception("Official NVIDIA download rejected");
        foreach(string vendor in new[]{"NVIDIA","AMD","Intel"})if(!DriverLinks.IsOfficial(DriverLinks.SupportPage(vendor),vendor))throw new Exception("Official support link rejected");
        if(DriverLinks.IsOfficial("https://www.nvidia.com/a","AMD"))throw new Exception("Wrong vendor link accepted");
    }
    static void CheckPopupScaling(){
        var flags=BindingFlags.Instance|BindingFlags.NonPublic;
        using(var tray=new Tray(true))using(var popup=new Popup(tray)){
            popup.CreateControl();
            var open=(GlassButton)typeof(Popup).GetField("openFooter",flags).GetValue(popup);
            popup.ShowOpening(true);
            popup.Render();
            if(!open.Busy || open.Text!="Opening…" || open.LeadingIcon!="refresh")
                throw new Exception("Dashboard launch feedback was lost on refresh");
            popup.ShowOpening(false);
            if(open.Busy || open.Text!="Open app" || open.LeadingIcon!="")
                throw new Exception("Dashboard launch feedback did not reset");
            foreach(int dpi in new[]{96,120,144,192,240}){
                var message=Message.Create(popup.Handle,0x02E0,new IntPtr(dpi|(dpi<<16)),IntPtr.Zero);
                typeof(Popup).GetMethod("WndProc",flags).Invoke(popup,new object[]{message});
                int expected=Math.Min((int)Math.Round(Popup.TrayWidth*dpi/96.0),Screen.FromHandle(popup.Handle).WorkingArea.Width-(int)Math.Round(28*dpi/96.0));
                if(popup.ClientSize.Width!=expected)throw new Exception("DPI width mismatch at "+dpi);
                var footer=(Control)typeof(Popup).GetField("openFooter",flags).GetValue(popup);
                if(footer.Bottom>popup.ClientSize.Height||footer.Top<0)throw new Exception("Footer outside viewport at "+dpi);
                foreach(Control chrome in popup.Controls){
                    if(chrome is Button&&chrome.Text!=""&&chrome.Top<popup.Pixels(108))throw new Exception("Unexpected action in the tray header");
                    if(chrome is Label&&chrome.Right>popup.ClientSize.Width-popup.Pixels(20))throw new Exception("Header exceeds its margin at "+dpi);
                }
                var content=(Control)typeof(Popup).GetField("body",flags).GetValue(popup);
                foreach(Control action in content.Controls)if(action.Text=="Speed test"&&action.Width!=content.ClientSize.Width)throw new Exception("Action width not rebuilt at "+dpi);
                using(var bitmap=new Bitmap(popup.Width,popup.Height)){popup.DrawToBitmap(bitmap,popup.ClientRectangle);}
                var navigate=typeof(Popup).GetMethod("Open",flags);
                var secondary=(Control)typeof(Popup).GetField("secondaryFooter",flags).GetValue(popup);
                navigate.Invoke(popup,new object[]{"connection"});
                if(secondary.Text!="Servers"||secondary.Right>=footer.Left||footer.Text!="Start test")
                    throw new Exception("Missing server choice at "+dpi);
                navigate.Invoke(popup,new object[]{"servers"});
                if(secondary.Text!="Cancel"||footer.Text!="Use built-in servers"||tray.Jobs.ContainsKey("connection"))
                    throw new Exception("Opening server settings started a test or lost the default at "+dpi);
                tray.Window=popup;
                tray.Jobs["speed-servers"]=new Job{Result=Program.Json.Deserialize<Dictionary<string,object>>(
                    "{\"servers\":[{\"id\":65375,\"label\":\"BeFibre · Belper\"},{\"id\":321,\"label\":\"Other provider\"}]}")};
                tray.RefreshJob("speed-servers");
                TextBox search=null;
                foreach(Control panel in content.Controls)foreach(Control child in panel.Controls)
                    if(child is TextBox)search=(TextBox)child;
                if(search==null)throw new Exception("Missing server search at "+dpi);
                search.Text="belPER";
                GlassButton match=null;
                foreach(Control child in content.Controls){
                    if(child.Text=="Other provider")throw new Exception("Server search did not filter");
                    if(child.Text=="BeFibre · Belper")match=child as GlassButton;
                }
                if(match==null||match.TrailingText!="#65375"||match.Bottom>content.Height)
                    throw new Exception("Missing or clipped Belper server at "+dpi);
                search.Text="98765";
                bool custom=false;
                foreach(Control child in content.Controls)
                    if(child.Text=="Use server ID"&&((GlassButton)child).TrailingText=="#98765")custom=true;
                if(!custom)throw new Exception("Could not select a server outside the list");
                tray.Jobs.Remove("speed-servers");
                navigate.Invoke(popup,new object[]{"home"});
            }
            tray.Window=popup;
            typeof(Popup).GetMethod("Open",flags).Invoke(popup,new object[]{"connection"});
            var firstStart=(Action)typeof(Popup).GetField("mainAction",flags).GetValue(popup);
            firstStart();
            var started=tray.Jobs["connection"];
            firstStart();
            if(!started.Running||started!=tray.Jobs["connection"]||open.Enabled||open.Text!="Testing…")
                throw new Exception("First start must show progress and launch only one test");
            var gpu=new Dictionary<string,object>{{"name","NVIDIA GeForce RTX 5090"},{"vendor","NVIDIA"},{"installed","581.80"},{"latest","581.94"},{"status","update"},{"url","https://us.download.nvidia.com/Windows/test.exe"}};
            foreach(string status in new[]{"update","current","unknown"}){
                gpu["status"]=status;
                using(var card=new TrayGpuCard(gpu))if(card.Green!=(status=="current"))throw new Exception("Incorrect GPU status colour: "+status);
                tray.Jobs["drivers"]=new Job{Result=new Dictionary<string,object>{{"gpus",new object[]{gpu}}}};
                typeof(Popup).GetField("page",flags).SetValue(popup,"drivers");popup.Render();
                bool download=false;
                foreach(Control control in popup.Controls)download|=control.Text=="Download driver";
                if(download!=(status=="update"))throw new Exception("Incorrect GPU update action for "+status);
            }
        }
    }
    static Bitmap PaintButton(GlassButton button,Color seed,bool clipped){
        var bitmap=new Bitmap(260,110);
        using(var graphics=Graphics.FromImage(bitmap)){
            graphics.Clear(seed);
            if(clipped){graphics.TranslateTransform(20,10);graphics.SetClip(new Rectangle(5,5,40,30));}
            var paint=typeof(GlassButton).GetMethod("OnPaint",BindingFlags.Instance|BindingFlags.NonPublic);
            // ButtonBase can skip the background callback in native WM_PAINT.
            paint.Invoke(button,new object[]{new PaintEventArgs(graphics,button.ClientRectangle)});
        }
        return bitmap;
    }
    static double Linear(byte channel){
        double s=channel/255.0;
        return s<=.04045?s/12.92:Math.Pow((s+.055)/1.055,2.4);
    }
    static double Luminance(Color pixel){
        return .2126*Linear(pixel.R)+.7152*Linear(pixel.G)+.0722*Linear(pixel.B);
    }
    static void CheckButtonColours(){
        using(var button=new GlassButton{Size=new Size(220,80),Primary=true,BackColor=TrayHeader.Surface}){
            foreach(var theme in new[]{"#2f7dff","#5865f2","#8b5cf6","#ff2d6b","#16c98a","#12b6cf","#c13049"}){
                button.Tint=ColorTranslator.FromHtml(theme);
                using(var painted=PaintButton(button,Color.Black,false)){
                    var fill=TrayPalette.Action(button.Tint);
                    var ink=TrayPalette.Ink(fill);
                    if(theme=="#2f7dff"&&(ink!=Color.White||painted.GetPixel(40,40).GetSaturation()<.85f))
                        throw new Exception("Default action lost its vivid blue fill or white label");
                    foreach(int y in new[]{5,40,74}){
                        double a=Luminance(ink)+.05,b=Luminance(painted.GetPixel(40,y))+.05;
                        if(Math.Max(a,b)/Math.Min(a,b)<4.5)throw new Exception("Low action contrast for "+theme);
                    }
                }
            }
        }
    }
    static void CheckButtonPainting(){
        using(var button=new GlassButton{Size=new Size(220,80),Text="Connection\nSpeed & latency",BackColor=Color.FromArgb(24,35,53),Tint=Color.Blue}){
            using(var magenta=PaintButton(button,Color.Magenta,false))using(var lime=PaintButton(button,Color.Lime,false)){
                for(int y=0;y<button.Height;y++)for(int x=0;x<button.Width;x++)
                    if(magenta.GetPixel(x,y)!=lime.GetPixel(x,y))throw new Exception("Button foreground paint depends on stale backing pixels");
            }
            using(var clipped=PaintButton(button,Color.Magenta,true)){
                var expected=new Rectangle(25,15,40,30);bool painted=false;
                for(int y=0;y<clipped.Height;y++)for(int x=0;x<clipped.Width;x++){
                    bool changed=clipped.GetPixel(x,y).ToArgb()!=Color.Magenta.ToArgb();
                    if(changed&&!expected.Contains(x,y))throw new Exception("Button paint escaped its translated clip");
                    painted|=changed;
                }
                if(!painted)throw new Exception("Clipped button did not paint its visible area");
            }
        }
    }
    static void CheckThemeIcons(){
        foreach(string hex in new[]{"#2f7dff","#5865f2","#8b5cf6","#ff2d6b","#16c98a","#12b6cf"}){
            var accent=ColorTranslator.FromHtml(hex);
            using(var issue=TrayGlyph.Create(accent,true,false,true))using(var bitmap=issue.ToBitmap()){
                if(bitmap.GetPixel(25,6).ToArgb()!=Color.Orange.ToArgb())throw new Exception("Missing hardware issue marker");
            }
            using(var icon=TrayGlyph.Create(accent,true,false))using(var bitmap=icon.ToBitmap()){
                if(bitmap.GetPixel(4,16).ToArgb()!=accent.ToArgb())throw new Exception("Active tray icon did not retain theme colour "+hex);
            }
        }
        using(var tray=new Tray(true))using(var popup=new Popup(tray)){
            int expectedWidth=Math.Min((int)Math.Round(Popup.TrayWidth*PopupDpi.PointerScale()),Screen.FromPoint(Cursor.Position).WorkingArea.Width-(int)Math.Round(28*PopupDpi.PointerScale()));
            if(popup.ClientSize.Width!=expectedWidth)throw new Exception("Popup physical width does not match the pointer monitor DPI");
            if(popup.AutoScaleMode!=AutoScaleMode.None)throw new Exception("Manual popup dimensions must not be scaled twice");
        }
    }
    static void CheckDriverAlerts(){
        const string name="NVIDIA GeForce RTX 5090",version="621.47";
        string link="https://us.download.nvidia.com/Windows/621.47/621.47-desktop.exe";
        if(DriverFeed.Lookup(name)==null||DriverFeed.Lookup("NVIDIA Quadro 5000")!=null
            ||DriverFeed.Lookup("NVIDIA GeForce RTX 5090 Laptop GPU")!=null)throw new Exception("Unsafe auto-detection");
        var data=new {IDS=new[]{
            new {downloadInfo=new {Version="621.40", DownloadURL=link.Replace("621.47","621.40")}},
            new {downloadInfo=new {Version="621.50", DownloadURL=link}},
            new {downloadInfo=new {Version=version, DownloadURL=link}},
            new {downloadInfo=new {Version="630.57", DownloadURL="https://nvidia.com.example.org/Windows/630.57/fake.exe"}}
        }};
        string actual;
        if(DriverFeed.Latest(Program.Json.Serialize(data),out actual)!=version||actual!=link)throw new Exception("Untrusted or stale driver selected");
        CheckRadeonAlerts();
        var prior=new DriverNotice{Card=name,Version=version,Token=Guid.NewGuid().ToString("N")};
        if(!DriverWatch.Newer(62140,prior.Number,0)||DriverWatch.Newer(0,prior.Number,0)
            ||DriverWatch.Newer(62147,prior.Number,0)||DriverWatch.Newer(62148,prior.Number,0))throw new Exception("Driver notification comparison");
        var saved=Program.Json.Deserialize<DriverNotice>(Program.Json.Serialize(prior));
        var cards=new Dictionary<string,int>{{name,62140}};
        CheckAutomaticDrivers(cards,name);
        if(DriverWatch.Newer(62140,62147,saved.Number)||!DriverWatch.Newer(62140,62148,saved.Number)
            ||!DriverWatch.Newer(62140,saved.Number,0)||!DriverWatch.Applicable(saved,cards))
            throw new Exception("Expected one reminder per start and another for a newer release");
        cards[name]=DriverFeed.InstalledNumber("32.0.16.2147");
        if(cards[name]!=62147||DriverWatch.Applicable(saved,cards))throw new Exception("Stale alert after driver installation");
        string uri=DriverToast.Download+prior.Token;
        if(!saved.Matches(uri)||saved.Matches(uri+"?url=bad")||saved.Matches(DriverToast.Download+new string('0',32)))
            throw new Exception("Unexpected activation accepted");
        string review="techloungetweaks://drivers/"+saved.Token;
        var doc=DriverToast.Content(saved);
        string toast=doc.GetXml();
        if(!saved.Matches(review)||doc.DocumentElement.GetAttribute("launch")!=review ||
            !toast.Contains("Download now")||!toast.Contains("arguments=\""+uri+"\"")||!toast.Contains("duration=\"short\"")||toast.Contains("scenario="))
            throw new Exception("Driver alert must be short and require an explicit button press");
        var sample=DriverToast.Content(saved,true);
        string key=DateTime.UtcNow.AddMinutes(1).Ticks+"|"+saved.Token;
        if(sample.DocumentElement.GetAttribute("launch")!=review || sample.GetXml().Contains("techloungetweaks://download/") ||
            !DriverToast.MatchesPreview(review,key) || DriverToast.MatchesPreview(uri,key) ||
            DriverToast.MatchesPreview(review,"0|"+saved.Token) || DriverToast.MatchesPreview(review,"") ||
            DriverToast.MatchesPreview(review+"?download=1",key))
            throw new Exception("Invalid preview activation");
        using(var tray=new Tray(true))using(var popup=new Popup(tray)){
            var checking=new Job{Running=true,Message="Checking current driver"};
            tray.Jobs["drivers"]=checking;
            using(var opened=new Popup(tray,true)){
                if(!HasLabel(opened,"GPU drivers")||!HasLabel(opened,checking.Message))
                    throw new Exception("First frame of driver review was not the driver panel");
            }
            if(tray.WaitForDriverClick(review)||!tray.WaitForDriverClick(uri))throw new Exception("Review blocked behind driver job");
            popup.ShowDrivers();
            if(tray.Jobs["drivers"]!=checking || !HasLabel(popup,"GPU drivers") || !HasLabel(popup,checking.Message))
                throw new Exception("GPU driver review did not show the current job");
            checking.Running=false;
            if(tray.WaitForDriverClick(uri))throw new Exception("Download stayed blocked after check");
        }
        saved.Token=null;
        if(saved.Matches(uri)||DriverWatch.Newer(62140,62147,saved.Number))throw new Exception("Replayed or dismissed alert");
    }
    static void CheckRadeonAlerts(){
        const string name="AMD Radeon RX 7900 XTX";
        string url=DriverFeed.Lookup(name);
        if(url!=RadeonFeed.Prefix+"radeon-rx-7000-series/amd-radeon-rx-7900-xtx.html"||
            DriverFeed.Lookup("AMD Radeon RX 7900M")!=null||DriverFeed.Lookup("AMD Radeon(TM) Graphics")!=null)
            throw new Exception("Incorrect Radeon model mapping");
        const string html="<title>AMD Radeon™ RX 7900 XTX Drivers and Downloads</title>Windows 11 - 64-Bit Edition"+
            "<p>Adrenalin 26.12.1 WHQL (Recommended)</p>"+
            "<a href=\"https://drivers.amd.com/drivers/whql-amd-software-adrenalin-edition-26.12.1-win11-b.exe\">Windows 10 - 64-Bit Edition";
        string version=RadeonFeed.Latest(url,html);
        foreach(string bad in new[]{html.Replace("7900 XTX","7900 XT"),html.Replace("drivers.amd.com","untrusted.invalid"),
            html.Replace("26.12.1-win11","26.10.1-win11"),html.Replace("Windows 11","Windows 10")}){
            try{RadeonFeed.Latest(url,bad);throw new Exception("Unverified AMD page was accepted");}
            catch(InvalidDataException){}
        }
        var notice=new DriverNotice{Card=name,Version=version,Token=Guid.NewGuid().ToString("N")};
        var cards=new Dictionary<string,int>{{name,RadeonFeed.Number("26.9.2")},{"NVIDIA GeForce RTX 5090",62147}};
        if(!notice.Amd||RadeonFeed.Format(notice.Number)!="26.12.1"||RadeonFeed.Number("32.0.21045.35002")!=0||
            !DriverWatch.Applicable(notice,cards)||DriverWatch.Summary(cards,new Dictionary<string,int>{{url,notice.Number}})!=DriverStatus.Update||
            notice.Matches(DriverToast.Download+notice.Token)||!notice.Matches(DriverToast.Review+notice.Token)||
            DriverToast.Content(notice).GetXml().Contains(DriverToast.Download))
            throw new Exception("Radeon reminder, comparison or action failed");
        cards[name]=notice.Number;
        if(DriverWatch.Applicable(notice,cards))throw new Exception("Radeon reminder after installation");
        using(var banner=new DriverBanner(notice,()=>{})){
            if(!banner.TopMost||banner.ShowInTaskbar||banner.Controls.Count!=5)throw new Exception("Driver banner lost its actions");
            foreach(Control control in banner.Controls)
                if(!banner.ClientRectangle.Contains(control.Bounds))throw new Exception("Driver banner clipped at desktop scale");
        }
    }
    static void CheckAutomaticDrivers(Dictionary<string,int> cards,string name){
        var releases=new Dictionary<string,int>();
        if(DriverWatch.Summary(new Dictionary<string,int>(),releases)!=DriverStatus.Manual||
           DriverWatch.Summary(cards,releases)!=DriverStatus.Unavailable)
            throw new Exception("Unverified drivers were reported as current");
        string url=DriverFeed.Lookup(name);
        releases[url]=62147;
        using(var tray=new Tray(true)){
            tray.DriverChecked(DriverStatus.Checking);
            using(var popup=new Popup(tray)){
                tray.Window=popup;
                var body=(Control)typeof(Popup).GetField("body",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(popup);
                TrayReading gpu=null;
                foreach(Control child in body.Controls)if(child is TrayReadings)
                    foreach(TrayReading reading in child.Controls)if(reading.Route=="drivers")gpu=reading;
                if(gpu==null||!gpu.Busy||gpu.Value!="Checking…")throw new Exception("Home lost the initial GPU check");
                tray.DriverChecked(DriverWatch.Summary(cards,releases));
                if(gpu.IsDisposed||gpu.Busy||gpu.Value!="Update ready"||tray.Jobs.ContainsKey("drivers"))
                    throw new Exception("Background update missing or launched a second check");
                var installed=new Dictionary<string,int>{{name,62147}};
                tray.DriverChecked(DriverWatch.Summary(installed,releases));
                if(gpu.Value!="Up to date")throw new Exception("Home kept an installed GPU update");
                tray.DriverChecked(DriverStatus.Unavailable);
                if(gpu.Value!="Unavailable")throw new Exception("Unavailable driver feed looked current");
                var download=tray.Jobs["drivers"]=new Job{Running=true,Message="Downloading driver… 36%"};
                tray.RefreshJob("drivers");
                tray.DriverChecked(DriverStatus.Current);
                if(!gpu.Busy||gpu.Value!="Saving 36%"||tray.Jobs["drivers"]!=download)
                    throw new Exception("Automatic check interrupted a download");
            }
        }
    }
    static bool HasLabel(Control parent,string caption){
        if(parent.Text==caption)return true;
        foreach(Control child in parent.Controls)if(HasLabel(child,caption))return true;
        return false;
    }
    static void CheckUpdateBoundaries(){
        int[] expectedMinutes={15,1,2,4,8,15,15};
        for(int n=0;n<expectedMinutes.Length;n++)
            if(Tray.NextCheck(n)!=TimeSpan.FromMinutes(expectedMinutes[n]))throw new Exception("Unexpected update retry delay");
        const string url="https://github.com/RaheemC4/tech-tips/releases/download/test/TechLoungeTweaks.zip";
        string expected=new string('a',64);
        var asset=new Dictionary<string,object>{{"browser_download_url",url},{"digest","sha256:"+expected}};
        var latest=new Dictionary<string,object>{{"assets",new[]{asset}}};
        InstallerUpdates.VerifyRelease(latest,url,expected);
        foreach(string key in new[]{"digest","browser_download_url"}){
            object value=asset[key];asset[key]="changed";
            try{InstallerUpdates.VerifyRelease(latest,url,expected);throw new Exception("Mismatched release was accepted");}
            catch(IOException){}finally{asset[key]=value;}
        }
        var validate=typeof(InstallerUpdates).GetMethod("ValidateUrl",BindingFlags.NonPublic|BindingFlags.Static);
        foreach(string bad in new[]{"http://github.com/file","https://github.com.evil.test/file","https://user:pass@github.com/file","https://github.com:123/file"}){
            bool rejected=false;try{validate.Invoke(null,new object[]{bad});}catch(TargetInvocationException e){rejected=e.InnerException is IOException;}
            if(!rejected)throw new Exception("Unsafe update URL accepted");
        }
        validate.Invoke(null,new object[]{"https://release-assets.githubusercontent.com/file"});
        string folder=Path.Combine(Path.GetTempPath(),"TLT-check-"+Guid.NewGuid().ToString("N"));Directory.CreateDirectory(folder);
        try{
            string zip=Path.Combine(folder,"fixture.zip"),setup=Path.Combine(folder,"setup.exe");
            using(var archive=ZipFile.Open(zip,ZipArchiveMode.Create)){
                using(var writer=new StreamWriter(archive.CreateEntry("TechLoungeTweaks-Setup.exe").Open()))writer.Write("fixture installer");
                using(var writer=new StreamWriter(archive.CreateEntry("../escape.txt").Open()))writer.Write("ignored");
            }
            bool rejected=false;try{InstallerUpdates.VerifyAndExtract(zip,new string('0',64),setup);}catch(IOException){rejected=true;}
            if(!rejected||File.Exists(setup))throw new Exception("Checksum failure extracted a file");
            string hash;using(var sha=SHA256.Create())using(var input=File.OpenRead(zip))hash=BitConverter.ToString(sha.ComputeHash(input)).Replace("-","").ToLowerInvariant();
            InstallerUpdates.VerifyAndExtract(zip,hash,setup);
            if(File.ReadAllText(setup)!="fixture installer"||Directory.GetFiles(folder).Length!=2)throw new Exception("Unexpected extraction contents");
        }finally{Directory.Delete(folder,true);}
    }
}
}
