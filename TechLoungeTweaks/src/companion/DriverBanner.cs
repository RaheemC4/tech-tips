using System;
using System.Drawing;
using System.Runtime.InteropServices;
using System.Windows.Forms;

namespace TechLounge {
// The Windows notification centre can accept a toast without displaying a
// banner. Give each update its own short, non-activating desktop view.
sealed class DriverBanner:Form {
    [DllImport("shell32.dll")] static extern int SHQueryUserNotificationState(out int state);
    internal static bool DesktopReady(){
        const int acceptsNotifications=5;
        int state;
        return SHQueryUserNotificationState(out state)==0&&state==acceptsNotifications;
    }
    readonly float scale;
    int Pixels(int n){return (int)Math.Round(n*scale);}
    internal DriverBanner(DriverNotice notice,Action review){
        scale=PopupDpi.PointerScale();
        var area=Screen.FromPoint(Cursor.Position).WorkingArea;
        Text=AccessibleName=notice.Title;
        FormBorderStyle=FormBorderStyle.None;
        AutoScaleMode=AutoScaleMode.None;
        ShowInTaskbar=false;
        StartPosition=FormStartPosition.Manual;
        TopMost=true;
        DoubleBuffered=true;
        BackColor=Color.FromArgb(33,39,54);
        ForeColor=Color.FromArgb(245,248,255);
        int gap=Pixels(16),width=Math.Min(Pixels(374),area.Width-2*gap),height=Pixels(150);
        Bounds=new Rectangle(area.Right-width-gap,area.Bottom-height-gap,width,height);
        using(var outline=Popup.Round(ClientRectangle,Pixels(14)))Region=new Region(outline);
        var accent=Color.FromArgb(115,185,255);
        Caption("Tech Lounge Tweaks",42,11,9,accent);
        Caption(notice.Title,16,39,13,ForeColor);
        Caption(notice.Card,16,64,10,Color.FromArgb(197,210,232));
        int half=(width-2*gap-Pixels(8))/2;
        Button("Dismiss",gap,half,false,()=>Close());
        Button(notice.Amd?"View AMD driver":"Review update",width-gap-half,half,true,()=>{Close();review();});
    }
    void Caption(string text,int x,int y,int size,Color ink){
        var label=new Label{Text=text,Font=Popup.FontFor(size,size!=10,scale),AutoEllipsis=true,
            UseMnemonic=false,ForeColor=ink,TextAlign=ContentAlignment.MiddleLeft};
        label.SetBounds(Pixels(x),Pixels(y),Width-Pixels(x+12),Pixels(23));
        Controls.Add(label);
    }
    void Button(string text,int left,int width,bool primary,Action click){
        var button=new GlassButton{Text=text,AccessibleName=text,Primary=primary,BackColor=BackColor,
            Font=Popup.FontFor(10,true,scale),Tint=Color.FromArgb(36,111,242)};
        button.SetBounds(left,Pixels(99),width,Pixels(36));
        button.Click+=(s,e)=>click();
        Controls.Add(button);
    }
    protected override bool ShowWithoutActivation{get{return true;}}
    protected override CreateParams CreateParams{
        get{var cp=base.CreateParams;cp.ExStyle|=0x08000000|0x80;return cp;} // NOACTIVATE | TOOLWINDOW
    }
    protected override void OnPaint(PaintEventArgs e){
        base.OnPaint(e);
        TraySymbols.Draw(e.Graphics,"gpu",new Rectangle(Pixels(17),Pixels(13),Pixels(19),Pixels(19)),Color.FromArgb(115,185,255));
    }
}
}
