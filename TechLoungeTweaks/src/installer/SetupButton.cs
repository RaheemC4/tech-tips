using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;
using TechLounge;

namespace TechLoungeSetup {
// Native Button semantics keep Tab, Enter, Space and screen-reader activation.
sealed class SetupButton:Button {
    internal enum Kind { Secondary, Primary, Remove, Link, Minimise, Close }
    readonly Kind kind;
    bool hover,down;
    float scale;
    public Color Accent;
    public SetupButton(Kind style,string text,Action click){
        kind=style;
        Text=text;
        AccessibleName=text;
        FlatStyle=FlatStyle.Flat;
        FlatAppearance.BorderSize=0;
        SetStyle(ControlStyles.Opaque|ControlStyles.UserPaint|ControlStyles.AllPaintingInWmPaint,true);
        Cursor=PopupDpi.HandCursor();
        UseMnemonic=false;
        DoubleBuffered=true;
        Click+=(s,e)=>click();
    }
    public void Place(float factor,Rectangle bounds){
        scale=factor;
        Font=TrayType.At(kind==Kind.Link?11:12,true,scale);
        Bounds=bounds;
    }
    internal static GraphicsPath Round(Rectangle rect,int radius){
        var path=new GraphicsPath();
        int d=Math.Max(1,Math.Min(2*radius,Math.Min(rect.Width,rect.Height)));
        path.AddArc(rect.X,rect.Y,d,d,180,90);
        path.AddArc(rect.Right-d,rect.Y,d,d,270,90);
        path.AddArc(rect.Right-d,rect.Bottom-d,d,d,0,90);
        path.AddArc(rect.X,rect.Bottom-d,d,d,90,90);
        path.CloseFigure();
        return path;
    }
    protected override void OnMouseEnter(EventArgs e){base.OnMouseEnter(e);hover=true;Invalidate();}
    protected override void OnMouseLeave(EventArgs e){base.OnMouseLeave(e);hover=false;Invalidate();}
    protected override void OnMouseDown(MouseEventArgs e){base.OnMouseDown(e);down=true;Invalidate();}
    protected override void OnMouseUp(MouseEventArgs e){base.OnMouseUp(e);down=false;Invalidate();}
    protected override void OnMouseCaptureChanged(EventArgs e){base.OnMouseCaptureChanged(e);down=false;Invalidate();}
    protected override void OnPaint(PaintEventArgs e){
        var g=e.Graphics;
        // A button can be repainted independently, with stale pixels in its buffer.
        var window=Parent as SetupWindow;
        if(window!=null)window.PaintSurface(g,Bounds);
        else g.Clear(BackColor);
        g.SmoothingMode=SmoothingMode.AntiAlias;
        bool symbol=kind==Kind.Minimise||kind==Kind.Close;
        bool main=kind==Kind.Primary||kind==Kind.Remove;
        var ink=!Enabled?Color.FromArgb(148,159,180):kind==Kind.Link?Color.FromArgb(141,196,255):Color.White;
        var fill=!Enabled?Color.FromArgb(40,48,66):kind==Kind.Remove?Color.FromArgb(201,48,73):
                 main?Accent:symbol?Color.FromArgb(165,15,23,44):Color.FromArgb(43,51,70);
        if(hover&&Enabled)fill=kind==Kind.Close?Color.FromArgb(199,49,70):ControlPaint.Light(fill,.14f);
        if(down)fill=ControlPaint.Dark(fill,.08f);
        int inset=Math.Max(2,(int)Math.Ceiling(scale));
        var rect=Rectangle.Inflate(ClientRectangle,-inset,-inset);
        using(var path=Round(rect,(int)(scale*(symbol?14:11)))){
            if(kind!=Kind.Link){
                using(var b=new LinearGradientBrush(rect,main?ControlPaint.Light(fill,.15f):fill,
                           main?ControlPaint.Dark(fill,.1f):fill,90f))g.FillPath(b,path);
                using(var p=new Pen(Color.FromArgb(main?82:30,Color.White),scale))g.DrawPath(p,path);
            }else if(hover)using(var b=new SolidBrush(Color.FromArgb(26,Accent)))g.FillPath(b,path);
            if(Focused&&ShowFocusCues)using(var p=new Pen(Color.FromArgb(164,209,255),2*scale))g.DrawPath(p,path);
        }
        if(symbol){
            g.TranslateTransform(Width/2f,Height/2f);
            g.ScaleTransform(scale,scale);
            using(var pen=new Pen(ink,1.7f){StartCap=LineCap.Round,EndCap=LineCap.Round}){
                if(kind==Kind.Minimise)g.DrawLine(pen,-5,0,5,0);
                else{g.DrawLine(pen,-4,-4,4,4);g.DrawLine(pen,4,-4,-4,4);}
            }
        }else{
            TextRenderer.DrawText(g,Text,Font,ClientRectangle,ink,TextFormatFlags.HorizontalCenter|
                TextFormatFlags.VerticalCenter|TextFormatFlags.SingleLine|TextFormatFlags.NoPrefix|TextFormatFlags.NoPadding);
        }
    }
}
}
