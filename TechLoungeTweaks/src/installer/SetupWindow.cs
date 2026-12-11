using System;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Win32;

namespace TechLoungeSetup {
sealed class SoftButton:Control,IButtonControl {
    public Color Accent;
    public bool Primary,CloseButton;
    float hover,pressed;
    bool over,down;
    readonly System.Windows.Forms.Timer timer=new System.Windows.Forms.Timer{Interval=16};
    public DialogResult DialogResult{get;set;}
    public void NotifyDefault(bool value){Invalidate();}
    public void PerformClick(){if(Enabled&&Visible)OnClick(EventArgs.Empty);}
    public SoftButton(){SetStyle(ControlStyles.SupportsTransparentBackColor|ControlStyles.UserPaint|ControlStyles.OptimizedDoubleBuffer|ControlStyles.AllPaintingInWmPaint|ControlStyles.Selectable,true);TabStop=true;AccessibleRole=AccessibleRole.PushButton;BackColor=Color.Transparent;ForeColor=Color.FromArgb(235,242,252);Cursor=Cursors.Hand;Font=new Font("Segoe UI",10,FontStyle.Bold);timer.Tick+=(s,e)=>{hover+=((over?1:0)-hover)*.28f;pressed+=((down?1:0)-pressed)*.35f;if(Math.Abs(hover-(over?1:0))<.02&&Math.Abs(pressed-(down?1:0))<.02){hover=over?1:0;pressed=down?1:0;timer.Stop();}Invalidate();};}
    protected override void OnKeyDown(KeyEventArgs e){base.OnKeyDown(e);if(e.KeyCode==Keys.Space){down=true;Invalidate();e.Handled=true;}}
    protected override void OnKeyUp(KeyEventArgs e){base.OnKeyUp(e);if(e.KeyCode==Keys.Space){down=false;Invalidate();PerformClick();e.Handled=true;}}
    protected override void OnMouseEnter(EventArgs e){base.OnMouseEnter(e);over=true;if(SetupWindow.Motion)timer.Start();else{hover=1;Invalidate();}}
    protected override void OnMouseLeave(EventArgs e){base.OnMouseLeave(e);over=false;down=false;if(SetupWindow.Motion)timer.Start();else{hover=0;Invalidate();}}
    protected override void OnMouseDown(MouseEventArgs e){base.OnMouseDown(e);down=true;if(SetupWindow.Motion)timer.Start();else pressed=1;Invalidate();}
    protected override void OnMouseUp(MouseEventArgs e){base.OnMouseUp(e);down=false;if(SetupWindow.Motion)timer.Start();else pressed=0;Invalidate();}
    protected override void OnPaintBackground(PaintEventArgs e){base.OnPaintBackground(e);}
    protected override void OnPaint(PaintEventArgs e){
        e.Graphics.SmoothingMode=SmoothingMode.AntiAlias;int inset=(int)Math.Round(pressed*2);var box=new Rectangle(inset,inset,Width-1-2*inset,Height-1-2*inset);
        Color fill=Primary?SetupWindow.Blend(Accent,Color.White,.07f*hover):CloseButton?Color.FromArgb(195,12,16,31):Color.FromArgb((int)(20+hover*22),180,202,235);
        using(var p=SetupWindow.Round(box,11))using(var b=new SolidBrush(fill))e.Graphics.FillPath(b,p);
        TextRenderer.DrawText(e.Graphics,Text,Font,box,Enabled?ForeColor:Color.FromArgb(125,145,170),TextFormatFlags.HorizontalCenter|TextFormatFlags.VerticalCenter|TextFormatFlags.NoPrefix);
        if(Focused&&ShowFocusCues)ControlPaint.DrawFocusRectangle(e.Graphics,Rectangle.Inflate(box,-5,-5),ForeColor,BackColor);
    }
    protected override void Dispose(bool disposing){if(disposing){timer.Dispose();Font.Dispose();}base.Dispose(disposing);}
}

sealed class SetupWindow:Form {
    [DllImport("user32.dll")] static extern bool SystemParametersInfo(uint action,uint param,ref int result,uint flags);
    [DllImport("user32.dll")] static extern bool ReleaseCapture();
    [DllImport("user32.dll")] static extern IntPtr SendMessage(IntPtr window,uint message,IntPtr wparam,IntPtr lparam);
    public static bool Motion {get{int value=1;return SystemParametersInfo(0x1042,0,ref value,0)&&value!=0;}}
    readonly Installation install;
    readonly bool animate=Motion;
    readonly MountainArt art=new MountainArt();
    readonly Color accent;
    readonly SoftButton primary,secondary,minimise,close;
    readonly System.Windows.Forms.Timer frames=new System.Windows.Forms.Timer{Interval=16};
    readonly Stopwatch clock=new Stopwatch();
    string screen="welcome";
    float displayed;
    int previousStage=-1;
    long stageAt,hideAt;
    bool hiding,minimising,allowClose;
    int restingTop;
    readonly Font title=new Font("Segoe UI",30,FontStyle.Bold,GraphicsUnit.Pixel),body=new Font("Segoe UI",14,FontStyle.Regular,GraphicsUnit.Pixel),small=new Font("Segoe UI",12,FontStyle.Regular,GraphicsUnit.Pixel),bold=new Font("Segoe UI",14,FontStyle.Bold,GraphicsUnit.Pixel),brand=new Font("Segoe UI",15,FontStyle.Bold,GraphicsUnit.Pixel);
    static readonly string[] Titles={"Preparing your setup","Installing the desktop app","Adding bundled tools","Setting up quick actions","Checking everything is ready"};
    static readonly string[] Descriptions={"Checking the install location and unpacking the essentials.","Putting the full Tech Lounge toolkit in place.","Installing the tools included with your app. No extra download.","Creating your shortcuts and setting up delayed startup.","Verifying the installed app and tray companion."};
    public SetupWindow(Installation runner){
        install=runner;accent=runner.Removing?Color.FromArgb(222,65,89):ReadAccent();
        Text=runner.Removing?"Uninstall Tech Lounge Tweaks":"Tech Lounge Tweaks Setup";
        AccessibleDescription=runner.Removing?"Remove the desktop app, shortcuts and tray. Your settings and Windows changes stay in place.":"Install the desktop app, tray quick actions and automatic updates. The tray starts quietly after sign-in.";
        Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        AutoScaleMode=AutoScaleMode.Dpi;ClientSize=new Size(680,572);FormBorderStyle=FormBorderStyle.None;StartPosition=FormStartPosition.CenterScreen;BackColor=Color.FromArgb(20,24,34);DoubleBuffered=true;Font=body;
        primary=Button(runner.Removing?"Uninstall":"Install",526,508,124,44,true,()=>{if(screen=="welcome"||screen=="error"||screen=="cancelled")BeginInstall();else if(screen=="complete")OpenApp();});
        secondary=Button("Cancel",402,508,112,44,false,()=>{if(screen=="progress")RequestCancel();else Dismiss(false);});
        minimise=Button("−",584,20,33,30,false,()=>Dismiss(true));minimise.CloseButton=true;minimise.AccessibleName="Minimise setup";
        close=Button("×",623,20,33,30,false,()=>{if(screen=="progress")RequestCancel();else Dismiss(false);});close.CloseButton=true;close.AccessibleName="Close setup";
        AcceptButton=runner.Removing?secondary:primary;CancelButton=secondary;
        frames.Tick+=(s,e)=>TickFrame();clock.Start();
        FormClosing+=(s,e)=>{if(!allowClose&&screen=="progress"){e.Cancel=true;RequestCancel();}};
        Resize+=(s,e)=>{if(WindowState==FormWindowState.Normal&&Opacity<1&&!hiding){Opacity=1;Top=restingTop;}};
        MouseDown+=(s,e)=>{if(e.Button==MouseButtons.Left&&e.Y<80){ReleaseCapture();SendMessage(Handle,0xA1,new IntPtr(2),IntPtr.Zero);}};
        Shown+=(s,e)=>{restingTop=Top;};
    }
    static Color ReadAccent(){var names=new System.Collections.Generic.Dictionary<string,string>{{"blue","#2f7dff"},{"blurple","#5865f2"},{"purple","#8b5cf6"},{"red","#ff2d6b"},{"green","#16c98a"},{"cyan","#12b6cf"}};using(var k=Registry.CurrentUser.OpenSubKey(@"Software\TechLoungeTweaks")){string name=k==null?"blue":Convert.ToString(k.GetValue("Theme","blue"));return ColorTranslator.FromHtml(names.ContainsKey(name)?names[name]:names["blue"]);}}
    SoftButton Button(string text,int x,int y,int w,int h,bool main,Action action){var button=new SoftButton{Text=text,Accent=Blend(accent,Color.Black,.13f),Primary=main};button.SetBounds(x,y,w,h);button.Click+=(s,e)=>action();Controls.Add(button);return button;}
    public static Color Blend(Color a,Color b,float t){return Color.FromArgb((int)(a.R+(b.R-a.R)*t),(int)(a.G+(b.G-a.G)*t),(int)(a.B+(b.B-a.B)*t));}
    public static GraphicsPath Round(Rectangle r,int radius){var p=new GraphicsPath();int d=radius*2;p.AddArc(r.X,r.Y,d,d,180,90);p.AddArc(r.Right-d,r.Y,d,d,270,90);p.AddArc(r.Right-d,r.Bottom-d,d,d,0,90);p.AddArc(r.X,r.Bottom-d,d,d,90,90);p.CloseFigure();return p;}
    protected override void OnResize(EventArgs e){base.OnResize(e);if(Width>0&&Height>0)using(var path=Round(ClientRectangle,20)){var old=Region;Region=new Region(path);if(old!=null)old.Dispose();}}
    async void BeginInstall(){
        if(screen=="progress")return;
        // A runner owns exactly one engine invocation. Failed or cancelled setup
        // can be restarted by launching setup again, without overlapping work.
        screen="progress";primary.Visible=false;secondary.Visible=!install.Removing;close.Enabled=!install.Removing;secondary.Text="Cancel";displayed=0;previousStage=-1;frames.Interval=animate?16:100;frames.Start();Invalidate();
        int result=await Task.Run(()=>install.Run());
        screen=result==0?"complete":result==1223?"cancelled":"error";frames.Stop();displayed=install.Percent;
        primary.Visible=result==0&&!install.Removing;primary.Text="Open app";secondary.Visible=true;AcceptButton=primary.Visible?primary:secondary;secondary.Text="Done";secondary.Enabled=true;close.Enabled=true;Invalidate();
    }
    void RequestCancel(){if(install.Removing)return;if(install.Stage>=3){secondary.Text="Finishing…";secondary.Enabled=false;return;}install.Cancel();secondary.Text="Cancelling…";secondary.Enabled=false;Invalidate();}
    void OpenApp(){try{Process.Start(new ProcessStartInfo(Path.Combine(install.Root,"TechLounge.exe")){UseShellExecute=true});Dismiss(false);}catch(Exception ex){MessageBox.Show(this,ex.Message,"Tech Lounge",MessageBoxButtons.OK,MessageBoxIcon.Information);}}
    void Dismiss(bool minimiseWindow){
        if(hiding)return;restingTop=Top;minimising=minimiseWindow;
        if(!animate){if(minimiseWindow)WindowState=FormWindowState.Minimized;else{allowClose=true;Close();}return;}
        hiding=true;hideAt=clock.ElapsedMilliseconds;frames.Interval=16;frames.Start();
    }
    void TickFrame(){
        if(hiding){float t=Math.Min(1,(clock.ElapsedMilliseconds-hideAt)/180f);Opacity=1-t;Top=restingTop+(int)(12*t*t);if(t>=1){hiding=false;if(minimising){WindowState=FormWindowState.Minimized;Top=restingTop;Opacity=1;}else{allowClose=true;Close();return;}}}
        if(screen=="progress"){
            if(previousStage!=install.Stage){previousStage=install.Stage;stageAt=clock.ElapsedMilliseconds;AccessibleDescription=install.Removing?"Removing Tech Lounge Tweaks":Titles[install.Stage]+". "+Descriptions[install.Stage];AccessibilityNotifyClients(AccessibleEvents.DescriptionChange,-1);}
            displayed=animate?displayed+(install.Percent-displayed)*.18f:install.Percent;
            if(!hiding)frames.Interval=WindowState==FormWindowState.Minimized?200:animate?16:100;
            if(WindowState!=FormWindowState.Minimized)Invalidate(new Rectangle(0,ClientSize.Width*215/680,ClientSize.Width,ClientSize.Width*264/680));
        }else if(!hiding)frames.Stop();
    }
    void TextLine(Graphics g,string text,Font font,int x,int y,int width,int height,Color color){using(var brush=new SolidBrush(color))using(var format=new StringFormat{Trimming=StringTrimming.EllipsisCharacter})g.DrawString(text,font,brush,new RectangleF(x,y,width,height),format);}
    void Surface(Graphics g,Rectangle r,int radius,Color color){using(var p=Round(r,radius))using(var b=new SolidBrush(color))g.FillPath(b,p);}
    protected override void OnPaint(PaintEventArgs e){
        base.OnPaint(e);var g=e.Graphics;var saved=g.Save();g.SmoothingMode=SmoothingMode.AntiAlias;
        // Paint in logical pixels so the owner-drawn content follows Windows DPI.
        float scale=ClientSize.Width/680f;g.ScaleTransform(scale,scale);

        g.Clear(BackColor);
        bool remove=install.Removing;
        var white=Color.FromArgb(242,245,255);var muted=Color.FromArgb(183,197,221);
        art.Paint(g,new Rectangle(0,0,680,210),new Rectangle(40,98,76,76),BackColor);
        string heading=screen=="welcome"?Text:screen=="progress"?(remove?"Removing Tech Lounge":"Installing Tech Lounge"):screen=="complete"?(remove?"Tech Lounge removed":"You’re all set"):screen=="cancelled"?"Installation cancelled":"Something needs attention";
        if(!remove&&screen=="welcome")heading="Install Tech Lounge Tweaks";
        TextLine(g,heading,title,38,192,620,48,white);
        if(screen=="welcome"){
            TextLine(g,remove?"Remove the desktop app, tray companion and shortcuts.":"Get the desktop app, tray shortcuts and automatic updates.",body,40,246,600,40,muted);
            Surface(g,new Rectangle(40,300,600,151),16,Color.FromArgb(10,Color.White));
            TextLine(g,remove?"App location":"Install location",bold,62,316,555,24,white);
            string local=Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            string location=install.Root.StartsWith(local+"\\",StringComparison.OrdinalIgnoreCase)?"Local AppData   ›   "+install.Root.Substring(local.Length+1).Replace("\\","   ›   "):install.Root;
            TextLine(g,location,body,62,341,552,26,muted);
            using(var pen=new Pen(Color.FromArgb(21,Color.White)))g.DrawLine(pen,62,375,618,375);
            TextLine(g,remove?"Your changes stay in place":"Ready after sign-in",bold,62,389,555,24,white);
            TextLine(g,remove?"Windows tweaks, preferences and saved undo data are kept.":"Tech Lounge starts quietly in the system tray.",body,62,414,558,26,muted);
        }else if(screen=="progress"&&remove){
            Surface(g,new Rectangle(40,275,600,148),15,Color.FromArgb(9,Color.White));
            TextLine(g,install.Stage==0?"Preparing to uninstall":"Removing the app and shortcuts…",bold,62,309,540,32,white);
            Surface(g,new Rectangle(62,365,556,7),3,Color.FromArgb(20,Color.White));
            if(displayed>2)Surface(g,new Rectangle(62,365,(int)(556*displayed/100),7),3,accent);
        }else if(screen=="progress"){
            g.TranslateTransform(0,22);
            int stage=Math.Max(0,Math.Min(4,install.Stage));Surface(g,new Rectangle(40,228,600,231),15,Color.FromArgb(9,Color.White));
            TextLine(g,"STEP "+(stage+1)+" OF 5",small,62,246,500,22,Color.FromArgb(166,204,255));
            TextLine(g,install.CancelRequested?"Cancelling safely…":Titles[stage],bold,62,281,480,28,white);TextLine(g,install.Percent+"%",body,573,281,50,28,Color.FromArgb(166,204,255));
            Surface(g,new Rectangle(62,322,556,7),3,Color.FromArgb(20,Color.White));int width=(int)(556*displayed/100);
            if(width>6){Surface(g,new Rectangle(62,322,width,7),3,accent);if(animate){var old=g.Clip;g.SetClip(new Rectangle(62,322,width,7));float x=62+(clock.ElapsedMilliseconds%2200)/2200f*(width+100)-100;using(var shine=new LinearGradientBrush(new RectangleF(x,322,100,7),Color.Transparent,Color.FromArgb(130,Color.White),0f))g.FillRectangle(shine,x,322,100,7);g.Clip=old;old.Dispose();}}
            TextLine(g,Descriptions[stage],small,62,344,550,32,muted);
            int shift=animate?(int)(6*Math.Max(0,1-(clock.ElapsedMilliseconds-stageAt)/250f)):0;
            for(int i=Math.Max(0,stage-1);i<=stage;i++)TextLine(g,(i<stage?"✓  ":"•  ")+Titles[i]+(i<stage?" · Complete":""),small,62,388+(i-Math.Max(0,stage-1))*27+shift,550,25,i==stage?white:muted);
            g.TranslateTransform(0,-22);
        }else if(screen=="complete"&&remove){
            TextLine(g,"Your Windows tweaks and saved preferences are unchanged.",body,40,267,600,64,muted);
        }else if(screen=="complete"){
            TextLine(g,"✓   Desktop app installed\n\n✓   Quick actions available in your system tray\n\n✓   Automatic app updates ready",body,43,266,590,135,white);
            TextLine(g,install.Warning??"Open the app now, or find Tech Lounge in your Start menu.",body,43,403,590,60,muted);
        }else TextLine(g,install.Error??"Setup stopped. You can run it again when you’re ready.",body,43,250,590,170,white);
        using(var shade=new SolidBrush(Color.FromArgb(25,8,17,30)))g.FillRectangle(shade,0,488,680,84);
        TextLine(g,screen=="progress"?(remove?"Uninstalling":"Installing on this PC"):"Windows 11 · 64-bit",small,30,524,300,25,muted);
        g.Restore(saved);
    }
    protected override void Dispose(bool disposing){if(disposing){frames.Dispose();art.Dispose();title.Dispose();body.Dispose();small.Dispose();bold.Dispose();brand.Dispose();}base.Dispose(disposing);}
}
}
