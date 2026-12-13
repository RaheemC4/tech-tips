using System;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace TechLounge {
// The popup keeps each dot's phase across layout rebuilds and tab changes.
// Grow the tail behind it as work starts, without repositioning the dot.
sealed class TrayOrbit {
    readonly double idleSpeed;
    internal double Angle {get;private set;}
    internal double Activity {get;private set;}
    internal TrayOrbit(int index){idleSpeed=31+index*3;Angle=index*95-23;}
    internal void Advance(double seconds,bool busy){
        Activity+=((busy?1:0)-Activity)*(1-Math.Exp(-14*seconds));
        Angle=(Angle+seconds*(idleSpeed+(180-idleSpeed)*Activity))%360;
    }
}

// Four static readouts share one clock. Only their small icon areas animate.
sealed class TrayReadings:Control {
    readonly Popup popup;
    readonly Timer pulse=new Timer{Interval=15};
    readonly Stopwatch clock=new Stopwatch();
    internal bool Animating {get{return pulse.Enabled;}}
    internal TrayReadings(Popup owner){
        popup=owner;TabStop=false;BackColor=owner.BackColor;
        SetStyle(ControlStyles.Selectable,false);
        DoubleBuffered=true;
        pulse.Tick+=(s,e)=>{
            if(!Visible){pulse.Stop();return;}
            double seconds=Math.Min(.05,clock.Elapsed.TotalSeconds);
            clock.Restart();
            foreach(TrayReading item in Controls)item.Advance(seconds);
        };
    }
    internal TrayReading Add(string route,string symbol,int index,TrayOrbit orbit){
        var item=new TrayReading(popup,route,symbol,orbit);
        int x=index%2*(Width/2+popup.Pixels(11));
        int y=index/2*(Height/2+1);
        item.SetBounds(x,y,Width/2-popup.Pixels(11),Height/2-1);
        Controls.Add(item);return item;
    }
    void UpdateClock(){
        if(!Visible||!IsHandleCreated||!PopupMotion.Enabled()){pulse.Stop();return;}
        if(!pulse.Enabled){clock.Restart();pulse.Start();}
    }
    protected override void OnVisibleChanged(EventArgs e){base.OnVisibleChanged(e);UpdateClock();}
    protected override void OnHandleCreated(EventArgs e){base.OnHandleCreated(e);UpdateClock();}
    protected override void OnHandleDestroyed(EventArgs e){pulse.Stop();base.OnHandleDestroyed(e);}
    protected override void Dispose(bool disposing){if(disposing)pulse.Dispose();base.Dispose(disposing);}
    protected override void OnPaint(PaintEventArgs e){
        using(var line=new Pen(Color.FromArgb(23,Color.White))){
            int x=Width/2,y=Height/2,gap=popup.Pixels(10);
            e.Graphics.DrawLine(line,x,gap,x,Height-gap);
            e.Graphics.DrawLine(line,0,y,x-gap,y);
            e.Graphics.DrawLine(line,x+gap,y,Width,y);
        }
    }
}

sealed class TrayReading:Control {
    internal string Route {get;private set;}
    internal string Value {get;private set;}
    internal bool Busy {get;private set;}
    readonly Popup popup;
    readonly string symbol;
    readonly Color colour;
    internal readonly TrayOrbit Orbit;
    const TextFormatFlags Flags=TextFormatFlags.Left|TextFormatFlags.VerticalCenter|TextFormatFlags.SingleLine|
        TextFormatFlags.NoPrefix|TextFormatFlags.NoPadding|TextFormatFlags.EndEllipsis;
    internal TrayReading(Popup owner,string route,string glyph,TrayOrbit orbit){
        popup=owner;Route=route;symbol=glyph;Orbit=orbit;
        colour=TraySymbols.Colour(glyph);
        TabStop=false;AccessibleRole=AccessibleRole.StaticText;
        SetStyle(ControlStyles.Selectable,false);
        BackColor=owner.BackColor;DoubleBuffered=true;
    }
    internal void SetReading(string label,string value,bool busy){
        if(Text==label&&Value==value&&Busy==busy)return;
        Text=label;Value=value;Busy=busy;
        AccessibleName=label;AccessibleDescription=value;Invalidate();
    }
    internal void Advance(double seconds){
        Orbit.Advance(seconds,Busy);
        int size=popup.Pixels(40);
        Invalidate(new Rectangle(0,Height/2-size/2,size,size));
    }
    protected override void OnPaint(PaintEventArgs e){
        var g=e.Graphics;
        int cx=popup.Pixels(19),cy=Height/2,r=popup.Pixels(16);
        g.SmoothingMode=SmoothingMode.AntiAlias;
        var box=new Rectangle(cx-r,cy-r,r*2,r*2);
        using(var fill=new SolidBrush(Color.FromArgb(21,colour)))g.FillEllipse(fill,box);
        using(var ring=new Pen(Color.FromArgb(60,colour),1))g.DrawEllipse(ring,box);
        float sweep=(float)(47+68*Orbit.Activity);
        using(var arc=new Pen(Color.FromArgb(178+(int)(77*Orbit.Activity),colour),Math.Max(1,r*.082f))){
            arc.StartCap=arc.EndCap=LineCap.Round;
            g.DrawArc(arc,box,(float)Orbit.Angle-sweep,sweep);
        }
        double end=Orbit.Angle*Math.PI/180;
        float xDot=cx+(float)Math.Cos(end)*r,yDot=cy+(float)Math.Sin(end)*r;
        using(var glow=new SolidBrush(Color.FromArgb(47,colour)))g.FillEllipse(glow,xDot-r*.26f,yDot-r*.26f,r*.52f,r*.52f);
        using(var dot=new SolidBrush(colour))g.FillEllipse(dot,xDot-r*.105f,yDot-r*.105f,r*.21f,r*.21f);
        int half=popup.Pixels(9);
        TraySymbols.Draw(g,symbol,new Rectangle(cx-half,cy-half,half*2,half*2),colour);
        int x=popup.Pixels(45),w=Width-x;
        if(w<=0||e.ClipRectangle.Right<x)return;
        int h=popup.Pixels(21);
        TextRenderer.DrawText(g,Text,popup.FontAt(9,false),new Rectangle(x,cy-h,w,h),Color.FromArgb(178,194,218),Flags);
        var font=popup.FontAt(12,true);
        if(TextRenderer.MeasureText(g,Value,font,Size.Empty,Flags).Width>w)font=popup.FontAt(10,true);
        TextRenderer.DrawText(g,Value,font,new Rectangle(x,cy,w,h),Busy||Value=="Update ready"?colour:Color.FromArgb(237,244,255),Flags);
    }
}
}
