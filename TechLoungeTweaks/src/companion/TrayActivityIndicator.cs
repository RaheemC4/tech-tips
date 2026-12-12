using System;using System.Diagnostics;using System.Drawing;using System.Drawing.Drawing2D;using System.Windows.Forms;
namespace TechLounge {
sealed class TrayActivityIndicator:Control {
    readonly Timer frames=new Timer{Interval=16};readonly Stopwatch clock=new Stopwatch();readonly Color tint;readonly bool animate;
    internal TrayActivityIndicator(Color tint){this.tint=tint;animate=PopupMotion.Enabled();AccessibleRole=AccessibleRole.StaticText;AccessibleName="Action in progress";TabStop=false;SetStyle(ControlStyles.UserPaint|ControlStyles.OptimizedDoubleBuffer|ControlStyles.AllPaintingInWmPaint,true);frames.Tick+=(s,e)=>{SyncAnimation();if(frames.Enabled)Invalidate();};}
    void SyncAnimation(){if(frames==null||IsDisposed)return;if(Visible&&animate&&percent<0){clock.Start();if(!frames.Enabled)frames.Start();}else{frames.Stop();clock.Stop();}}
    protected override void OnVisibleChanged(EventArgs e){base.OnVisibleChanged(e);SyncAnimation();}
    int percent=-1;
    internal void Report(string message){
        int next=-1,n;
        if(message.EndsWith("%",StringComparison.Ordinal)&&
           int.TryParse(message.Substring(message.LastIndexOf(' ')+1).TrimEnd('%'),out n)&&n>=0&&n<=100)next=n;
        if(next==percent)return;
        percent=next;
        AccessibleName=percent<0?"Action in progress":percent+"% complete";
        SyncAnimation();Invalidate();
    }
    protected override void OnPaint(PaintEventArgs e){
        // WM_SETREDRAW can restore a handle without a visibility event.
        SyncAnimation();
        var popup=FindForm() as Popup;if(popup==null)return;
        var g=e.Graphics;popup.PaintBehind(this,g);
        g.SmoothingMode=SmoothingMode.AntiAlias;
        float stroke=popup.Pixels(2),y=Height/2f,pad=stroke;
        using(var track=new Pen(Color.FromArgb(42,tint),stroke)){
            track.StartCap=track.EndCap=LineCap.Round;
            g.DrawLine(track,pad,y,Width-pad,y);
        }
        if(percent>=0){
            if(percent>0)using(var pen=new Pen(tint,stroke)){
                pen.StartCap=pen.EndCap=LineCap.Round;
                g.DrawLine(pen,pad,y,pad+(Width-pad*2)*percent/100f,y);
            }
            return;
        }
        float t=animate?(float)(clock.Elapsed.TotalMilliseconds%1450/1450):.5f;
        float length=Width*.58f,left=t*(Width+length)-length;
        using(var brush=new LinearGradientBrush(new RectangleF(left,0,length,Height),tint,tint,0f)){
            brush.InterpolationColors=new ColorBlend{
                Positions=new[]{0f,.50f,.77f,1f},
                Colors=new[]{Color.FromArgb(0,tint),Color.FromArgb(140,tint),tint,Color.FromArgb(0,tint)}
            };
            using(var shine=new Pen(brush,stroke))g.DrawLine(shine,left,y,left+length,y);
        }
    }
    protected override void Dispose(bool disposing){if(disposing){frames.Stop();frames.Dispose();clock.Stop();}base.Dispose(disposing);}
}
}
