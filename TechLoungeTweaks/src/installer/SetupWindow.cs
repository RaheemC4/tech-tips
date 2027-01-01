using System;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Runtime.InteropServices;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Win32;
using TechLounge;

namespace TechLoungeSetup {
sealed class SetupWindow:Form {
    enum Page { Welcome, Progress, Complete, Cancelled, Error }
    const int W=736,H=506;
    static readonly Color Ink=Color.FromArgb(244,247,255),Muted=Color.FromArgb(193,204,225),
        Surface=Color.FromArgb(21,25,35),Field=Color.FromArgb(34,40,54),Border=Color.FromArgb(63,73,94),
        Good=Color.FromArgb(86,230,162),Tight=Color.FromArgb(255,214,92),Bad=Color.FromArgb(255,144,151);
    readonly Installation run;
    readonly bool explainApproval;
    readonly MountainArt art=new MountainArt();
    Bitmap banner;
    readonly Timer frames=new Timer(),delay=new Timer{Interval=160};
    readonly ToolTip tip=new ToolTip{InitialDelay=400,AutoPopDelay=14000};
    readonly TextBox path=new TextBox{BorderStyle=BorderStyle.None,BackColor=Field,ForeColor=Ink,
        Multiline=true,WordWrap=true,ScrollBars=ScrollBars.None,AcceptsReturn=false,AccessibleName="Install location"};
    readonly SetupButton primary,secondary,browse,reset,close,minimise;
    readonly bool motion;
    Page page;
    InstallSpace space;
    int revision;
    string problem="";
    float scale=1,displayed;
    bool Removing {get{return run.Removing;}}
    bool Choosing {get{return page==Page.Welcome&&!Removing;}}
    bool Busy {get{return page==Page.Progress;}}
    bool Relocating {get{return !String.IsNullOrEmpty(InstallLocation.Registered)&&
        !InstallLocation.Same(path.Text,InstallLocation.Registered);}}

    [DllImport("user32.dll")] static extern bool SystemParametersInfo(uint action,uint param,out bool value,uint flags);
    [DllImport("user32.dll")] static extern bool ReleaseCapture();
    [DllImport("user32.dll")] static extern IntPtr SendMessage(IntPtr window,int msg,IntPtr w,IntPtr l);
    [StructLayout(LayoutKind.Sequential)] struct Rect { public int left,top,right,bottom; }

    public SetupWindow(Installation runner){
        run=runner;
        explainApproval=runner.ExplainApproval;
        Text=Removing?"Uninstall Tech Lounge Tweaks":"Tech Lounge Tweaks Setup";
        Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        FormBorderStyle=FormBorderStyle.None;
        AutoScaleMode=AutoScaleMode.None;
        StartPosition=FormStartPosition.Manual;
        BackColor=Surface;
        DoubleBuffered=true;
        MaximizeBox=false;
        bool enabled;
        motion=SystemParametersInfo(0x1042,0,out enabled,0)&&enabled&&
            Convert.ToString(Registry.GetValue(@"HKEY_CURRENT_USER\Software\TechLoungeTweaks","ReduceMotion","0"))!="1";
        var accent=Accent();
        path.Text=runner.Root;
        path.TabIndex=0;
        Controls.Add(path);
        browse=new SetupButton(SetupButton.Kind.Secondary,"Browse…",Browse){TabIndex=1};
        reset=new SetupButton(SetupButton.Kind.Link,"Use default",()=>SelectPath(InstallLocation.Default)){TabIndex=2};
        secondary=new SetupButton(SetupButton.Kind.Secondary,"Cancel",Dismiss){TabIndex=3};
        primary=new SetupButton(Removing?SetupButton.Kind.Remove:SetupButton.Kind.Primary,
            Removing?"Uninstall":"Install",Proceed){TabIndex=4};
        minimise=new SetupButton(SetupButton.Kind.Minimise,"Minimise",()=>WindowState=FormWindowState.Minimized){TabIndex=5};
        close=new SetupButton(SetupButton.Kind.Close,"Close",Dismiss){TabIndex=6};
        foreach(var button in new[]{browse,reset,secondary,primary,minimise,close}){
            button.Accent=accent;
            Controls.Add(button);
        }
        path.TextChanged+=(s,e)=>{LayoutPath();QueueCheck();};
        path.GotFocus+=(s,e)=>Invalidate();
        path.LostFocus+=(s,e)=>Invalidate();
        path.KeyDown+=(s,e)=>{if(e.KeyCode==Keys.Enter){e.SuppressKeyPress=true;primary.PerformClick();}};
        frames.Interval=motion?33:125;
        frames.Tick+=(s,e)=>Progress();
        delay.Tick+=(s,e)=>{delay.Stop();CheckPath();};
        FormClosing+=(s,e)=>{if(Busy){e.Cancel=true;Dismiss();}};
        Shown+=(s,e)=>{if(Choosing){browse.Focus();CheckPath();}else secondary.Focus();};
        Activated+=(s,e)=>{if(Choosing&&space!=null&&!delay.Enabled)CheckPath();};
        MouseDown+=(s,e)=>{
            if(e.Button==MouseButtons.Left&&e.Y<P(185)){
                ReleaseCapture();
                SendMessage(Handle,0xA1,new IntPtr(2),IntPtr.Zero);
            }
        };
        var area=Screen.FromPoint(Cursor.Position).WorkingArea;
        Fit(PopupDpi.PointerScale(),area,new Point(area.Left+area.Width/2,area.Top+area.Height/2));
        ShowPage(Page.Welcome);
    }

    static Color Accent(){
        switch(Convert.ToString(Registry.GetValue(@"HKEY_CURRENT_USER\Software\TechLoungeTweaks","Theme","blue"))){
            case "purple":return Color.FromArgb(119,69,219);
            case "blurple":return Color.FromArgb(82,93,232);
            case "red":return Color.FromArgb(209,37,89);
            case "green":return Color.FromArgb(9,126,97);
            case "cyan":return Color.FromArgb(4,124,155);
            default:return Color.FromArgb(33,102,240);
        }
    }

    int P(int value){return (int)Math.Round(scale*value);}
    Rectangle Box(int x,int y,int width,int height){
        return Rectangle.FromLTRB(P(x),P(y),P(x+width),P(y+height));
    }
    void Fit(float dpi,Rectangle area,Point centre){
        scale=Math.Min(dpi,Math.Min((area.Width-20f)/W,(area.Height-20f)/H));
        if(banner!=null){banner.Dispose();banner=null;}
        SuspendLayout();
        int w=P(W),h=P(H);
        SetBounds(Math.Max(area.Left,Math.Min(centre.X-w/2,area.Right-w)),
            Math.Max(area.Top,Math.Min(centre.Y-h/2,area.Bottom-h)),w,h);
        using(var shape=SetupButton.Round(ClientRectangle,P(21)))Region=new Region(shape);
        close.Place(scale,Box(W-55,16,38,38));
        minimise.Place(scale,Box(W-97,16,38,38));
        browse.Place(scale,Box(579,250,125,52));
        reset.Place(scale,Box(584,198,125,37));
        primary.Place(scale,Box(554,432,150,52));
        secondary.Place(scale,Box(Busy||page==Page.Complete&&Removing?586:427,432,118,52));
        path.Font=TrayType.At(11,false,scale);
        LayoutPath();
        ResumeLayout();
        Invalidate();
    }
    void LayoutPath(){
        int width=P(470);
        int height=TextRenderer.MeasureText(path.Text+" ",path.Font,new Size(width,Int32.MaxValue),
            TextFormatFlags.TextBoxControl|TextFormatFlags.WordBreak|TextFormatFlags.NoPrefix).Height;
        height=Math.Min(P(62),Math.Max(path.Font.Height,height)+2);
        path.SetBounds(P(81),P(276)-height/2,width,height);
    }
    protected override void WndProc(ref Message m){
        if(m.Msg==0x02E0&&primary!=null){
            var r=(Rect)Marshal.PtrToStructure(m.LParam,typeof(Rect));
            var centre=new Point((r.left+r.right)/2,(r.top+r.bottom)/2);
            Fit((m.WParam.ToInt32()&65535)/96f,Screen.FromPoint(centre).WorkingArea,centre);
            m.Result=IntPtr.Zero;return;
        }
        base.WndProc(ref m);
    }

    void ShowPage(Page next){
        page=next;
        revision++;
        delay.Stop();
        frames.Stop();
        bool done=page==Page.Complete;
        primary.Visible=!Busy&&!(done&&Removing);
        primary.Enabled=!Choosing;
        primary.Text=done?"Open app":page==Page.Welcome?(Removing?"Uninstall":"Install"):"Try again";
        primary.AccessibleName=primary.Text;
        secondary.Text=Busy||page==Page.Welcome?"Cancel":"Done";
        secondary.AccessibleName=secondary.Text;
        secondary.Visible=secondary.Enabled=close.Enabled=!(Busy&&Removing);
        secondary.Bounds=Box(Busy||done&&Removing?586:427,432,118,52);
        path.Visible=Choosing;
        browse.Visible=Choosing||done&&!Removing;
        browse.Text=Choosing?"Browse…":"Show folder";
        browse.AccessibleName=browse.Text;
        reset.Visible=Choosing&&!InstallLocation.Same(path.Text,InstallLocation.Default);
        AcceptButton=Removing||Busy?secondary:primary;
        CancelButton=secondary;
        AccessibleDescription=Title()+" "+Subtitle()+" "+(page==Page.Welcome?ApprovalDetail()+" ":"")+path.Text;
        tip.RemoveAll();
        if(Busy){displayed=0;frames.Start();}
        else if(Choosing&&Visible)CheckPath();
        if(Visible&&!Choosing)(Removing||Busy?secondary:primary).Focus();
        Invalidate();
    }
    void SelectPath(string value){
        path.Text=value;
        path.Select(0,0);
        browse.Focus();
    }
    void Browse(){
        if(!Choosing){Launch(run.Root);return;}
        try{
            string value=FolderPicker.Choose(Handle,path.Text);
            if(value!=null)SelectPath(value);
        }catch(Exception){
            MessageBox.Show(this,"Windows couldn't open the folder picker. You can type the full path instead.",Text);
            path.Focus();
        }
    }
    void QueueCheck(){
        revision++;
        primary.Enabled=false;
        reset.Visible=Choosing&&!InstallLocation.Same(path.Text,InstallLocation.Default);
        space=null;
        problem="";
        tip.RemoveAll();
        delay.Stop();delay.Start();Invalidate();
    }
    async void CheckPath(){
        int version=++revision;
        string input=path.Text;
        InstallSpace checkedSpace=null;
        string error="";
        try{
            checkedSpace=await Task.Run(()=>InstallSpace.Read(InstallLocation.Normalize(input),false));
        }catch(Exception ex){
            error=ex is IOException?ex.Message:"Windows can't read this location. Choose another folder.";
        }
        if(IsDisposed||!Choosing||version!=revision)return;
        DisplaySpace(checkedSpace,error);
    }
    void DisplaySpace(InstallSpace checkedSpace,string error){
        space=checkedSpace;
        problem=error;
        primary.Enabled=space!=null&&space.Fits;
        string detail=space==null?problem:space.Detail;
        tip.SetToolTip(primary,detail);
        tip.SetToolTip(path,path.Text);
        path.AccessibleDescription=detail;
        AccessibleDescription=Title()+" "+Subtitle()+" "+ApprovalDetail()+" "+detail;
        Invalidate();
    }

    async void Proceed(){
        if(Busy)return;
        if(page==Page.Complete){if(!Removing&&Launch(Path.Combine(run.Root,"TechLounge.exe")))Close();return;}
        if(page!=Page.Welcome){ShowPage(Page.Welcome);return;}
        if(Choosing&&(space==null||!space.Fits))return;
        run.Reset(path.Text);
        ShowPage(Page.Progress);
        int result=await Task.Run(()=>run.Run());
        ShowPage(result==0?Page.Complete:result==1223?Page.Cancelled:Page.Error);
    }
    bool Launch(string target){
        try{Process.Start(new ProcessStartInfo(target){UseShellExecute=true,WorkingDirectory=run.Root});return true;}
        catch(Exception ex){MessageBox.Show(this,ex.Message,Text,MessageBoxButtons.OK,MessageBoxIcon.Information);return false;}
    }
    void Dismiss(){
        if(!Busy){Close();return;}
        if(!Removing&&run.Stage<3&&!run.CancelRequested)run.Cancel();
        Progress();
    }
    void Progress(){
        bool allow=!Removing&&!run.CancelRequested&&run.Stage<3;
        secondary.Enabled=close.Enabled=allow;
        if(!allow)secondary.Text=run.CancelRequested?"Stopping…":"Finishing…";
        float remaining=run.Percent-displayed;
        displayed+=motion&&remaining>1?remaining*.28f:remaining;
        AccessibleDescription=Stage()+" "+run.Percent+"%. "+ApprovalHint()+" "+ApprovalDetail();
        if(WindowState==FormWindowState.Normal)Invalidate(Box(25,190,W-50,212));
    }
    string Title(){
        switch(page){
            case Page.Progress:return Removing?"Uninstalling…":"Installing…";
            case Page.Complete:return Removing?"App uninstalled":"You’re all set";
            case Page.Cancelled:return "Installation cancelled";
            case Page.Error:return Removing?"Couldn’t uninstall":"Couldn’t install";
            default:return Removing?"Uninstall the app?":"Choose where to install";
        }
    }
    string ApprovalDetail(){
        if(!explainApproval)return "";
        return Removing?"DwmCheck.exe is unsigned. Windows may show “Unknown publisher”."
                       :"For Windows PowerShell, check that the publisher is Microsoft.";
    }
    string ApprovalHint(){
        if(!explainApproval)return "Setting up Tech Lounge Tweaks for your account.";
        return Removing?"Windows may ask to run DwmCheck.exe to remove the memory helper."
                       :"Windows may ask to run Windows PowerShell for memory checks.";
    }
    string Subtitle(){
        switch(page){
            case Page.Progress:return ApprovalHint();
            case Page.Complete:return Removing?"You can run setup again if you want to reinstall it.":"Open Tech Lounge Tweaks now or find it in the Start menu.";
            case Page.Cancelled:return "You can start again whenever you’re ready.";
            case Page.Error:return "Review the issue below before you try again.";
            default:return ApprovalHint();
        }
    }
    string Stage(){
        if(Removing)return run.Stage==0?"Preparing to uninstall":"Removing app files";
        if(run.CancelRequested)return "Cancelling installation";
        switch(run.Stage){
            case 1:return "Copying app files";
            case 2:return "Adding built-in tools";
            case 3:return "Creating shortcuts";
            case 4:return "Checking installed files";
            default:return "Checking the installer";
        }
    }

    void Line(Graphics g,string text,int x,int y,int w,int h,int size,bool bold,Color colour,bool right=false,bool wrap=false){
        var flags=TextFormatFlags.NoPrefix|TextFormatFlags.NoPadding|TextFormatFlags.VerticalCenter|
            (right?TextFormatFlags.Right:0)|(wrap?TextFormatFlags.WordBreak|TextFormatFlags.TextBoxControl:TextFormatFlags.SingleLine);
        TextRenderer.DrawText(g,text,TrayType.At(size,bold,scale),Box(x,y,w,h),colour,flags);
    }
    void Panel(Graphics g,Rectangle bounds,Color fill,Color stroke,int radius){
        using(var shape=SetupButton.Round(bounds,P(radius)))
        using(var brush=new SolidBrush(fill))
        using(var pen=new Pen(stroke,scale)){
            g.FillPath(brush,shape);
            g.DrawPath(pen,shape);
        }
    }
    void Folder(Graphics g,int x,int y){
        var state=g.Save();
        g.TranslateTransform(P(x),P(y));
        g.ScaleTransform(scale,scale);
        using(var pen=new Pen(Color.FromArgb(139,190,255),1.8f){LineJoin=LineJoin.Round}){
            g.DrawPolygon(pen,new[]{new Point(1,3),new Point(9,3),new Point(12,6),new Point(22,6),new Point(22,20),new Point(1,20)});
            g.DrawLine(pen,1,9,22,9);
        }
        g.Restore(state);
    }
    void Destination(Graphics g){
        bool action=Choosing||page==Page.Complete&&!Removing;
        string heading=Choosing?"Install location":Removing?"App location":"Installed in";
        Line(g,heading,34,199,524,34,14,true,Ink);
        Panel(g,Box(34,240,action?531:668,72),Field,path.Focused?Color.FromArgb(104,170,255):Border,13);
        Folder(g,49,264);
        if(!Choosing)Line(g,run.Root,81,244,action?469:606,64,11,false,Ink,false,true);
        if(Choosing){
            if(problem.Length>0)Line(g,problem,34,323,668,72,12,true,Bad,false,true);
            else if(space==null)Line(g,"Checking the drive…",34,326,668,30,12,false,Muted);
            else{
                Line(g,InstallSpace.Format(space.Required)+(space.Temporary?" needed for temporary files":" needed during setup"),34,326,387,30,12,false,Muted);
                var colour=!space.Fits?Bad:space.Tight?Tight:Good;
                Line(g,InstallSpace.Format(space.Free)+" free on "+space.Drive,426,326,276,30,12,true,colour,true);
                if(!space.Fits)Line(g,"Free up "+InstallSpace.Format(space.Required-space.Free)+(space.Temporary?" on "+space.Drive+" for temporary files.":" or choose a different drive."),34,360,668,36,12,true,Bad);
                else{
                    Line(g,ApprovalDetail(),34,358,668,24,11,false,Ink);
                    if(Relocating)Line(g,"Shortcuts will use this folder. Your previous copy will stay on disk.",34,382,668,24,11,false,Muted);
                }
            }
        }else if(Removing){
            Line(g,"Your Windows changes, preferences and undo history will stay on this PC.",34,323,668,34,11,false,Muted);
            Line(g,ApprovalDetail(),34,358,668,36,11,false,Ink);
        }else{
            Line(g,run.Warning??"Use the tray icon near the clock for quick actions and app updates.",34,327,668,63,12,false,run.Warning==null?Muted:Bad,false,true);
        }
    }
    void Status(Graphics g){
        if(Busy){
            Line(g,Stage(),34,215,545,42,15,true,Ink);
            Line(g,run.Percent+"%",580,215,122,42,15,true,Ink,true);
            var bar=Box(34,267,668,11);
            Panel(g,bar,Field,Border,6);
            if(displayed>0){
                bar.Width=Math.Max(P(6),(int)Math.Round(bar.Width*displayed/100f));
                using(var shape=SetupButton.Round(bar,P(6)))
                using(var brush=new LinearGradientBrush(bar,primary.Accent,Color.FromArgb(93,207,255),0f))
                    g.FillPath(brush,shape);
            }
            Folder(g,35,312);
            Line(g,run.Root,71,296,628,68,11,false,Muted,false,true);
            Line(g,ApprovalDetail(),34,368,668,32,11,false,Ink);
        }else if(page==Page.Error){
            Line(g,"What happened",34,206,668,36,14,true,Bad);
            Line(g,run.Error??"Close the app and try again.",34,248,668,140,12,false,Ink,false,true);
        }else if(page==Page.Cancelled){
            Line(g,"Setup stopped before switching versions.",34,212,668,40,14,true,Ink);
            Line(g,"Choose Try again to review the location or Done to exit setup.",34,256,668,65,12,false,Muted,false,true);
        }else{
            Line(g,"Removed",34,207,668,32,14,true,Ink);
            Line(g,"The desktop app, Start menu shortcut and tray icon.",34,240,668,34,12,false,Muted);
            Line(g,"Kept on this PC",34,303,668,32,14,true,Ink);
            Line(g,"Your Windows changes, preferences and undo history.",34,336,668,34,12,false,Muted);
        }
    }
    // Use the same pixels for the window and the rounded controls over the sky.
    internal void PaintSurface(Graphics g,Rectangle bounds){
        g.Clear(Surface);
        var panel=Box(0,0,W,202);
        if(!bounds.IntersectsWith(panel))return;
        if(banner==null){
            banner=new Bitmap(panel.Width,panel.Height);
            using(var background=Graphics.FromImage(banner)){
                background.Clear(Surface);
                background.SmoothingMode=SmoothingMode.AntiAlias;
                art.Paint(background,panel,Box(32,29,50,50),Surface);
            }
        }
        g.DrawImageUnscaled(banner,-bounds.X,-bounds.Y);
    }
    protected override void OnPaint(PaintEventArgs e){
        var g=e.Graphics;
        g.SmoothingMode=SmoothingMode.AntiAlias;
        PaintSurface(g,ClientRectangle);
        Line(g,"Tech Lounge Tweaks",96,31,400,46,15,true,Ink);
        Line(g,Title(),32,95,678,51,25,true,Ink);
        Line(g,Subtitle(),34,148,670,34,12,false,Ink);
        if(page==Page.Welcome||page==Page.Complete&&!Removing)Destination(g);
        else Status(g);
        using(var pen=new Pen(Color.FromArgb(52,60,77),scale))g.DrawLine(pen,P(34),P(410),P(702),P(410));
        string foot=page==Page.Complete?(Removing?"Uninstalled":"Installed"):
                    Choosing&&space!=null?"Installed size  "+InstallSpace.Format(space.Installed):
                    Removing?"Tech Lounge Tweaks":"For your Windows account";
        if(page==Page.Complete){
            using(var pen=new Pen(Good,2*scale){StartCap=LineCap.Round,EndCap=LineCap.Round}){
                g.DrawEllipse(pen,Box(35,448,20,20));
                g.DrawLines(pen,new[]{new Point(P(40),P(458)),new Point(P(44),P(462)),new Point(P(50),P(454))});
            }
        }
        Line(g,foot,page==Page.Complete?66:34,438,342,40,12,true,page==Page.Complete?Good:Muted);
        base.OnPaint(e);
    }
    protected override void Dispose(bool disposing){
        if(disposing){revision++;frames.Dispose();delay.Dispose();tip.Dispose();if(banner!=null)banner.Dispose();art.Dispose();}
        base.Dispose(disposing);
    }
}
}
