using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;
namespace TechLounge {
// Fixed content area; every item is laid out together without scrollbars.
sealed class TrayBodyPanel:Panel {
    protected override void WndProc(ref Message message){TrayGeometry.DiscardCopiedPixels(ref message,true);base.WndProc(ref message);}
    public TrayBodyPanel(){AutoScroll=false;DoubleBuffered=true;SetStyle(ControlStyles.ResizeRedraw,true);}
}
sealed class TrayCheckBox:CheckBox {
    public Color Tint;
    readonly TrayTween hover,mark;
    public TrayCheckBox(){
        hover=new TrayTween(this);mark=new TrayTween(this);
        AutoSize=false;FlatStyle=FlatStyle.Flat;Cursor=PopupDpi.HandCursor();
        SetStyle(ControlStyles.UserPaint|ControlStyles.OptimizedDoubleBuffer|ControlStyles.AllPaintingInWmPaint,true);
    }
    protected override void OnMouseEnter(EventArgs e){base.OnMouseEnter(e);hover.To(1,110);}
    protected override void OnMouseLeave(EventArgs e){base.OnMouseLeave(e);hover.To(0,150);}
    protected override void OnCheckedChanged(EventArgs e){
        mark.To(Checked?1:0,165,Parent==null||!IsHandleCreated);
        base.OnCheckedChanged(e);
    }
    protected override void Dispose(bool disposing){if(disposing){hover.Dispose();mark.Dispose();}base.Dispose(disposing);}
    protected override void OnPaint(PaintEventArgs e){
        var popup=FindForm() as Popup;if(popup==null)return;
        var g=e.Graphics;popup.PaintBehind(this,g);g.SmoothingMode=SmoothingMode.AntiAlias;
        bool focus=Focused&&ShowFocusCues;
        float f=mark.Value;
        int size=popup.Pixels(17),left=popup.Pixels(1),top=(Height-size)/2;
        if(hover.Value>0||focus){
            using(var shape=Popup.Round(new Rectangle(1,1,Width-3,Height-3),popup.Pixels(8))){
                using(var fill=new SolidBrush(Color.FromArgb((int)(hover.Value*19),Color.White)))g.FillPath(fill,shape);
                if(focus)using(var pen=new Pen(Color.FromArgb(145,205,255),2))g.DrawPath(pen,shape);
            }
        }
        float k=(float)Math.Sin(Math.PI*f)*popup.Pixels(1);
        var box=new Rectangle(left-(int)k,top-(int)k,size+2*(int)k,size+2*(int)k);
        using(var shape=Popup.Round(box,popup.Pixels(5))){
        using(var pen=new Pen(Color.FromArgb((int)(150*(1-f)),170,186,210),Math.Max(1,size/12f)))
            g.DrawPath(pen,shape);
        if(f>0){
            var colour=TrayPalette.IsBlue(Tint)?Color.FromArgb(14,95,255):TrayPalette.Action(Tint);
            using(var fill=new SolidBrush(Color.FromArgb((int)(255*f),colour)))g.FillPath(fill,shape);
            var state=g.Save();
            g.SetClip(new RectangleF(left,top,size*f,size),CombineMode.Intersect);
            TraySymbols.Draw(g,"check",new Rectangle(left,top,size,size),TrayPalette.Ink(colour));
            g.Restore(state);
        }
        }
        int x=popup.Pixels(29);
        using(var line=new Pen(Color.FromArgb(19,Color.White)))g.DrawLine(line,x,Height-1,Width,Height-1);
        var parts=Text.Split(new[]{" · "},StringSplitOptions.None);
        const TextFormatFlags flags=TextFormatFlags.VerticalCenter|TextFormatFlags.SingleLine|TextFormatFlags.EndEllipsis|
            TextFormatFlags.NoPrefix|TextFormatFlags.NoPadding|TextFormatFlags.PreserveGraphicsClipping|TextFormatFlags.PreserveGraphicsTranslateTransform;
        int right=Width-popup.Pixels(1);
        if(parts.Length==2){
            var font=popup.FontAt(9,false);
            int w=TextRenderer.MeasureText(g,parts[1],font,new Size(int.MaxValue,int.MaxValue),flags&~TextFormatFlags.EndEllipsis).Width+2;
            TextRenderer.DrawText(g,parts[1],font,new Rectangle(right-w,0,w,Height),
                Checked?Color.FromArgb(185,205,234):Color.FromArgb(164,178,200),flags|TextFormatFlags.Right);
            right-=w+popup.Pixels(8);
        }
        TextRenderer.DrawText(g,parts[0],Font,new Rectangle(x,0,Math.Max(1,right-x),Height),ForeColor,flags);
    }
}
sealed class TrayGpuCard:Control {
    readonly string name,installed,latest,status;
    internal readonly bool Checking,Stale;
    internal bool Featured;
    internal bool Green {get{return status=="current"||status=="ahead";}}
    internal string StatusText {get{return Checking?"Checking":Stale?"Last result":status=="current"?"Up to date":status=="ahead"?"Newer":status=="update"?"Update available":"Couldn’t verify";}}
    const TextFormatFlags LabelFlags=TextFormatFlags.NoPadding|TextFormatFlags.NoPrefix|TextFormatFlags.PreserveGraphicsClipping|TextFormatFlags.PreserveGraphicsTranslateTransform;
    static int NameHeight(string text,Popup popup,int width,int size=10){
        return Math.Max(popup.Pixels(20),TextRenderer.MeasureText(text,popup.FontAt(size,true),
            new Size(Math.Max(1,width-popup.Pixels(26)),int.MaxValue),TextFormatFlags.WordBreak|LabelFlags).Height);
    }
    internal static int HeightFor(System.Collections.Generic.Dictionary<string,object> gpu,Popup popup,int width){
        return 44+popup.Logical(NameHeight(Convert.ToString(gpu["name"]),popup,popup.Pixels(width)))+
            (Convert.ToString(gpu["status"])=="update"?18:0);
    }
    public TrayGpuCard(System.Collections.Generic.Dictionary<string,object> gpu,bool checking=false,bool stale=false){
        Checking=checking;Stale=stale;
        name=Convert.ToString(gpu["name"]);installed=Convert.ToString(gpu["installed"]);
        latest=gpu.ContainsKey("latest")?Convert.ToString(gpu["latest"]):"";
        status=Convert.ToString(gpu["status"]);
        AccessibleRole=AccessibleRole.Grouping;AccessibleName=name;TabStop=false;
        AccessibleDescription="Installed "+installed+". "+StatusText+(status=="update"&&latest!=""?". Latest "+latest:"");
        SetStyle(ControlStyles.UserPaint|ControlStyles.OptimizedDoubleBuffer|ControlStyles.AllPaintingInWmPaint,true);
    }
    protected override void OnPaint(PaintEventArgs e){
        var popup=FindForm() as Popup;if(popup==null)return;
        var g=e.Graphics;popup.PaintBehind(this,g);
        g.SmoothingMode=SmoothingMode.AntiAlias;
        int pad=popup.Pixels(13),textWidth=Width-pad*2,top=popup.Pixels(9);
        if(Featured){
            var textFlags=LabelFlags|TextFormatFlags.VerticalCenter;
            int icon=popup.Pixels(35),left=popup.Pixels(46);
            int h=Math.Min(Height-popup.Pixels(69),Math.Max(popup.Pixels(25),NameHeight(name,popup,Width-left+popup.Pixels(26),11)));
            using(var tile=Popup.Round(new Rectangle(0,popup.Pixels(13),icon,icon),popup.Pixels(11)))
            using(var fill=new SolidBrush(Color.FromArgb(34,TraySymbols.Colour("gpu"))))g.FillPath(fill,tile);
            TraySymbols.Draw(g,"gpu",new Rectangle(popup.Pixels(8),popup.Pixels(21),popup.Pixels(19),popup.Pixels(19)),TraySymbols.Colour("gpu"));
            TextRenderer.DrawText(g,name,popup.FontAt(11,true),new Rectangle(left,popup.Pixels(7),Width-left,h),
                popup.ForeColor,textFlags|TextFormatFlags.WordBreak|TextFormatFlags.EndEllipsis);
            if(h<=popup.Pixels(28))
                TextRenderer.DrawText(g,"Display driver",popup.FontAt(9,false),new Rectangle(left,popup.Pixels(33),Width-left,popup.Pixels(20)),Color.FromArgb(190,206,228),textFlags);
            int high=popup.Pixels(65),start=Height-high;
            using(var shape=Popup.Round(new Rectangle(0,start,Width-1,high),popup.Pixels(12)))
            using(var fill=new SolidBrush(Color.FromArgb(14,191,212,255)))g.FillPath(fill,shape);
            using(var divider=new Pen(TrayHeader.Surface,2))g.DrawLine(divider,Width/2,start,Width/2,Height);
            for(int i=0;i<2;i++){
                int x=i*Width/2+pad,w=Width/2-pad*2;
                TextRenderer.DrawText(g,i==0?"Installed":"Available",popup.FontAt(9,false),new Rectangle(x,start+popup.Pixels(10),w,popup.Pixels(19)),
                    Color.FromArgb(185,205,234),textFlags);
                var version=i==0?installed:latest;
                TextRenderer.DrawText(g,String.IsNullOrEmpty(version)?"Unknown":version,popup.FontAt(11,true),
                    new Rectangle(x,start+popup.Pixels(30),w,popup.Pixels(26)),popup.ForeColor,textFlags|TextFormatFlags.SingleLine|TextFormatFlags.EndEllipsis);
            }
            return;
        }
        using(var shape=Popup.Round(new Rectangle(0,0,Width-1,Height-1),popup.Pixels(13)))
        using(var fill=new SolidBrush(Color.FromArgb(14,191,212,255)))g.FillPath(fill,shape);
        int heading=NameHeight(name,popup,Width);
        var flags=LabelFlags|TextFormatFlags.VerticalCenter;
        TextRenderer.DrawText(g,name,popup.FontAt(10,true),new Rectangle(pad,top,textWidth,heading),
            Color.FromArgb(242,244,248),flags|TextFormatFlags.WordBreak);
        var dim=Color.FromArgb(177,192,216);
        var tint=Checking?Color.FromArgb(133,194,255):Stale?dim:Green?TraySymbols.Colour("check"):status=="update"?Color.FromArgb(255,191,91):dim;
        var font=popup.FontAt(9,false);
        flags|=TextFormatFlags.SingleLine|TextFormatFlags.EndEllipsis;
        int badgeWidth=TextRenderer.MeasureText(g,StatusText,font,new Size(int.MaxValue,int.MaxValue),flags&~TextFormatFlags.EndEllipsis).Width+1;
        int line=popup.Pixels(20),y=top+heading+popup.Pixels(4);
        int edge=Width-pad-badgeWidth,dot=popup.Pixels(5);
        using(var brush=new SolidBrush(tint))g.FillEllipse(brush,edge-popup.Pixels(10),y+(line-dot)/2,dot,dot);
        TextRenderer.DrawText(g,StatusText,font,new Rectangle(edge,y,badgeWidth,line),tint,flags|TextFormatFlags.Right);
        TextRenderer.DrawText(g,"Installed "+installed,font,new Rectangle(pad,y,Math.Max(1,edge-pad-popup.Pixels(16)),line),dim,flags);
        if(status=="update"&&latest!="")
            TextRenderer.DrawText(g,"Latest "+latest,font,new Rectangle(pad,y+popup.Pixels(18),textWidth,line),dim,flags);
    }
}
// Result metrics remain semantic controls; icons are drawn paths, never font glyphs.
sealed class TrayMetricCard:Control {
    readonly string title,icon;readonly Color accent;
    readonly Timer numbers=new Timer{Interval=16};readonly System.Diagnostics.Stopwatch transition=new System.Diagnostics.Stopwatch();double shown,target,velocity;bool hasNumber;
    internal string Value,Caption,Server;internal Color StatusColor;internal bool Ready;
    internal static bool ValidGrade(string grade){return Array.IndexOf(new[]{"A+","A","B","C","D","F"},grade)>=0;}
    internal static bool TryNumber(object raw,bool speed,out double value){
        var culture=System.Globalization.CultureInfo.InvariantCulture;
        return double.TryParse(Convert.ToString(raw,culture),System.Globalization.NumberStyles.Float,culture,out value)
            &&!double.IsInfinity(value)&&(speed?value>0:value>=0);
    }
    internal static string Number(object raw,bool speed){
        double value;if(!TryNumber(raw,speed,out value))return "Unavailable";
        return value.ToString(value>=1000?"0":value>=10?"0.0":"0.##",System.Globalization.CultureInfo.CurrentCulture);
    }
    internal TrayMetricCard(string title,object raw,string unit,string icon,Color accent){
        this.title=title;this.icon=icon;this.accent=accent;
        AccessibleRole=AccessibleRole.StaticText;TabStop=false;
        SetStyle(ControlStyles.UserPaint|ControlStyles.OptimizedDoubleBuffer|ControlStyles.AllPaintingInWmPaint,true);
        numbers.Tick+=(s,e)=>{
            double dt=transition.Elapsed.TotalSeconds;transition.Restart();double delta=shown-target,omega=8,decay=Math.Exp(-omega*dt),travel=velocity+omega*delta;
            shown=target+(delta+travel*dt)*decay;velocity=(velocity-omega*travel*dt)*decay;
            if(Math.Abs(shown-target)<.01&&Math.Abs(velocity)<.05){shown=target;velocity=0;numbers.Stop();}
            Value=Number(Math.Max(0,shown),false);AccessibleName=title+": "+Value+" "+Caption;Invalidate();
        };
        UpdateValue(raw,unit,false,false);
    }
    internal void UpdateValue(object raw,string unit,bool pending,bool testing,bool live=false){
        var good=Color.FromArgb(61,220,151);var warn=Color.FromArgb(255,190,61);var muted=Color.FromArgb(176,191,212);
        double speed;
        if(live&&(icon=="download"||icon=="upload")&&double.TryParse(Convert.ToString(raw,System.Globalization.CultureInfo.InvariantCulture),System.Globalization.NumberStyles.Float,System.Globalization.CultureInfo.InvariantCulture,out speed)&&speed<=0){pending=true;testing=true;}
        if(pending){Value="…";Caption=testing?"Testing…":"Waiting";StatusColor=accent;}
        else if(icon=="grade"){
            string grade=Convert.ToString(raw);Value=ValidGrade(grade)?grade:"Unavailable";
            StatusColor=grade=="A+"||grade=="A"?good:grade=="B"||grade=="C"||grade=="D"?warn:grade=="F"?Color.FromArgb(255,93,108):muted;
            Caption=grade=="A+"?"Excellent":grade=="A"?"Great":grade=="B"?"Good":grade=="C"?"Fair":grade=="D"?"Poor":grade=="F"?"Heavy lag":"Not measured";
        }else{Value=Number(raw,!live&&(icon=="download"||icon=="upload"));StatusColor=Value=="Unavailable"?muted:Color.FromArgb(242,244,248);Caption=Value=="Unavailable"?"Not measured":unit;}
        if(live&&!pending)Caption=icon=="grade"?"Live estimate":icon=="latency"?unit:"Mbps · Live";
        double numeric;if(!pending&&icon!="grade"&&Value!="Unavailable"&&double.TryParse(Convert.ToString(raw,System.Globalization.CultureInfo.InvariantCulture),System.Globalization.NumberStyles.Float,System.Globalization.CultureInfo.InvariantCulture,out numeric)){
            if(hasNumber&&numeric==target&&numbers.Enabled)Value=Number(shown,false);
            else if(hasNumber&&numeric!=shown&&Visible&&PopupMotion.Enabled()){target=numeric;if(!numbers.Enabled){transition.Restart();numbers.Start();}Value=Number(shown,false);}else{numbers.Stop();velocity=0;shown=target=numeric;}hasNumber=true;
        }else{numbers.Stop();velocity=0;hasNumber=false;}
        AccessibleName=title+": "+Value+" "+Caption;Invalidate();
    }
    protected override void OnVisibleChanged(EventArgs e){base.OnVisibleChanged(e);if(!Visible&&numbers!=null)numbers.Stop();}
    protected override void Dispose(bool disposing){if(disposing){numbers.Stop();numbers.Dispose();transition.Stop();}base.Dispose(disposing);}
    internal System.Collections.Generic.List<double> Samples;
    void Trace(Graphics g,Rectangle bounds,Color tint){
        if(Samples==null||Samples.Count<2||Value=="Unavailable"||Value=="…")return;
        double peak=1;
        foreach(double sample in Samples)peak=Math.Max(peak,sample);
        var points=new PointF[Samples.Count];
        for(int i=0;i<points.Length;i++){
            float x=bounds.Left+bounds.Width*i/(float)(points.Length-1);
            float y=bounds.Bottom-bounds.Height*(float)(Samples[i]/peak);
            points[i]=new PointF(x,y);
        }
        using(var path=new GraphicsPath()){
            path.AddLines(points);
            using(var pen=new Pen(tint,Math.Max(1.4f,bounds.Height*.075f))){
                pen.LineJoin=LineJoin.Round;pen.EndCap=pen.StartCap=LineCap.Round;
                g.DrawPath(pen,path);
            }
            path.AddLine(bounds.Right,bounds.Bottom,bounds.Left,bounds.Bottom);
            path.CloseFigure();
            using(var fill=new LinearGradientBrush(bounds,Color.FromArgb(65,tint),Color.FromArgb(0,tint),90f))
                g.FillPath(fill,path);
        }
    }
    protected override void OnPaint(PaintEventArgs e){
        var popup=FindForm() as Popup;if(popup==null)return;
        var g=e.Graphics;popup.PaintBehind(this,g);g.SmoothingMode=SmoothingMode.AntiAlias;
        bool rate=icon=="download"||icon=="upload";
        Color muted=Color.FromArgb(171,187,211);
        Color tint=rate?TraySymbols.Colour(icon):
            icon=="latency"?Color.FromArgb(255,189,110):Color.FromArgb(194,165,255);
        int size=popup.Pixels(16),x=popup.Pixels(23);
        using(var line=new Pen(Color.FromArgb(19,Color.White)))g.DrawLine(line,0,Height-1,Width,Height-1);
        TraySymbols.Draw(g,icon,new Rectangle(0,(Height-size)/2,size,size),tint);
        const TextFormatFlags flags=TextFormatFlags.VerticalCenter|TextFormatFlags.SingleLine|TextFormatFlags.NoPrefix|
            TextFormatFlags.NoPadding|TextFormatFlags.PreserveGraphicsClipping|TextFormatFlags.PreserveGraphicsTranslateTransform;
        var label=popup.FontAt(10,false);
        int labelWidth=TextRenderer.MeasureText(g,title,label,Size.Empty,flags).Width;
        TextRenderer.DrawText(g,title,label,new Rectangle(x,0,labelWidth+1,Height),popup.ForeColor,flags);
        bool waiting=Value=="…",missing=Value=="Unavailable";
        string text=Ready?"–":waiting?Caption:missing?Value:Value+(rate?" Mbps":icon=="latency"?" ms":"");
        var font=popup.FontAt(Ready||waiting||missing?10:11,true);
        int w=TextRenderer.MeasureText(g,text,font,Size.Empty,flags).Width+2;
        var colour=Ready?popup.ForeColor:waiting?(Caption=="Testing…"?tint:muted):missing?muted:StatusColor;
        int gap=popup.Pixels(10),begin=x+labelWidth+gap;
        TextRenderer.DrawText(g,text,font,new Rectangle(begin,0,Math.Max(1,Width-begin-1),Height),
            colour,flags|TextFormatFlags.Right|TextFormatFlags.EndEllipsis);
        int width=Width-w-gap-begin;
        if(rate&&width>popup.Pixels(28)&&!Ready)Trace(g,new Rectangle(begin,Height/4,width,Height/2),tint);
    }
}
}
