using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using System.Windows.Forms;
using Data=System.Collections.Generic.Dictionary<string,object>;

namespace TechLounge {
sealed partial class Popup:Form {
    [System.Runtime.InteropServices.DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr window);
    [System.Runtime.InteropServices.DllImport("dwmapi.dll")] static extern int DwmFlush();
    internal static Font FontFor(int size,bool bold,float scale=0){
        return TrayType.At(size,bold,scale==0?PopupDpi.PointerScale():scale);
    }
    static readonly string[] Routes={"home","scan","connection","restore","drivers"};
    static readonly string[] TabTitles={"Home","Cleanup","Speed","Restore","Drivers"};
    static readonly string[] TabIcons={"home","clean","network","restore","gpu"};
    readonly TrayHeader header;
    readonly GlassButton[] tabs=new GlassButton[Routes.Length];
    readonly TrayOrbit[] homeOrbits=new TrayOrbit[Routes.Length-1];
    readonly GlassButton more,refresh;
    readonly ContextMenuStrip options;
    readonly ToolStripItem openOption,updatesOption;
    readonly ToolStripSeparator exitDivider=new ToolStripSeparator();
    readonly string tweakCount;
    Action mainAction;
    string ActivePage {get{return page=="clean"?"scan":page=="updates"?"home":page=="servers"?"connection":page;}}
    internal Color Highlight {get{return TrayPalette.IsBlue(tray.Accent)?Color.FromArgb(65,148,255):tray.Accent;}}
    internal Color LinkColour {get{return Color.FromArgb(115+Highlight.R*100/255,139+Highlight.G*89/255,151+Highlight.B*104/255);}}
    internal Color TabInk {get{return TrayPalette.IsBlue(tray.Accent)?LinkColour:Color.FromArgb(205+tray.Accent.R/6,207+tray.Accent.G/6,210+tray.Accent.B/6);}}
    readonly Tray tray; readonly TrayBodyPanel body=new TrayBodyPanel();string page="home";
    readonly PopupMotion motion;
    readonly GlassButton secondaryFooter,openFooter;bool splitFooter;
    readonly TrayPageMotion pageMotion;string renderedPage;
    Label detailMessage;
    Job displayedJob;
    TrayActivityIndicator loading;
    readonly Color muted=Color.FromArgb(172,188,214);
    readonly Dictionary<string,TrayMetricCard> connectionCards=new Dictionary<string,TrayMetricCard>();
    float uiScale;
    internal Font FontAt(int size,bool bold){return FontFor(size,bold,uiScale);}
    internal int Pixels(int value){return (int)Math.Round(value*uiScale);}
    int LayoutWidth {get{return ClientSize.Width<1?TrayWidth:(int)Math.Round(ClientSize.Width/uiScale);}}
    int LayoutHeight {get{return (int)Math.Round(ClientSize.Height/uiScale);}}
    internal int Logical(int pixels){return (int)Math.Ceiling(pixels/uiScale);}

    internal const int TrayWidth=364;
    const int Header=158, Footer=132, ButtonHeight=40, DockHeight=65;
    int contentHeight;
    int BodyHeight {get{return Math.Max(1,(int)Math.Floor(contentHeight/uiScale));}}
    int BodyWidth {get{return LayoutWidth-40;}}
    int PopupHeight {
        get {
            // Share Home’s footprint so normal tab changes do not resize and repaint the window.
            int needed=page=="servers"?276:230;
            Job job;
            if(page=="scan"&&!review&&tray.Jobs.TryGetValue(page,out job)&&Has(job,"items"))
                needed=Math.Max(needed,CleanupHeight(job));
            if(page=="drivers"&&tray.Jobs.TryGetValue(page,out job)&&Has(job,"gpus"))
                needed=Math.Max(needed,DriverHeight(job));
            return Header+Footer+needed;
        }
    }
    protected override CreateParams CreateParams {
        get {var cp=base.CreateParams;cp.ExStyle|=0x02000000;return cp;}
    }
    protected override void WndProc(ref Message message){
        if(message.Msg==0x02E0&&pageMotion!=null){
            motion.Settle();pageMotion.Pause();
            float next=(message.WParam.ToInt64()&0xffff)/96f;
            if(next>0&&Math.Abs(next-uiScale)>.001f){
                uiScale=next;
                var work=Screen.FromHandle(Handle).WorkingArea;
                ClientSize=new Size(Math.Min(Pixels(TrayWidth),work.Width-Pixels(28)),Math.Min(Pixels(PopupHeight),work.Height-Pixels(28)));
                Location=new Point(work.Right-Width-Pixels(14),work.Bottom-Height-Pixels(14));
                Font=FontAt(10,false);body.Left=Pixels(20);pageMotion.SetBaseLeft(body.Left);Render();
            }else LayoutPageChrome();
            message.Result=IntPtr.Zero;return;
        }
        TrayGeometry.DiscardCopiedPixels(ref message,false);base.WndProc(ref message);
    }
    [System.Runtime.InteropServices.DllImport("dwmapi.dll")]
    static extern int DwmSetWindowAttribute(IntPtr hwnd,int attribute,ref int value,int size);
    protected override void OnLoad(EventArgs e){
        if(body.Width!=ClientSize.Width-2*Pixels(20)||openFooter.Top!=ClientSize.Height-Pixels(120))Render();
        base.OnLoad(e);
    }
    protected override void OnHandleCreated(EventArgs e){
        base.OnHandleCreated(e);
        // Use our fade and rounded region from the first frame, without a second system transition.
        int yes=1;
        DwmSetWindowAttribute(Handle,3,ref yes,4);
        DwmSetWindowAttribute(Handle,20,ref yes,4);
        DwmSetWindowAttribute(Handle,33,ref yes,4);
    }
    public Popup(Tray owner):this(owner,false){}
    public Popup(Tray owner,bool drivers){
        if(drivers)page="drivers";
        tray=owner;Text="Tech Lounge quick actions";FormBorderStyle=FormBorderStyle.None;ShowInTaskbar=false;TopMost=true;StartPosition=FormStartPosition.Manual;
        uiScale=PopupDpi.PointerScale();AutoScaleMode=AutoScaleMode.None;DoubleBuffered=true;SetStyle(ControlStyles.ResizeRedraw|ControlStyles.AllPaintingInWmPaint,true);BackColor=TrayHeader.Surface;ForeColor=Color.FromArgb(242,244,248);Font=FontAt(10,false);KeyPreview=true;

        KeyDown+=(s,e)=>{
            if(e.KeyCode!=Keys.Escape)return;
            e.Handled=e.SuppressKeyPress=true;
            if(options.Visible)options.Close();
            else if(page=="servers")Open("connection");
            else if(review){review=false;Render();}
            else if(page!="home")Open("home");
            else Close();
        };
        tweakCount=tray.Preview?"37 of 52 tweaks applied":Program.Setting("TweakCount","");
        if(!tray.Preview)tray.RestoreSpeedTest(Program.Setting("LastSpeedTest",""));
        var work=Screen.FromPoint(Cursor.Position).WorkingArea;
        ClientSize=new Size(Math.Min(Pixels(TrayWidth),work.Width-Pixels(28)),Math.Min(Pixels(PopupHeight),work.Height-Pixels(28)));
        Location=new Point(work.Right-Width-Pixels(14),work.Bottom-Height-Pixels(14));
        body.Left=Pixels(20);body.BackColor=BackColor;Controls.Add(body);
        header=new TrayHeader(this);Controls.Add(header);
        more=Button("More actions",0,0,32,32,ShowOptions,header);
        more.Symbol="more";more.AccessibleName=more.Text;
        refresh=Button("Check again",0,0,32,32,RefreshPage,header);
        refresh.Symbol="refresh";refresh.AccessibleName=refresh.Text;
        header.SendToBack();
        options=tray.CreateMenu();
        openOption=options.Items.Add("Open app",null,(s,e)=>OpenDashboard());
        openOption.Tag="open";
        updatesOption=options.Items.Add("Updates",null,(s,e)=>Open("updates"));
        updatesOption.Tag="refresh";
        options.Items.Add(exitDivider);
        options.Items.Add("Exit companion",null,(s,e)=>{if(!tray.Preview)tray.ExitAll();}).Tag="exit";
        options.Closed+=(s,e)=>QueueDismiss();
        secondaryFooter=Button("",0,0,50,ButtonHeight,()=>{
            if(page=="connection"){Open("servers");return;}
            if(page=="servers"){Open("connection");return;}
            if(review){review=false;Render();}else Open("updates");
        },this);
        openFooter=Button("",0,0,50,ButtonHeight,()=>{if(mainAction!=null)mainAction();},this,true);
        for(int i=0;i<tabs.Length;i++){
            string route=Routes[i];
            var tab=tabs[i]=Button(TabTitles[i],0,0,58,50,()=>Open(route),this);
            tab.Symbol=TabIcons[i];tab.DockItem=true;tab.AccessibleRole=AccessibleRole.PageTab;
        }
        motion=new PopupMotion(this,PopupMotion.Enabled());
        pageMotion=new TrayPageMotion(this,body,Pixels(20),LayoutPageChrome,()=>motion.Running);
        Shown+=(s,e)=>{Update();motion.Show();SetForegroundWindow(Handle);};
        Activated+=(s,e)=>{++dismissGeneration;motion.Reopen();};
        Deactivate+=(s,e)=>QueueDismiss();FormClosed+=(s,e)=>{tray.Window=null;tray.UpdateIcon(false);};Render();
    }
    bool openingDashboard;
    System.Threading.CancellationTokenSource monitor;
    Label sensors;
    string estimate;
    void StopReadings(){
        var active=monitor;monitor=null;
        if(active!=null)active.Cancel();
    }
    static string Metric(Data data,string key,string unit){
        object value;
        return data.TryGetValue(key,out value)&&value!=null?Convert.ToString(value)+unit:"N/A";
    }
    internal void ShowReadings(Data data){
        if(sensors==null||sensors.IsDisposed)return;
        sensors.Text="CPU "+Metric(data,"cpu"," °C")+"     ·     GPU "+Metric(data,"gpu"," °C")+"     ·     RAM "+Metric(data,"ram","%");
        object total;
        estimate=data.TryGetValue("cleanupEstimate",out total)?total as string:null;
        Job scan,clean;
        tray.Jobs.TryGetValue("scan",out scan);tray.Jobs.TryGetValue("clean",out clean);
        if(estimate==null && !tray.Preview && !tray.Updating && (clean==null||!clean.Running) &&
           (scan==null||(!scan.Running && (DateTime.Now-scan.Completed).TotalSeconds>60)))
            tray.Run("scan",null,false);
        else RefreshHomeItem("scan");
    }
    async void WatchReadings(){
        if(monitor!=null||tray.Preview||tray.Updating||openingDashboard||page!="home")return;
        using(var active=new System.Threading.CancellationTokenSource()){
            monitor=active;
            try{
                // A quick Open app click should only launch the dashboard.
                await Task.Delay(650,active.Token);
                if(IsDisposed||!Visible||tray.Window!=this||tray.Exiting||tray.Updating)return;
                await Task.Run(()=>Tray.CallWorker("readings",null,false,data=>tray.Post(()=>{
                    if(monitor==active && Visible)ShowReadings(data);
                }),active.Token),active.Token);
            }catch(OperationCanceledException){}
            catch(Exception){
                if(monitor==active&&!IsDisposed)ShowReadings(new Data());
            }finally{if(monitor==active)monitor=null;}
        }
    }
    void OpenDashboard(){if(!tray.Preview&&!openingDashboard)tray.OpenApp();}
    internal void ShowOpening(bool opening){
        openingDashboard=opening;
        if(opening)StopReadings();else WatchReadings();
        if(mainAction!=OpenDashboard)return;
        Primary(openOption.Text,OpenDashboard);
        openFooter.Refresh();
    }
    void ShowOptions(){
        if(options.Visible){options.Close();return;}
        // Detail pages can keep the default primary action, e.g. multiple GPUs.
        openOption.Available=mainAction!=OpenDashboard;
        updatesOption.Available=page!="updates"&&!(page=="home"&&tray.UpdateAvailable);
        exitDivider.Available=openOption.Available||updatesOption.Available;
        options.Show(more,new Point(more.Width,more.Height+Pixels(4)),ToolStripDropDownDirection.BelowLeft);
    }
    void RefreshPage(){
        if(page=="scan"&&!review){expanded=false;tray.Run("scan",null,false);}
        else if(page=="drivers")tray.Run("drivers",null,false);
    }
    internal Bitmap Snapshot(){
        motion.Settle();pageMotion.Settle();Opacity=1;Invalidate(true);Update();Application.DoEvents();DwmFlush();
        using(var raw=new Bitmap(Width,Height,System.Drawing.Imaging.PixelFormat.Format24bppRgb)){
            using(var capture=Graphics.FromImage(raw))capture.CopyFromScreen(Location,Point.Empty,Size);
            var bitmap=new Bitmap(Width,Height,System.Drawing.Imaging.PixelFormat.Format32bppArgb);
            using(var graphics=Graphics.FromImage(bitmap)){graphics.Clear(Color.Transparent);if(Region!=null)graphics.SetClip(Region,CombineMode.Replace);graphics.DrawImageUnscaled(raw,0,0);}
            return bitmap;
        }
    }
    int dismissGeneration;
    internal void Reveal(){++dismissGeneration;motion.Reopen();pageMotion.Resume();Activate();}
    void QueueDismiss(){int generation=++dismissGeneration;if(!IsDisposed&&IsHandleCreated)BeginInvoke((Action)(()=>{
        // Focus has not necessarily moved yet inside the Deactivate event.
        if(generation!=dismissGeneration||IsDisposed||ContainsFocus||options.Visible)return;
        foreach(Control c in body.Controls)if(c.ContextMenuStrip!=null&&c.ContextMenuStrip.Visible)return;
        Close();
    }));}
    const int FrameRadius=19;
    public static GraphicsPath Round(Rectangle r,int radius){var p=new GraphicsPath();int d=radius*2;p.AddArc(r.X,r.Y,d,d,180,90);p.AddArc(r.Right-d,r.Y,d,d,270,90);p.AddArc(r.Right-d,r.Bottom-d,d,d,0,90);p.AddArc(r.X,r.Bottom-d,d,d,90,90);p.CloseFigure();return p;}

    protected override void OnPaint(PaintEventArgs e){
        base.OnPaint(e);PaintBackdrop(e.Graphics,ClientRectangle);
    }
    internal void PaintBehind(Control child,Graphics graphics){
        var offset=PointToClient(child.PointToScreen(Point.Empty));
        if(child==more||child==refresh){
            header.PaintBase(graphics,new Point(-offset.X,-offset.Y));return;
        }
        PaintBackdrop(graphics,new Rectangle(-offset.X,-offset.Y,ClientSize.Width,ClientSize.Height));
    }
    void PaintBackdrop(Graphics graphics,Rectangle bounds){
        using(var fill=new SolidBrush(BackColor))graphics.FillRectangle(fill,bounds);
        int y=bounds.Bottom-Pixels(DockHeight);
        using(var fill=new SolidBrush(Color.FromArgb(24,32,48)))graphics.FillRectangle(fill,bounds.Left,y,bounds.Width,Pixels(DockHeight));
        using(var pen=new Pen(Color.FromArgb(23,Color.White)))graphics.DrawLine(pen,bounds.Left,y,bounds.Right,y);
    }
    protected override void Dispose(bool disposing){if(disposing){StopReadings();if(options!=null)options.Dispose();}base.Dispose(disposing);}
    protected override void OnResize(EventArgs e){base.OnResize(e);if(Width>0&&Height>0)using(var p=Round(ClientRectangle,Math.Max(1,Pixels(FrameRadius)))){var old=Region;Region=new Region(p);if(old!=null)old.Dispose();}}
    Label Label(string text,int x,int y,int width,int height,int size,bool bold,Control parent){var l=new Label{Text=text,BackColor=Color.Transparent,ForeColor=ForeColor,Font=FontAt(size,bold),TextAlign=ContentAlignment.MiddleLeft,UseMnemonic=false,UseCompatibleTextRendering=false};l.SetBounds(Pixels(x),Pixels(y),Pixels(width),Pixels(height));parent.Controls.Add(l);return l;}
    GlassButton Button(string text,int x,int y,int w,int h,Action click,Control parent,bool primary=false){var b=new GlassButton{Text=text,Tint=tray.Accent,Primary=primary,BackColor=BackColor,Font=FontAt(10,true)};b.SetBounds(Pixels(x),Pixels(y),Pixels(w),Pixels(h));b.Click+=(s,e)=>click();parent.Controls.Add(b);return b;}

    void LayoutPageChrome(){
        int margin=Pixels(20),gap=Pixels(10),top=ClientSize.Height-Pixels(120),right=ClientSize.Width-margin;
        int height=Math.Max(Pixels(110),Math.Min(Pixels(Header),ClientSize.Height-Pixels(Footer+200)));
        header.SetBounds(0,0,ClientSize.Width,height);
        body.Top=height;body.Size=new Size(Math.Max(1,right-margin),Math.Max(1,top-Pixels(12)-height));
        more.SetBounds(right-Pixels(32),Pixels(14),Pixels(32),Pixels(32));
        refresh.SetBounds(more.Left-Pixels(38),more.Top,more.Width,more.Height);
        int start=margin;
        if(splitFooter){
            int width=review||ActivePage=="connection"?Pixels(94):Pixels(146);
            secondaryFooter.SetBounds(start,top,width,Pixels(ButtonHeight));start+=width+gap;
        }
        openFooter.SetBounds(start,top,Math.Max(1,right-start),Pixels(ButtonHeight));
        int inset=Pixels(6),widthTabs=ClientSize.Width-inset*2;
        for(int i=0;i<tabs.Length;i++){
            int x=i*widthTabs/tabs.Length;
            tabs[i].SetBounds(inset+x,ClientSize.Height-Pixels(58),(i+1)*widthTabs/tabs.Length-x,Pixels(51));
        }
        Invalidate();
    }
    void Primary(string title,Action click,string icon="",bool enabled=true){
        mainAction=click;
        openFooter.Busy=openingDashboard && click==OpenDashboard;
        if(openFooter.Busy){title="Opening…";icon="refresh";}
        var tint=review?Color.FromArgb(193,48,73):tray.Accent;
        if(openFooter.Text==title&&openFooter.LeadingIcon==icon&&openFooter.Enabled==enabled&&openFooter.Tint==tint)return;
        openFooter.Text=title;openFooter.AccessibleName=title;
        openFooter.LeadingIcon=icon;openFooter.Enabled=enabled;
        openFooter.Tint=tint;
        openFooter.Invalidate();
    }
    void Chrome(){
        openFooter.Primary=true;
        Job job;tray.Jobs.TryGetValue(page,out job);
        splitFooter=review||ActivePage=="connection"||(page=="home"&&tray.UpdateAvailable);
        secondaryFooter.Visible=splitFooter;secondaryFooter.Enabled=true;
        secondaryFooter.Text=review?"Cancel":splitFooter?"● Update available":"";
        secondaryFooter.AccessibleName=review?"Cancel":"Update available. Show app update details";
        if(ActivePage=="connection"){
            secondaryFooter.Text=secondaryFooter.AccessibleName=page=="servers"?"Cancel":"Servers";
        }
        secondaryFooter.Font=FontAt(9,true);openFooter.Font=FontAt(10,true);
        bool canRefresh=(page=="scan"&&!review)||page=="drivers";
        refresh.Visible=canRefresh;
        refresh.Busy=canRefresh&&job!=null&&job.Running;
        refresh.Enabled=job==null||!job.Running;
        refresh.AccessibleName=refresh.Text=page=="scan"?"Rescan files":"Check again";
        more.Tint=refresh.Tint=secondaryFooter.Tint=tray.Accent;
        for(int i=0;i<tabs.Length;i++){
            var tab=tabs[i];tab.Selected=ActivePage==Routes[i];tab.Tint=tray.Accent;
            tab.AccessibleName=i==0&&page!="home"?"Back to Quick actions":TabTitles[i];
            tab.Font=FontAt(9,true);tab.Invalidate();
        }
        Primary(openOption.Text,OpenDashboard);
    }
    public void Render(){
        bool continuing=pageMotion.Running;int offset=pageMotion.Offset;var previous=Bounds;
        bool animate=Visible&&PopupMotion.Enabled()&&(renderedPage!=page||continuing);
        pageMotion.Pause();
        if(body.ContainsFocus)tabs[Math.Max(0,Array.IndexOf(Routes,ActivePage))].Focus();
        using(var redraw=new TrayRedrawBatch(this,body)){
            SuspendLayout();try{
                var work=Screen.FromPoint(new Point(Left+Width/2,Top+Height/2)).WorkingArea;
                int height=Math.Min(Pixels(PopupHeight),work.Height-Pixels(28));
                var destination=new Rectangle(Left,Math.Max(work.Top+Pixels(14),Bottom-height),Width,height);
                contentHeight=height-Pixels(Footer)-Math.Max(Pixels(110),Math.Min(Pixels(Header),height-Pixels(Footer+200)));
                foreach(Control c in Children(body))c.Dispose();
                body.Controls.Clear();displayedJob=null;loading=null;detailMessage=null;connectionCards.Clear();refreshServers=null;
                Chrome();
                if(page=="home")Home();else {StopReadings();Detail();}
                int direction=Array.IndexOf(Routes,ActivePage)<Array.IndexOf(Routes,renderedPage)?-1:1;
                pageMotion.Start(previous,destination,continuing?offset:Pixels(11*direction),animate||Visible&&PopupMotion.Enabled()&&previous.Height!=height);
                renderedPage=page;Invalidate();
            }finally{ResumeLayout();}
        }
    }
    static List<Control> Children(Control parent){var result=new List<Control>();foreach(Control c in parent.Controls)result.Add(c);return result;}
    GlassButton plans;
    bool plansReady,refreshPlansOnClose;
    void RefreshPlans(){
        var choices=plans.ContextMenuStrip;
        refreshPlansOnClose=choices.Visible;
        if(refreshPlansOnClose)return;
        while(choices.Items.Count>0)choices.Items[0].Dispose();
        string active="Loading plans…";bool ultimate=false;Job planJob;
        if(tray.Jobs.TryGetValue("plans",out planJob)&&planJob.Result!=null&&planJob.Result.ContainsKey("plans"))foreach(var raw in (System.Collections.IEnumerable)planJob.Result["plans"]){
            var p=(Dictionary<string,object>)raw;string id=Convert.ToString(p["id"]),name=Convert.ToString(p["name"]);
            if(id=="e9a42b02-d5df-448d-aa00-03f14749eb61"||name.Equals("Ultimate Performance",StringComparison.OrdinalIgnoreCase)){name="Ultimate Performance plan";ultimate=true;}
            if(Convert.ToBoolean(p["active"]))active=name;
            var option=(ToolStripMenuItem)choices.Items.Add(name,null,(s,e)=>tray.Run("power",id,true));option.Checked=Convert.ToBoolean(p["active"]);
        }
        if(!ultimate)choices.Items.Add("Ultimate Performance plan",null,(s,e)=>tray.Run("power","ultimate",true));
        plansReady=planJob!=null&&planJob.Result!=null&&planJob.Result.ContainsKey("plans");
        if(!plansReady&&planJob!=null&&!planJob.Running)active="Refresh power plans";
        plans.Text=active;plans.AccessibleDescription=active;
        Job power;plans.Busy=(!plansReady&&planJob!=null&&planJob.Running)||(tray.Jobs.TryGetValue("power",out power)&&power.Running);
    }
    void Home(){
        WatchReadings();
        var choices=tray.CreateMenu();
        long dismissedFromSelector=0;
        plans=Button("",0,0,BodyWidth,41,()=>{
            bool sameClick=dismissedFromSelector!=0&&(Stopwatch.GetTimestamp()-dismissedFromSelector)*1000.0/Stopwatch.Frequency<500;
            dismissedFromSelector=0;
            if(sameClick)return;
            if(choices.Visible){choices.Close();return;}
            if(plansReady){
                pageMotion.Settle();
                if(!plans.IsDisposed && plans.Parent==body && !choices.IsDisposed)
                    choices.Show(plans,new Point(0,plans.Height));
            }else tray.Run("plans",null,false);
        },body);
        choices.Closing+=(s,e)=>{if(e.CloseReason==ToolStripDropDownCloseReason.AppClicked&&plans.ClientRectangle.Contains(plans.PointToClient(Cursor.Position)))dismissedFromSelector=Stopwatch.GetTimestamp();};
        choices.Opened+=(s,e)=>plans.Expanded=true;
        plans.Symbol="power";plans.AccessibleName="Power plan";plans.ContextMenuStrip=choices;
        choices.Closed+=(s,e)=>{
            if(!plans.IsDisposed)plans.Expanded=false;
            if(refreshPlansOnClose)tray.Post(()=>{
                if(!IsDisposed&&page=="home"&&!plans.IsDisposed&&plans.ContextMenuStrip==choices)RefreshPlans();
            });
            QueueDismiss();
        };
        plans.Disposed+=(s,e)=>choices.Dispose();
        RefreshPlans();

        Job power;tray.Jobs.TryGetValue("power",out power);
        plans.Enabled=!tray.Updating&&(power==null||!power.Running);
        bool showError=power!=null&&!power.Running&&(!Has(power,"plans")||Failed(power));
        int room=BodyHeight-(showError?32:0);
        int planHeight=Math.Min(42,room/4);
        plans.Height=Pixels(planHeight);
        int strip=room>=210?32:25;
        sensors=Label(sensors==null||renderedPage!="home"?"Reading temperatures…":sensors.Text,0,planHeight+2,BodyWidth,strip,9,true,body);
        sensors.ForeColor=LinkColour;sensors.TextAlign=ContentAlignment.MiddleCenter;sensors.AutoEllipsis=true;
        var readings=new TrayReadings(this);
        readings.SetBounds(0,Pixels(planHeight+strip+2),Pixels(BodyWidth),Pixels(room-planHeight-strip-5));
        body.Controls.Add(readings);
        for(int i=1;i<Routes.Length;i++){
            int index=i-1;
            if(homeOrbits[index]==null)homeOrbits[index]=new TrayOrbit(index);
            var item=readings.Add(Routes[i],TabIcons[i],index,homeOrbits[index]);
            RefreshReading(item);
        }
        if(showError){
            var error=Label(power.Message,0,room,BodyWidth,32,9,false,body);
            error.AutoEllipsis=true;error.ForeColor=Color.FromArgb(255,185,178);
        }
        var count=Regex.Match(tweakCount,@"^(\d+) of (\d+) tweaks applied$");
        if(count.Success)header.Describe("Tech Lounge",count.Groups[1].Value,"/ "+count.Groups[2].Value,"Tweaks applied");
        else header.Describe("Tech Lounge","Quick actions","","Choose a tool below");
    }
    void RefreshReading(TrayReading item){
        string key=item.Route;
        if(key=="scan"&&estimate==null&&!tray.Jobs.ContainsKey("scan")&&tray.Jobs.ContainsKey("clean"))key="clean";
        Job job;tray.Jobs.TryGetValue(key,out job);
        bool busy=(job!=null&&job.Running)||(key=="scan"&&job==null&&estimate==null&&monitor!=null);
        string label=key=="connection"?"Speed test":key=="drivers"?"GPU drivers":key=="restore"?"Restore point":"Space to free";
        string value=key=="connection"?"No result yet":key=="drivers"?"Unavailable":"Not scanned";
        if(busy){
            value=key=="connection"?"Testing…":key=="restore"?"Saving…":key=="clean"?"Cleaning…":key=="scan"?"Scanning…":"Checking…";
            if(key=="drivers"&&job.Message!=null&&job.Message.StartsWith("Downloading",StringComparison.Ordinal)){
                var percent=Regex.Match(job.Message,@"\d+%");
                value=percent.Success?"Saving "+percent.Value:"Downloading";
            }
        }else if(key=="connection"&&tray.LastSpeedTest!=null){
            label="Last test";
            value=TrayMetricCard.Number(tray.LastSpeedTest.Result["download_mbps"],true)+" Mbps";
        }else if(key=="restore"){
            value=tray.RestorePoints.Summary;
        }else if(key=="drivers"&&tray.AutomaticDrivers.HasValue){
            switch(tray.AutomaticDrivers.Value){
                case DriverStatus.Checking:value="Checking…";busy=true;break;
                case DriverStatus.Current:value="Up to date";break;
                case DriverStatus.Update:value="Update ready";break;
                case DriverStatus.Manual:value="Manual check";break;
                case DriverStatus.Unavailable:value="Unavailable";break;
            }
        }else if(job!=null){
            if(Failed(job))value="Unavailable";
            else if(key=="scan"&&Has(job,"items"))value=CleanupAvailable(job);
            else if(key=="clean"&&Has(job,"freed")){label="Space freed";value=Convert.ToString(job.Result["freed"]);}
            else if(key=="connection"&&Has(job,"download_mbps")){
                var rate=TrayMetricCard.Number(job.Result["download_mbps"],true);
                label="Download";value=rate=="Unavailable"?rate:rate+" Mbps";
            }else if(key=="drivers"&&Has(job,"gpus")){
                bool current=true;int count=0;
                foreach(Data gpu in Rows(job,"gpus")){
                    string state=Convert.ToString(gpu["status"]);count++;
                    if(state=="update"){current=false;value="Update ready";break;}
                    current&=state=="current"||state=="ahead";
                }
                if(current&&count>0)value="Up to date";
            }else if(key=="drivers"&&Has(job,"ok"))value="Downloaded";
        }
        if(key=="scan"&&estimate!=null&&!busy)value=estimate;
        item.SetReading(label,value,busy);
    }
    internal void RefreshHomeDriver(){if(page=="home")JobChanged("drivers");}
    void RefreshHomeItem(string route){
        foreach(Control child in body.Controls)if(child is TrayReadings)
            foreach(TrayReading item in child.Controls)if(item.Route==route)RefreshReading(item);
    }
    internal void JobChanged(string action){
        if(action=="speed-servers"){if(refreshServers!=null)refreshServers();return;}
        if(action=="clean"||action=="scan")estimate=null;
        if(page=="home"){
            RefreshHomeItem(action=="clean"?"scan":action);
            if(action=="plans"&&plans!=null&&!plans.IsDisposed)RefreshPlans();
            else if(action=="power"||action=="updates")Render();
            return;
        }
        if(page!=action)return;
        if(page=="connection"&&connectionCards.Count==4){UpdateConnection();return;}
        Job job;
        if(tray.Jobs.TryGetValue(action,out job)&&job==displayedJob&&job.Running&&detailMessage!=null&&!detailMessage.IsDisposed){
            UpdateLoading(job);return;
        }
        Render();
    }
    internal void ShowDrivers(){Open("drivers");}
    void Open(string action){
        if(action=="scan"&&tray.Jobs.ContainsKey("clean")&&!tray.Jobs.ContainsKey("scan"))action="clean";
        // Preserve the running transition on repeat clicks. A cleanup review
        // and the Updates subpage still need a way back to their parent.
        if(action==page&&!review)return;
        review=false;
        page=action;
        if(page=="servers"&&SpeedNetwork==OoklaChoice)tray.Run("speed-servers",null,false);
        // A newer background result has no download details. Fetch those only
        // when the user opens Drivers, keeping any active job in place.
        Job job;tray.Jobs.TryGetValue(page,out job);
        bool checkDrivers=page=="drivers"&&(job==null||(!job.Running&&!tray.Updating&&tray.AutomaticDrivers.HasValue));
        if(checkDrivers||(page=="scan"&&job==null)){tray.Run(page,null,false);return;}
        Render();
    }
}
}
