using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.IO.Pipes;
using System.Security.AccessControl;
using System.Security.Principal;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Win32;

namespace TechLounge {
static class Program {
    static SecurityIdentifier CurrentUser(){
        using(var identity=WindowsIdentity.GetCurrent())return identity.User;
    }
    internal static readonly SecurityIdentifier User=CurrentUser();
    public static readonly string Sid = User.Value;
    public static readonly string Here = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\');
    public static JavaScriptSerializer Json {get{return new JavaScriptSerializer { MaxJsonLength = 4 * 1024 * 1024 };}}
    public static string Root { get { return Directory.Exists(Path.Combine(Here,"versions")) ? Here : Directory.GetParent(Here).Parent.FullName; } }
    public static string Current {
        get {
            string value=File.ReadAllText(Path.Combine(Root,"current.txt")).Trim();
            if(!Regex.IsMatch(value,@"^\d{4}\.\d{2}\.\d{2}\.\d{6}$")) throw new IOException("Invalid installation version.");
            return Path.Combine(Root,"versions",value);
        }
    }
    public static string TaskName { get {return "TechLoungeTweaks-"+Sid;} }
    public static RegistryKey Settings { get {return Registry.CurrentUser.CreateSubKey(@"Software\TechLoungeTweaks");} }
    public static string Setting(string key,string fallback) {using(var r=Settings)return Convert.ToString(r.GetValue(key,fallback));}
    public static void Save(string key,string value) {using(var r=Settings)r.SetValue(key,value);}
    public static void Start(string path,string args) {Process.Start(new ProcessStartInfo(path,args){UseShellExecute=true,WorkingDirectory=Path.GetDirectoryName(path)});}
    public static void Startup(bool enabled) {
        dynamic scheduler=Activator.CreateInstance(Type.GetTypeFromProgID("Schedule.Service")); scheduler.Connect();
        dynamic folder=scheduler.GetFolder("\\");
        if(!enabled) {try{folder.DeleteTask(TaskName,0);}catch(FileNotFoundException){}catch(System.Runtime.InteropServices.COMException ex){if(ex.HResult!=unchecked((int)0x80070002))throw;} Save("Startup","0");return;}
        dynamic task=scheduler.NewTask(0);
        task.RegistrationInfo.Description="Tech Lounge tray companion. Starts shortly after sign-in.";
        task.Principal.UserId=Sid; task.Principal.LogonType=3; task.Principal.RunLevel=0;
        task.Settings.DisallowStartIfOnBatteries=false; task.Settings.StopIfGoingOnBatteries=false;
        task.Settings.ExecutionTimeLimit="PT0S"; task.Settings.MultipleInstances=2;
        dynamic trigger=task.Triggers.Create(9); trigger.UserId=Sid; trigger.Delay="PT30S";
        dynamic action=task.Actions.Create(0); action.Path=Path.Combine(Root,"TechLounge.exe"); action.Arguments="--tray";
        folder.RegisterTaskDefinition(TaskName,task,6,Sid,null,3,null); Save("Startup","1");
    }
    [STAThread] static int Main(string[] args) {
        try {
            PopupDpi.Enable();
            Application.EnableVisualStyles(); Application.SetCompatibleTextRenderingDefault(false);
            string mode=args.Length==0?"--open":args[0];
            if(mode=="--review-temp")return 2;
            if(mode=="--reduce-memory"){
                if(args.Length!=1)return 2;
                bool first;
                using(var once=new Mutex(true,@"Local\TechLoungeMemory-"+Sid,out first)){
                    return first?ReduceMemory.Run():170;
                }
            }
            if(mode=="--clear-temp"){
                if(args.Length!=1)return 2;
                // Explorer already started the notice host. Launch only the worker.
                bool first;
                using(var once=new Mutex(true,"Local\\TechLoungeTempReview-"+Sid,out first)){
                    if(first)TempNotice.Clear();
                }
                return 0;
            }
            if(mode=="--driver-toast")return args.Length==2?DriverToast.Activate(args[1]):1;
            if(mode=="--preview-driver-toast")return args.Length==1 && DriverToast.Preview()?0:1;
            if(mode=="--install") {if(args.Length==1 || Setting("Startup","1")=="1")Startup(true);PruneVersions();return 0;}
            if(mode=="--prepare-install") {if(InstallerUpdates.FullAppRunning())return 1;Stop();return 0;}
            if(mode=="--uninstall") {
                if(InstallerUpdates.FullAppRunning())throw new IOException("Close Tech Lounge Tweaks and finish quick actions before uninstalling.");
                if(File.Exists(Path.Combine(MemoryNative.Folder(Sid),MemoryNative.FileName))){
                    int result=ReduceMemory.AdminAction(ReduceMemory.Action.Remove);
                    if(result!=0)return result;
                }
                Startup(false);Stop();
                try{DriverToast.Remove();DriverToast.Remove(true);DriverToast.RemovePreview();}catch(Exception){}
                return 0;
            }
            if(mode=="--stop") {Stop();return 0;}
            if(mode=="--preview") {
                using(var tray=new Tray(true))using(var popup=new Popup(tray)){
                    tray.RestorePoints.Remember(DateTime.Today.AddDays(-1).ToUniversalTime());
                    popup.JobChanged("restore");
                    tray.FinishJob("connection",tray.Jobs["connection"]=new Job(),new Dictionary<string,object>{
                        {"download_mbps",842.6},{"upload_mbps",96.4},{"idle_ms",8},{"grade","A"}
                    });
                    popup.JobChanged("connection");
                    popup.Show();Application.DoEvents();
                    popup.ShowReadings(new Dictionary<string,object>{{"cpu",41},{"gpu",36},{"ram",55},{"cleanupEstimate","1.7 GB"}});
                    using(var bitmap=new Bitmap(popup.Width,popup.Height)){
                        popup.DrawToBitmap(bitmap,popup.ClientRectangle);
                        bitmap.Save(args[1],System.Drawing.Imaging.ImageFormat.Png);
                    }
                }return 0;
            }
            if(!File.Exists(Path.Combine(Here,"TechLoungeTweaks.exe"))) {
                Start(Path.Combine(Current,"TechLounge.exe"),mode=="--handoff"?"--handoff":"--tray");
                if(mode!="--tray"&&mode!="--handoff")Dashboard.Open(Current);
                return 0;
            }
            if(mode!="--tray"&&mode!="--handoff")Dashboard.Open(Here);
            bool owner;
            using(var single=new Mutex(true,"Local\\TechLoungeTray-"+Sid,out owner)) {
                if(!owner){
                    if(mode!="--handoff")return 0;
                    try{owner=single.WaitOne(15000);}catch(AbandonedMutexException){owner=true;}
                    if(!owner)return 0;
                }
                try{using(var tray=new Tray(false,true,mode=="--handoff")){
                    if(mode=="--handoff" && Setting("DriverClick","")!="")tray.ResumeDriverClick();
                    Application.Run(tray);
                }}
                finally{single.ReleaseMutex();}
            }
            return 0;
        } catch(Exception ex) {
            if(args.Length==0 || args[0]=="--open")MessageBox.Show(ex.Message,"Tech Lounge",MessageBoxButtons.OK,MessageBoxIcon.Information);
            try{Save("LastError",ex.Message);}catch{}
            return 1;
        }
    }
    static void Stop(){try{using(var e=EventWaitHandle.OpenExisting("Local\\TechLoungeQuit-"+Sid))e.Set();}catch(WaitHandleCannotBeOpenedException){}}
    static void PruneVersions(){
        if(InstallerUpdates.FullAppRunning())return;
        string current=Current;var versions=new List<string>();var active=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        if((File.GetAttributes(Path.Combine(Root,"versions"))&FileAttributes.ReparsePoint)!=0)return;
        foreach(var process in Process.GetProcessesByName("TechLounge"))using(process){try{active.Add(Path.GetDirectoryName(process.MainModule.FileName));}catch{return;}}
        foreach(string dir in Directory.GetDirectories(Path.Combine(Root,"versions")))if(Regex.IsMatch(Path.GetFileName(dir),@"^\d{4}\.\d{2}\.\d{2}\.\d{6}$"))versions.Add(dir);
        versions.Sort(StringComparer.Ordinal);versions.Reverse();
        for(int i=2;i<versions.Count;i++){
            string path=Path.GetFullPath(versions[i]);
            if(path==current||active.Contains(path)||!path.StartsWith(Path.GetFullPath(Path.Combine(Root,"versions"))+"\\",StringComparison.OrdinalIgnoreCase))continue;
            try{
                bool safe=true;var queue=new Stack<string>();queue.Push(path);
                while(queue.Count>0){string dir=queue.Pop();if((File.GetAttributes(dir)&FileAttributes.ReparsePoint)!=0){safe=false;break;}foreach(string child in Directory.GetDirectories(dir))queue.Push(child);}
                if(safe)Directory.Delete(path,true);
            }catch(IOException){}catch(UnauthorizedAccessException){}
        }
    }
}

sealed class Job {
    public bool Running,Failed;
    public string Message;
    public DateTime Completed;
    public Dictionary<string,object> Result;
    internal bool CompleteSpeedTest {get{
        if(Running||Failed||Result==null||Result.ContainsKey("error")||Result.ContainsKey("__error__")
            ||Result.ContainsKey("live_fields")||Result.ContainsKey("download_error")||Result.ContainsKey("upload_error"))return false;
        object value;
        if(!Result.TryGetValue("grade",out value)||!TrayMetricCard.ValidGrade(value as string))return false;
        foreach(string key in new[]{"download_mbps","upload_mbps","idle_ms"}){
            double number;
            if(!Result.TryGetValue(key,out value)||!(value is int||value is long||value is decimal||value is double)
                ||!TrayMetricCard.TryNumber(value,key!="idle_ms",out number))return false;
        }
        return true;
    }}
    internal static Job ReadSpeedTest(string raw){
        if(String.IsNullOrEmpty(raw)||raw.Length>512)return null;
        try{
            var result=Program.Json.Deserialize<Dictionary<string,object>>(raw);
            object stamp;
            if(result==null||!result.TryGetValue("tested_at_ms",out stamp)||!(stamp is long)||(long)stamp<=0)return null;
            var when=DateTimeOffset.FromUnixTimeMilliseconds((long)stamp);
            var saved=new Job{Result=result,Completed=when.LocalDateTime};
            return when<=DateTimeOffset.UtcNow&&saved.CompleteSpeedTest?saved:null;
        }catch(ArgumentException){return null;}
        catch(InvalidOperationException){return null;}
        catch(FormatException){return null;}
        catch(OverflowException){return null;}
    }
    internal bool CreatedPoint {get{
        object ok,created;
        return !Failed && Result!=null && Result.TryGetValue("ok",out ok) && true.Equals(ok)
            && Result.TryGetValue("created",out created) && true.Equals(created);
    }}
    // Keep only actual live samples as pages change. A completed rate in
    // another phase's snapshot is not a new sample.
    public List<double> Down,Up;
    public void RecordRates(){
        object fields,value;
        if(Result==null||!Result.TryGetValue("live_fields",out fields)||!(fields is System.Collections.IEnumerable))return;
        foreach(object raw in (System.Collections.IEnumerable)fields){
            string key=raw as string;
            if((key!="download_mbps"&&key!="upload_mbps")||!Result.TryGetValue(key,out value))continue;
            double rate;
            if(!Double.TryParse(Convert.ToString(value,System.Globalization.CultureInfo.InvariantCulture),
                System.Globalization.NumberStyles.Float,System.Globalization.CultureInfo.InvariantCulture,out rate)||
                rate<=0||Double.IsNaN(rate)||Double.IsInfinity(rate))continue;
            var samples=key=="download_mbps"?(Down??(Down=new List<double>())):(Up??(Up=new List<double>()));
            if(samples.Count==48)samples.RemoveAt(0);
            samples.Add(rate);
        }
    }
    public static string Starting(string action){
        switch(action){
            case "drivers":return "Checking GPU drivers";
            case "connection":return "Measuring idle latency";
            case "scan":return "Scanning for temporary files";
            case "clean":return "Removing selected files";
            case "restore":return "Creating a restore point";
            case "plans":return "Reading power plans";
            case "power":return "Switching power plan";
            default:return "Checking your PC";
        }
    }
}
sealed class Tray : ApplicationContext {
    public readonly Dictionary<string,Job> Jobs=new Dictionary<string,Job>();
    internal readonly RestoreHistory RestorePoints;
    internal Job LastSpeedTest {get;private set;}
    public bool Preview; public Popup Window; public Color Accent;
    readonly NotifyIcon icon; readonly ContextMenuStrip menu; readonly Control dispatch=new Control();
    readonly EventWaitHandle quit,exitWindows,apply,reopen,applyFailed,available;
    readonly RegisteredWaitHandle quitWait,applyWait,reopenWait,availableWait;
    volatile bool exiting;
    internal bool Exiting { get {return exiting;} }
    readonly System.Threading.Timer updateTimer;
    readonly DriverWatch driverWatch;
    readonly PlayWatch playWatch;
    readonly HardwareWatch hardwareWatch;
    readonly EventWaitHandle inspectNow,inspectHistory,inspectSettings;
    bool hardwareIssue,iconIssue;
    DateTime nextToolCheck;
    DriverBanner driverBanner;
    internal DriverStatus? AutomaticDrivers {get;private set;}
    readonly EventWaitHandle driverClick;
    readonly RegisteredWaitHandle driverWait;
    bool desktopWaiting;
    int retryCount;
    Icon trayImage;
    bool disposed,iconActive,iconLight;Color iconAccent; public bool Updating;public bool UpdateAvailable;
    public Tray(bool preview):this(preview,true){}
    public Tray(bool preview,bool connectToShell,bool handoff=false) {
        Preview=preview; LoadTheme(); dispatch.CreateControl();
        RestorePoints=new RestoreHistory(!preview);
        if(preview) {Jobs["plans"]=new Job{Result=new Dictionary<string,object>{{"plans",new object[]{new Dictionary<string,object>{{"id","balanced"},{"name","Balanced"},{"active",true}}}}}};return;}
        // Background checks use real worker results without creating a second
        // tray icon or consuming events intended for the installed companion.
        if(!connectToShell)return;
        if(!RestorePoints.HasSave)RefreshRestoreHistory();
        icon=new NotifyIcon{Text="Tech Lounge Tweaks"};
        UpdateIcon(false);icon.Visible=true;
        SystemEvents.UserPreferenceChanged+=DesktopAppearanceChanged;
        icon.MouseClick+=IconClick;
        playWatch=new PlayWatch(count=>Post(()=>{
            if(!exiting&&!disposed)icon.ShowBalloonTip(5000,"Tech Lounge Tweaks",
                count+(count==1?" saved tweak differs.":" saved tweaks differ.")+" Open PC status > Monitor to review. No changes made.",ToolTipIcon.Info);
        }));
        menu=CreateMenu();
        var inspect=AddTrayItems(menu,()=>ShowPopup());
        inspectNow=Notification("InspectNow",EventResetMode.AutoReset);
        inspectHistory=Notification("InspectHistory",EventResetMode.AutoReset);
        inspectSettings=Notification("InspectSettings",EventResetMode.AutoReset);
        hardwareWatch=new HardwareWatch((issues,alerts)=>Post(()=>{
            if(disposed||exiting)return;
            hardwareIssue=issues>0;
            UpdateIcon(iconActive);
            inspect.Text=issues<0?"Hardware inspector · check monitoring":issues==0?"Hardware inspector":"Hardware inspector · "+issues+" to review";
            if(alerts>0)icon.ShowBalloonTip(5000,"Hardware inspector",
                "New hardware issues or possible drive dropouts. Open the inspector to review.",ToolTipIcon.Info);
        }));
        quit=new EventWaitHandle(false,EventResetMode.AutoReset,"Local\\TechLoungeQuit-"+Program.Sid);
        quitWait=ThreadPool.RegisterWaitForSingleObject(quit,(s,t)=>Post(()=>ExitThread()),null,-1,true);
        // Installer maintenance must stop just the tray. Only the user's
        // Exit command requests shutdown of the desktop and its owned tools.
        exitWindows=Notification("ExitWindows",EventResetMode.ManualReset);
        apply=Notification("Apply",EventResetMode.AutoReset);
        applyFailed=Notification("ApplyFailed",EventResetMode.AutoReset);
        reopen=Notification("Reopen-"+Path.GetFileName(Program.Here),EventResetMode.AutoReset);
        applyWait=ThreadPool.RegisterWaitForSingleObject(apply,(s,t)=>CheckUpdates("desktop"),null,-1,false);
        reopenWait=ThreadPool.RegisterWaitForSingleObject(reopen,(s,t)=>Post(()=>{if(!exiting)OpenApp();}),null,-1,false);
        // Check shortly after startup; a timer keeps the idle companion asleep.
        updateTimer=new System.Threading.Timer(s=>CheckUpdates("scheduled"),null,TimeSpan.FromSeconds(30),System.Threading.Timeout.InfiniteTimeSpan);
        available=Notification("UpdateAvailable",EventResetMode.AutoReset);
        availableWait=ThreadPool.RegisterWaitForSingleObject(available,(s,t)=>CheckUpdates("offer"),null,-1,false);
        if(File.Exists(Path.Combine(Program.Root,"current.txt"))){
            AutomaticDrivers=DriverStatus.Checking;
            driverWatch=new DriverWatch(status=>Post(()=>DriverChecked(status)),notice=>Post(()=>ShowDriverBanner(notice)),handoff);
            driverClick=Notification("DriverClick",EventResetMode.AutoReset);
            driverWait=ThreadPool.RegisterWaitForSingleObject(driverClick,(s,t)=>ResumeDriverClick(),null,-1,false);
        }
    }
    static EventWaitHandle Notification(string name,EventResetMode mode){
        return new EventWaitHandle(false,mode,"Local\\TechLounge"+name+"-"+Program.Sid);
    }
    internal void DriverChecked(DriverStatus status){
        Job job;
        if(Jobs.TryGetValue("drivers",out job)&&(job.Running||status==DriverStatus.Manual))return;
        if(AutomaticDrivers==status)return;
        AutomaticDrivers=status;
        if(Window!=null&&!Window.IsDisposed)Window.RefreshHomeDriver();
    }
    async void ShowDriverBanner(DriverNotice notice){
        try{
            // Wait for the desktop after login, a presentation or a full-screen game.
            // Two GPU vendors can have updates at the same time.
            while(!disposed&&!exiting&&(driverBanner!=null||!DriverBanner.DesktopReady())){
                await Task.Delay(driverBanner!=null?1000:10000);
                if(DriverNotice.Load(notice.Amd).Token!=notice.Token)return;
            }
            if(disposed||exiting||DriverNotice.Load(notice.Amd).Token!=notice.Token||
                !DriverWatch.Applicable(notice,DriverFeed.Adapters()))return;
            using(var banner=new DriverBanner(notice,()=>{
                Program.Save("DriverClick",DriverToast.Review+notice.Token);
                DriverClicked();
            })){
                driverBanner=banner;
                try{
                    banner.Show();
                    driverWatch.BannerShown(notice);
                    int remaining=12;
                    while(!disposed&&!exiting&&!banner.IsDisposed&&remaining>0){
                        await Task.Delay(1000);
                        if(disposed||banner.IsDisposed||DriverNotice.Load(notice.Amd).Token!=notice.Token)break;
                        if(!banner.Bounds.Contains(Cursor.Position))remaining--;
                    }
                }finally{driverBanner=null;}
            }
        }catch(Exception ex){Program.Save("LastError","Driver banner: "+ex.GetType().Name);}
    }
    internal void ResumeDriverClick(){Post(DriverClicked);}
    internal bool WaitForDriverClick(string uri){
        Job job;
        // A review can display an in-flight check immediately. Only a download
        // needs to queue behind the current worker.
        return Updating || (uri.StartsWith(DriverToast.Download,StringComparison.Ordinal) &&
            Jobs.TryGetValue("drivers",out job) && job.Running);
    }
    async void DriverClicked(){
        try{
            string uri=Program.Setting("DriverClick","");
            if(uri.Length==0)return;
            while(!disposed && !exiting && WaitForDriverClick(uri))await Task.Delay(250);
            if(disposed||exiting||Program.Setting("DriverClick","")!=uri)return;
            Program.Save("DriverClick","");
            object request=null;
            if(DriverToast.IsPreview(uri))DriverToast.RemovePreview();
            else{
                var offer=driverWatch.TakeClick(uri);
                if(offer==null)return;
                if(offer.Amd){
                    Process.Start(new ProcessStartInfo(RadeonFeed.Lookup(offer.Card)){UseShellExecute=true});
                    return;
                }
                if(uri.StartsWith(DriverToast.Download,StringComparison.Ordinal))
                    request=new {name=offer.Card,version=offer.Version};
            }
            Run("drivers",request,false);
            ShowPopup(true);
        }catch(Exception ex){
            try{Program.Save("LastError","Driver notification: "+ex.GetType().Name);}catch{}
        }
    }
    internal async void ExitAll(){
        if(exiting || disposed)return;
        exiting=true;
        ++clickGeneration;
        if(Window!=null)Window.Close();
        exitWindows.Set();
        // Give every desktop instance a chance to take the signal, including
        // windows with a save prompt. Don't kill unrelated processes by name.
        await Task.Delay(400);
        if(disposed)return;
        exitWindows.Reset();
        while(Busy && !disposed)await Task.Delay(200);
        if(!disposed)ExitThread();
    }
    int clickGeneration;
    async void IconClick(object sender,MouseEventArgs e){
        if(exiting || (e.Button!=MouseButtons.Left && e.Button!=MouseButtons.Right))return;
        int click=++clickGeneration;
        var point=Cursor.Position;
        if(!await TrayShell.DismissOverflow(point) || disposed || click!=clickGeneration)return;
        if(e.Button==MouseButtons.Left)ShowPopup();
        else{
            TrayShell.SetForegroundWindow(dispatch.Handle);
            menu.Show(point);
        }
    }
    internal volatile bool HandoffStarted;
    public bool Busy {get {foreach(var j in Jobs.Values)if(j.Running)return true;return Updating;}}
    public void LoadTheme(){
        PopupMotion.ReloadPreference();
        Accent=ThemeAccent();
    }
    internal static Color ThemeAccent(){
        var colors=new Dictionary<string,string>{{"blue","#2f7dff"},{"blurple","#5865f2"},{"purple","#8b5cf6"},{"red","#ff2d6b"},{"green","#16c98a"},{"cyan","#12b6cf"}};
        string name=Program.Setting("Theme","blue"); return ColorTranslator.FromHtml(colors.ContainsKey(name)?colors[name]:colors["blue"]);
    }
    internal ToolStripItem AddTrayItems(ContextMenuStrip choices,Action quick){
        choices.Items.Add("Quick actions",null,(s,e)=>quick()).Tag="quick";
        choices.Items.Add("Open app",null,(s,e)=>OpenApp()).Tag="open";
        choices.Items.Add(new ToolStripSeparator());
        var inspect=choices.Items.Add("Hardware inspector",null,(s,e)=>OpenApp(false,true));
        inspect.Tag="gpu";
        choices.Items.Add("Recent connections",null,(s,e)=>OpenApp(false,true,"History")).Tag="restore";
        var settings=choices.Items.Add("Inspector settings",null,(s,e)=>OpenApp(false,true,"Settings"));
        settings.Name="InspectorOptions";
        settings.Tag="more";
        choices.Items.Add(new ToolStripSeparator());
        choices.Items.Add("Exit companion",null,(s,e)=>ExitAll()).Tag="exit";
        return inspect;
    }
    public ContextMenuStrip CreateMenu(){
        var choices=new ThemeMenu{ForeColor=Color.FromArgb(242,244,248),ShowImageMargin=false};
        choices.Opening+=(s,e)=>{
            LoadTheme();float scale=PopupDpi.PointerScale();choices.Font=Popup.FontFor(10,false,scale);
            choices.BackColor=Color.FromArgb(23,30,46);
            choices.Renderer=new ThemeMenuRenderer(Accent,scale);
            choices.SizeGutters(scale);
            var inspector=choices.Items["InspectorOptions"];
            if(inspector!=null)inspector.Text="Inspector settings · MCP "+(!Preview&&Program.Setting("Hardwaremcp","0")=="1"?"on":"off");
            int width=(int)Math.Round(194*scale);
            foreach(ToolStripItem item in choices.Items)if(item.Available&&!(item is ToolStripSeparator))width=Math.Max(width,TextRenderer.MeasureText(item.Text,choices.Font).Width+(int)Math.Round((item.Tag is string?64:48)*scale));
            foreach(ToolStripItem item in choices.Items){item.AutoSize=false;item.Margin=Padding.Empty;item.Padding=Padding.Empty;item.Size=new Size(width,(int)Math.Round((item is ToolStripSeparator?9:35)*scale));}
            int height=choices.Padding.Vertical;foreach(ToolStripItem item in choices.Items)if(item.Available)height+=item.Height;
            choices.AutoSize=false;choices.Size=new Size(width+choices.Padding.Horizontal,height);
        };
        choices.Opened+=(s,e)=>UpdateIcon(true);
        choices.Closed+=(s,e)=>UpdateIcon(Window!=null&&!Window.IsDisposed);
        return choices;
    }
    void DesktopAppearanceChanged(object sender,UserPreferenceChangedEventArgs e){Post(()=>UpdateIcon(Window!=null&&!Window.IsDisposed));}
    public void UpdateIcon(bool active){
        if(icon==null||disposed)return;
        bool light=TrayGlyph.LightTaskbar();
        if(trayImage!=null&&iconActive==active&&iconLight==light&&iconAccent==Accent&&iconIssue==hardwareIssue)return;
        var next=TrayGlyph.Create(Accent,active,light,hardwareIssue);
        iconIssue=hardwareIssue;
        var previous=trayImage;icon.Icon=next;trayImage=next;if(previous!=null)previous.Dispose();
        iconActive=active;iconLight=light;iconAccent=Accent;
    }
    public void Post(Action action){if(!disposed && dispatch.IsHandleCreated)try{dispatch.BeginInvoke(action);}catch(InvalidOperationException){}}
    public void Refresh(){if(Window!=null && !Window.IsDisposed)Window.Render();}
    public void RefreshJob(string action){if(Window!=null&&!Window.IsDisposed)Window.JobChanged(action);}
    internal void RefreshRestoreHistory(){
        if(Preview||RestorePoints.Checking||exiting)return;
        RestorePoints.Checking=true;
        Task.Run(()=>{
            DateTime? latest=null;
            bool unavailable=false;
            try{latest=RestoreHistory.LatestEventUtc();}
            catch(System.Diagnostics.Eventing.Reader.EventLogException){unavailable=true;}
            catch(UnauthorizedAccessException){unavailable=true;}
            catch(System.Security.SecurityException){unavailable=true;}
            Post(()=>{
                RestorePoints.Checking=false;
                RestorePoints.Unavailable=unavailable;
                if(latest.HasValue)RestorePoints.Remember(latest.Value);
                RefreshJob("restore");
            });
        });
    }
    public void ShowPopup(bool drivers=false){
        if(exiting)return;
        var previous=Accent;LoadTheme();UpdateIcon(true);
        if(Window!=null && !Window.IsDisposed){
            if(drivers)Window.ShowDrivers();
            else if(previous!=Accent)Window.Render();
            Window.Reveal();return;
        }
        RefreshRestoreHistory();
        Run("plans",null,false);
        Window=new Popup(this,drivers);
        Window.Show();
    }
    public async void OpenApp(bool updates=false,bool inspect=false,string view="Devices"){
        if(exiting || Preview)return;
        var popup=Window;
        try{
            bool started=Dashboard.Open(Program.Here,updates,()=>{
                if(popup!=null&&!popup.IsDisposed)popup.ShowOpening(true);
            },inspect,view,view=="History"?inspectHistory:view=="Settings"?inspectSettings:inspectNow);
            if(popup==null||popup.IsDisposed)return;
            // Losing focus normally dismisses this popup as soon as Windows
            // displays the dashboard. Bound the wait if the launch stalls.
            if(!started){popup.Close();return;}
            await Task.Delay(4000);
            if(popup==Window&&!popup.IsDisposed)popup.ShowOpening(false);
        }catch(Exception ex){
            if(popup!=null&&!popup.IsDisposed)popup.ShowOpening(false);
            Jobs["open"]=new Job{Message=ex.Message};Refresh();
        }
    }
    public void Run(string action,object payload,bool elevate) {
        Job existing;if(Jobs.TryGetValue(action,out existing)&&existing.Running)return;
        if(exiting)return;
        if(Updating){Jobs[action]=new Job{Message="The updater is busy. Try again shortly."};RefreshJob(action);return;}
        if(action=="drivers")AutomaticDrivers=null;
        bool keepResults=existing!=null&&(action=="plans"||
            (action=="drivers"&&payload==null&&existing.Result!=null&&existing.Result.ContainsKey("gpus")));
        var job=new Job{Running=true,Message=Job.Starting(action),Result=keepResults?existing.Result:null};
        Jobs[action]=job;RefreshJob(action);
        Task.Run(async()=>{
            try {
                if(Preview){await Task.Delay(1200);Post(()=>{job.Running=false;job.Message="Preview complete.";RefreshJob(action);});return;}
                if(action=="plans"){
                    Dictionary<string,object> result=null;
                    try { result=PowerPlans.Read(); }
                    catch(DllNotFoundException) {}
                    catch(EntryPointNotFoundException) {}
                    if(result!=null){
                        Post(()=>FinishJob(action,job,result));
                        return;
                    }
                }
                var reply=await CallWorker(action,payload,elevate,data=>Post(()=>ApplyProgress(action,job,data)));
                Post(()=>FinishJob(action,job,reply));
            }catch(Exception ex){Post(()=>{job.Running=false;job.Failed=true;job.Message=ex is System.ComponentModel.Win32Exception?"Action cancelled or Windows permission was denied.":ex.Message;RefreshJob(action);});}
        });
    }
    internal static async Task<Dictionary<string,object>> CallWorker(string action,object payload,bool elevate,
            Action<Dictionary<string,object>> progress=null,CancellationToken stop=default(CancellationToken)){
        var security=new PipeSecurity();
        security.AddAccessRule(new PipeAccessRule(Program.User,PipeAccessRights.FullControl,AccessControlType.Allow));
        security.AddAccessRule(new PipeAccessRule(new SecurityIdentifier(WellKnownSidType.BuiltinAdministratorsSid,null),PipeAccessRights.ReadWrite,AccessControlType.Allow));
        string name="TLT-"+Guid.NewGuid().ToString("N");
        bool readings=action=="readings";
        using(var pipe=new NamedPipeServerStream(name,readings?PipeDirection.InOut:PipeDirection.In,1,PipeTransmissionMode.Byte,PipeOptions.Asynchronous,4096,4096,security)) {
            string encoded=Convert.ToBase64String(Encoding.UTF8.GetBytes(Program.Json.Serialize(new Dictionary<string,object>{{"value",payload},{"user_sid",Program.Sid}})));
            var worker=Path.Combine(Program.Here,"TechLoungeTweaks.exe");
            if(action=="clear-temp" && !File.Exists(worker))
                worker=Path.Combine(Program.Current,"TechLoungeTweaks.exe");
            var start=new ProcessStartInfo(worker,"--companion-worker "+name+" "+action+" "+encoded){
                UseShellExecute=elevate,CreateNoWindow=!elevate,WindowStyle=ProcessWindowStyle.Hidden
            };
            if(elevate)start.Verb="runas";
            using(var process=Process.Start(start)) {
                var connect=Task.Factory.FromAsync(pipe.BeginWaitForConnection,pipe.EndWaitForConnection,null);
                if(await Task.WhenAny(connect,Task.Delay(90000))!=connect)throw new TimeoutException("The action did not start. You can retry.");
                await connect;
                using(var reader=new StreamReader(pipe,Encoding.UTF8)) {
                    while(true){
                        // Keep an active job owned until its worker finishes. A slow
                        // cleanup must not time out and allow a duplicate cleanup.
                        string line=await reader.ReadLineAsync();if(line==null)throw new IOException("The action ended without a result.");
                        if(line.Length>1024*1024)throw new IOException("Action result too large.");
                        var message=Program.Json.Deserialize<Dictionary<string,object>>(line);
                        var data=message["data"] as Dictionary<string,object>;
                        if(message.ContainsKey("done"))return data;
                        if(data!=null && progress!=null)progress(data);
                        if(readings){
                            await Task.Delay(5000,stop);
                            await pipe.WriteAsync(new byte[]{1},0,1,stop);
                        }
                    }
                }
            }
        }
    }
    // The dashboard can finish a newer test while the tray is already running.
    internal void RestoreSpeedTest(string raw){
        Job current;
        if(Jobs.TryGetValue("connection",out current)&&current.Running)return;
        var saved=Job.ReadSpeedTest(raw);
        if(saved!=null&&(LastSpeedTest==null||saved.Completed.ToUniversalTime()>LastSpeedTest.Completed.ToUniversalTime()))
            LastSpeedTest=saved;
        if(LastSpeedTest!=null)Jobs["connection"]=LastSpeedTest;
    }
    internal void FinishJob(string action,Job job,Dictionary<string,object> data){
        if(action=="drivers"&&driverWatch!=null)driverWatch.DescribeRadeon(data);
        job.Failed=data.ContainsKey("error")||data.ContainsKey("__error__");
        if(!job.Failed||job.Result==null)job.Result=data;
        job.Running=false;job.Completed=DateTime.Now;
        job.Message=Describe(action,data);
        if(action=="connection"&&job.CompleteSpeedTest)LastSpeedTest=job;
        if(action=="restore"&&job.CreatedPoint)RestorePoints.Remember(job.Completed.ToUniversalTime());
        if(action=="power"&&data.ContainsKey("plans"))Jobs["plans"]=job;
        RefreshJob(action);
    }
    internal void ApplyProgress(string action,Job job,Dictionary<string,object> data){
        bool changed=false;object raw;if(action=="connection"&&data.TryGetValue("res",out raw)&&raw is Dictionary<string,object>){job.Result=(Dictionary<string,object>)raw;job.RecordRates();changed=true;}
        if(data.TryGetValue("label",out raw)){string label=Convert.ToString(raw);if(job.Message!=label){job.Message=label;changed=true;}}
        if(changed)RefreshJob(action);
    }
    static string Describe(string action,Dictionary<string,object> data){
        foreach(string key in new[]{"error","__error__","message"})if(data.ContainsKey(key))return Convert.ToString(data[key]);
        if(action=="clean"){
            string summary="Freed "+data["freed"]+".";
            if(data.ContainsKey("notice"))return summary+" "+data["notice"];
            return Convert.ToInt64(data["skipped"])>0?summary+" Skipped "+data["skipped"]+" files in use or protected by Windows.":summary;
        }
        if(action=="connection")return "Download  "+Get(data,"download_mbps")+" Mbps\nUpload  "+Get(data,"upload_mbps")+" Mbps\nLatency  "+Get(data,"idle_ms")+" ms\nGrade  "+Get(data,"grade");
        if(action=="drivers"){
            var result=new StringBuilder();foreach(var item in (System.Collections.IEnumerable)data["gpus"]){var gpu=(Dictionary<string,object>)item;result.AppendLine(Get(gpu,"name")+"\nInstalled: "+Get(gpu,"installed")+" · "+Get(gpu,"status"));}return result.Length>0?result.ToString():"No supported GPU detected.";
        }return "Complete.";
    }
    static string Get(Dictionary<string,object> data,string key){return data.ContainsKey(key)?Convert.ToString(data[key]):"Unavailable";}
    public void SetUpdateAvailable(bool available){if(UpdateAvailable==available)return;UpdateAvailable=available;RefreshJob("updates");}
    internal void CheckNow(){if(!Preview)CheckUpdates("manual");}
    internal void ReportUpdate(string message){
        Post(()=>{
            if(!Updating)return;
            Jobs["updates"].Message=message;
            RefreshJob("updates");
        });
    }
    void CheckUpdates(string trigger){Post(()=>{
        if(exiting){if(trigger=="desktop")applyFailed.Set();return;}
        // Join an automatic check already in flight. A busy tray action is
        // temporary and must not be reported to the desktop as a failed install.
        if(trigger=="desktop")desktopWaiting=true;
        if(Updating)return;
        if(!desktopWaiting && trigger!="manual" && PlayWatch.Defer()){
            ScheduleUpdate(TimeSpan.FromMinutes(1));
            return;
        }
        if(Busy){
            if(trigger=="manual"){
                // A queued check must not count as a running job and block itself.
                Jobs["updates"]=new Job{Message="Waiting for other tasks to finish."};
                RefreshJob("updates");
            }
            ScheduleUpdate(TimeSpan.FromSeconds(desktopWaiting?2:15));
            return;
        }
        string reason=desktopWaiting?"desktop":trigger;
        Updating=true;Jobs["updates"]=new Job{Running=true,Message="Checking for updates…"};RefreshJob("updates");
        Task.Run(()=>{bool retry;string status=InstallerUpdates.Check(this,reason,out retry);
            Post(()=>{
                Updating=false;
                Jobs["updates"]=new Job{Message=status,Failed=retry,Completed=DateTime.Now};
                if(HandoffStarted){Application.ExitThread();return;}
                if(exiting)return;
                if(desktopWaiting){applyFailed.Set();desktopWaiting=false;}
                RefreshJob("updates");
                retryCount=retry?Math.Min(5,retryCount+1):0;
                ScheduleUpdate(NextCheck(retryCount));
                if(!retry && !InstallerUpdates.FullAppRunning() && !PlayWatch.Defer() &&
                   (reason=="manual" || DateTime.UtcNow>=nextToolCheck)){
                    nextToolCheck=DateTime.UtcNow.AddHours(6);
                    Run("update-tools",null,false);
                }
            });});
    });}
    internal static TimeSpan NextCheck(int failures){
        return TimeSpan.FromMinutes(failures==0?15:Math.Min(15,1<<Math.Min(4,failures-1)));
    }
    void ScheduleUpdate(TimeSpan delay){if(updateTimer!=null)updateTimer.Change(delay,System.Threading.Timeout.InfiniteTimeSpan);}
    protected override void Dispose(bool disposing){
        if(disposed)return;
        disposed=true;
        if(disposing){
            if(updateTimer!=null)updateTimer.Dispose();
            if(hardwareWatch!=null)hardwareWatch.Dispose();
            if(playWatch!=null)playWatch.Dispose();
            if(driverWatch!=null)driverWatch.Dispose();
            if(driverBanner!=null)driverBanner.Dispose();
            foreach(var wait in new[]{quitWait,applyWait,reopenWait,availableWait,driverWait})if(wait!=null)wait.Unregister(null);
            if(exitWindows!=null)exitWindows.Reset();
            foreach(var handle in new[]{quit,exitWindows,apply,reopen,applyFailed,available,driverClick,inspectNow,inspectHistory,inspectSettings})if(handle!=null)handle.Dispose();
            if(icon!=null){SystemEvents.UserPreferenceChanged-=DesktopAppearanceChanged;icon.Visible=false;icon.Dispose();}
            if(menu!=null)menu.Dispose();
            if(trayImage!=null)trayImage.Dispose();
            if(Window!=null)Window.Dispose();
            dispatch.Dispose();
        }
        base.Dispose(disposing);
    }
}
}
