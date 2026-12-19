using System;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace TechLounge {
// Use deeper fills for white lettering without changing the user's saved theme.
static class TrayPalette {
    internal static bool IsBlue(Color tint){return (tint.ToArgb()&0xffffff)==0x2f7dff;}
    internal static Color Action(Color tint){
        switch(tint.ToArgb()&0xffffff){
            case 0x2f7dff:return Color.FromArgb(5,76,241);
            case 0x5865f2:return Color.FromArgb(74,69,230);
            case 0x8b5cf6:return Color.FromArgb(115,57,230);
            case 0xff2d6b:return Color.FromArgb(207,10,81);
            case 0x16c98a:return Color.FromArgb(10,191,120);
            case 0x12b6cf:return Color.FromArgb(0,182,214);
            default:return tint;
        }
    }
    internal static Color Ink(Color bg){
        return bg.R*299+bg.G*587+bg.B*114>120000?Color.FromArgb(12,23,42):Color.White;
    }
}

// Every motion here is local to a visible control. No idle frame loop.
sealed class TrayTween:IDisposable {
    readonly Control owner;
    readonly Timer timer=new Timer{Interval=15};
    readonly Stopwatch clock=new Stopwatch();
    float start,target;
    int duration;
    public float Value {get;private set;}
    public TrayTween(Control control){owner=control;timer.Tick+=(s,e)=>Tick();}
    public void To(float next,int ms,bool instant=false){
        if(target==next&&!instant)return;
        start=Value;target=next;duration=ms;
        if(instant||!owner.Visible||!PopupMotion.Enabled()){Settle();return;}
        clock.Restart();timer.Start();
    }
    void Tick(){
        if(!owner.Visible||clock.ElapsedMilliseconds>=duration){Settle();return;}
        float remain=1-(float)clock.Elapsed.TotalMilliseconds/duration;
        Value=target+(start-target)*remain*remain*remain;
        owner.Invalidate();
    }
    internal void Settle(){timer.Stop();clock.Stop();Value=target;owner.Invalidate();}
    public void Dispose(){timer.Dispose();}
}

sealed class GlassButton:Button {
    public Color Tint;public bool Primary;public string Symbol;
    public string LeadingIcon="",TrailingText="";
    public bool DockItem,Disclosure;
    bool selected;
    internal bool Selected {
        get{return selected;}
        set{
            if(selected==value)return;
            selected=value;AccessibleDescription=value?"Selected":"";
            expand.To(value?1:0,175);Invalidate();
        }
    }
    readonly TrayTween feedback,expand;
    readonly Stopwatch rotation=new Stopwatch();
    Timer rotor;
    bool over,pressed,busy;
    internal bool Spinning {get{return rotor!=null&&rotor.Enabled;}}
    internal bool Busy {
        get{return busy;}
        set{
            if(value==busy)return;
            busy=value;
            if(busy)rotation.Restart();else rotation.Reset();
            SyncRotor();Invalidate();
        }
    }
    internal bool Expanded {set{expand.To(value?1:0,175);}}
    public GlassButton(){
        feedback=new TrayTween(this);expand=new TrayTween(this);
        FlatStyle=FlatStyle.Flat;FlatAppearance.BorderSize=0;
        ForeColor=Color.FromArgb(237,242,251);Font=Popup.FontFor(10,true);Cursor=PopupDpi.HandCursor();
        SetStyle(ControlStyles.UserPaint|ControlStyles.OptimizedDoubleBuffer|ControlStyles.AllPaintingInWmPaint,true);
    }
    void SyncRotor(){
        if(IsDisposed||!busy||!Visible||!IsHandleCreated||!PopupMotion.Enabled()){
            if(rotor!=null)rotor.Stop();
            return;
        }
        if(rotor==null){
            rotor=new Timer{Interval=16};
            rotor.Tick+=(s,e)=>{if(!Visible||!busy)rotor.Stop();else Invalidate();};
        }
        if(!rotor.Enabled)rotor.Start();
    }
    protected override void OnVisibleChanged(EventArgs e){
        base.OnVisibleChanged(e);
        if(!Visible&&feedback!=null){feedback.Settle();expand.Settle();}
        SyncRotor();
    }
    void Retarget(){feedback.To(!Enabled?0:pressed?1:over?.56f:0,pressed?62:150);}
    protected override void OnMouseEnter(EventArgs e){base.OnMouseEnter(e);over=true;Retarget();}
    protected override void OnMouseLeave(EventArgs e){base.OnMouseLeave(e);over=pressed=false;Retarget();}
    protected override void OnMouseDown(MouseEventArgs e){if(e.Button==MouseButtons.Left){pressed=true;Retarget();}base.OnMouseDown(e);}
    protected override void OnMouseUp(MouseEventArgs e){pressed=false;Retarget();base.OnMouseUp(e);}
    protected override void OnKeyDown(KeyEventArgs e){if(e.KeyCode==Keys.Space){pressed=true;Retarget();}base.OnKeyDown(e);}
    protected override void OnKeyUp(KeyEventArgs e){pressed=false;Retarget();base.OnKeyUp(e);}
    protected override void OnEnabledChanged(EventArgs e){base.OnEnabledChanged(e);if(!Enabled){pressed=over=false;if(feedback!=null)feedback.To(0,90);}}
    protected override void Dispose(bool disposing){
        if(disposing){feedback.Dispose();expand.Dispose();if(rotor!=null)rotor.Dispose();}
        base.Dispose(disposing);
    }
    protected override void WndProc(ref Message message){TrayGeometry.DiscardCopiedPixels(ref message,true);base.WndProc(ref message);}
    const TextFormatFlags Flags=TextFormatFlags.VerticalCenter|TextFormatFlags.SingleLine|TextFormatFlags.NoPrefix|
        TextFormatFlags.NoPadding|TextFormatFlags.EndEllipsis|TextFormatFlags.PreserveGraphicsClipping|TextFormatFlags.PreserveGraphicsTranslateTransform;
    static Rectangle Centred(int x,int y,int size){return new Rectangle(x-size/2,y-size/2,size,size);}
    protected override void OnPaint(PaintEventArgs e){
        var popup=FindForm() as Popup;
        var g=e.Graphics;
        if(popup!=null)popup.PaintBehind(this,g);
        else using(var fill=new SolidBrush(BackColor))g.FillRectangle(fill,ClientRectangle);
        g.SmoothingMode=SmoothingMode.AntiAlias;
        var box=new Rectangle(1,1,Width-3,Height-3);
        if(box.Width<1||box.Height<1)return;
        int cy=Height/2;
        bool round=Symbol=="back"||Symbol=="refresh"||Symbol=="more";
        bool plan=Symbol=="power";
        float light=feedback.Value;
        int radius=popup==null?8:popup.Pixels(round?10:11);
        var accent=TrayPalette.Action(Tint);
        var ink=Primary&&Enabled?TrayPalette.Ink(accent):Enabled?ForeColor:Color.FromArgb(151,166,190);
        bool focus=Focused&&ShowFocusCues;
        if(Disclosure&&popup!=null){
            var colour=over?popup.LinkColour:ForeColor;
            if(focus)using(var path=Popup.Round(box,popup.Pixels(8)))using(var pen=new Pen(popup.LinkColour,2))g.DrawPath(pen,path);
            int left=popup.Pixels(9),w=TextRenderer.MeasureText(g,Text,Font,Size.Empty,Flags&~TextFormatFlags.EndEllipsis).Width;
            TextRenderer.DrawText(g,Text,Font,new Rectangle(left,0,w+1,Height),colour,Flags);
            TraySymbols.Draw(g,"next",Centred(left+w+popup.Pixels(17),cy,popup.Pixels(14)),colour,90*expand.Value);
            return;
        }
        if(DockItem&&popup!=null){
            float on=expand.Value;
            using(var path=Popup.Round(box,Math.Min(radius,box.Height/2))){
                using(var fill=new SolidBrush(Color.FromArgb((int)(88*on+32*light),on>0?accent:Color.White)))g.FillPath(fill,path);
                if(focus||on>0)using(var pen=new Pen(focus?Color.FromArgb(174,218,255):Color.FromArgb((int)(99*on),Tint),focus?2:1))g.DrawPath(pen,path);
            }
            var colour=Selected?popup.TabInk:Color.FromArgb(154,173,202);
            int size=popup.Pixels(18),y=Height/2-popup.Pixels(8)-(int)Math.Round(light*popup.Pixels(1));
            TraySymbols.Draw(g,Symbol,Centred(Width/2,y,size),colour);
            TextRenderer.DrawText(g,Text,Font,new Rectangle(0,Height/2+popup.Pixels(3),Width,popup.Pixels(17)),
                colour,Flags|TextFormatFlags.HorizontalCenter);
            return;
        }
        if(busy&&!Spinning)SyncRotor();
        float turn=Spinning?(float)(rotation.Elapsed.TotalMilliseconds%1100)*360/1100:0;
        int press=popup==null?0:(int)Math.Round(Math.Max(0,light-.56)*popup.Pixels(4));
        if(press>0&&!plan)box.Inflate(-press,-press);
        radius=Math.Min(radius,Math.Min(box.Width,box.Height)/2);
        using(var shape=Popup.Round(box,Math.Max(1,radius))){
            if(Primary&&Enabled){
                using(var fill=new SolidBrush(accent))g.FillPath(fill,shape);
                using(var shine=new LinearGradientBrush(Rectangle.Inflate(box,2,2),
                    Color.FromArgb(20+(int)(12*light),Color.White),Color.FromArgb((int)(10*light),Color.White),90f))g.FillPath(shine,shape);
            }else{
                int alpha=round?155:20;
                if(round&&busy)alpha=44;
                using(var fill=new SolidBrush(Color.FromArgb(alpha+(int)(light*36),busy?Tint:round?Color.FromArgb(17,32,65):Color.FromArgb(188,207,245))))g.FillPath(fill,shape);
            }
            using(var edge=new Pen(focus?Color.FromArgb(153,207,255):Color.FromArgb(Primary?52:23,Color.White),focus?2:1))
                g.DrawPath(edge,shape);
        }
        if(round&&popup!=null){
            int size=popup.Pixels(18)-press;
            TraySymbols.Draw(g,Symbol,Centred(Width/2,cy,size),busy?Color.FromArgb(135,200,255):ink,turn);
            return;
        }
        if(plan&&popup!=null){
            Color colour=TraySymbols.Colour(Symbol);
            int cx=popup.Pixels(20),size=popup.Pixels(18);
            TraySymbols.Draw(g,Symbol,Centred(cx,cy,size-press),colour);
            int x=popup.Pixels(36),arrow=Width-popup.Pixels(18);
            var label="Power plan";
            var status=Text.Replace("Ultimate Performance plan","Ultimate performance");
            int nameWidth=TextRenderer.MeasureText(g,label,Font,new Size(int.MaxValue,int.MaxValue),Flags&~TextFormatFlags.EndEllipsis).Width;
            TextRenderer.DrawText(g,label,Font,new Rectangle(x,0,arrow-x-popup.Pixels(16),Height),ForeColor,Flags);
            if(status.Length!=0){
                int left=x+nameWidth+popup.Pixels(8);
                TextRenderer.DrawText(g,status,popup.FontAt(9,false),new Rectangle(left,0,Math.Max(1,arrow-left-popup.Pixels(10)),Height),popup.LinkColour,Flags|TextFormatFlags.Right);
            }
            TraySymbols.Draw(g,busy?"refresh":"next",Centred(arrow,cy,popup.Pixels(busy?16:15)),
                busy?colour:Color.FromArgb(184,204,231),busy?turn:90+180*expand.Value);
            return;
        }
        if(TrailingText!=""&&popup!=null){
            int gap=popup.Pixels(12);
            int width=TextRenderer.MeasureText(g,TrailingText,Font,Size.Empty,Flags&~TextFormatFlags.EndEllipsis).Width;
            int left=Width-gap-width;
            TextRenderer.DrawText(g,Text,Font,new Rectangle(gap,0,Math.Max(0,left-2*gap),Height),ink,Flags);
            TextRenderer.DrawText(g,TrailingText,Font,new Rectangle(left,0,width,Height),
                Primary?ink:Color.FromArgb(174,192,218),Flags|TextFormatFlags.Right);
            return;
        }
        if((Text=="Open app"||LeadingIcon!="")&&popup!=null){
            int textWidth=TextRenderer.MeasureText(g,Text,Font,new Size(int.MaxValue,int.MaxValue),Flags&~TextFormatFlags.EndEllipsis).Width;
            int icon=popup.Pixels(16),gap=popup.Pixels(6),left=(Width-textWidth-gap-icon)/2;
            if(LeadingIcon!=""){
                TraySymbols.Draw(g,LeadingIcon,Centred(left+icon/2,cy,icon),ink,turn);
                TextRenderer.DrawText(g,Text,Font,new Rectangle(left+icon+gap,0,textWidth+1,Height),ink,Flags);
                return;
            }
            int d=(int)Math.Round(light*popup.Pixels(2));
            TextRenderer.DrawText(g,Text,Font,new Rectangle(left,0,textWidth+1,Height),ink,Flags);
            TraySymbols.Draw(g,"open",Centred(left+textWidth+gap+icon/2+d,cy-d,icon),ink);
            return;
        }
        TextRenderer.DrawText(g,Text,Font,ClientRectangle,ink,Flags|TextFormatFlags.HorizontalCenter);
    }
}
}
