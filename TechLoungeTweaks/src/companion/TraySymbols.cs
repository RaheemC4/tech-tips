using System;using System.Drawing;using System.Drawing.Drawing2D;using System.Windows.Forms;
namespace TechLounge {
static class TraySymbols {
    // Draw the paths once at 4x, then sample the same artwork at every DPI.
    // Include the theme colour in the key and bound the cache across theme changes.
    static readonly System.Collections.Generic.Dictionary<string,Bitmap> glyphs=new System.Collections.Generic.Dictionary<string,Bitmap>();
    internal static Color Colour(string icon){
        switch(icon){
            case "clean":case "upload":return Color.FromArgb(24,235,197);
            case "power":case "network":return Color.FromArgb(255,177,43);
            case "gpu":return Color.FromArgb(180,137,255);
            case "restore":case "download":return Color.FromArgb(73,164,255);
            case "exit":return Color.FromArgb(255,148,158);
            case "check":return Color.FromArgb(78,231,174);
            default:return Color.FromArgb(128,188,255);
        }
    }
    internal static void Draw(Graphics g,string icon,Rectangle bounds,Color tint,float angle=0){
        string key=icon+":"+tint.ToArgb();
        Bitmap bitmap;
        if(!glyphs.TryGetValue(key,out bitmap)){
            if(glyphs.Count>=64){foreach(var cached in glyphs.Values)cached.Dispose();glyphs.Clear();}
            bitmap=new Bitmap(96,96,System.Drawing.Imaging.PixelFormat.Format32bppPArgb);
            using(var art=Graphics.FromImage(bitmap)){
                art.SmoothingMode=SmoothingMode.AntiAlias;
                art.PixelOffsetMode=PixelOffsetMode.Half;
                art.ScaleTransform(4,4);
                DrawPath(art,icon,tint);
            }
            glyphs.Add(key,bitmap);
        }
        var state=g.Save();
        g.InterpolationMode=InterpolationMode.HighQualityBicubic;
        g.PixelOffsetMode=PixelOffsetMode.Half;
        g.TranslateTransform(bounds.X+bounds.Width/2f,bounds.Y+bounds.Height/2f);
        if(angle!=0)g.RotateTransform(angle);
        g.DrawImage(bitmap,-bounds.Width/2f,-bounds.Height/2f,bounds.Width,bounds.Height);
        g.Restore(state);
    }
    static void DrawPath(Graphics g,string icon,Color tint){
        using(var p=new Pen(tint,1.85f)){
            p.StartCap=p.EndCap=LineCap.Round;p.LineJoin=LineJoin.Round;
            switch(icon){
                case "home":
                    g.DrawLines(p,new[]{new Point(3,10),new Point(12,2),new Point(21,10),new Point(21,21),
                        new Point(15,21),new Point(15,14),new Point(9,14),new Point(9,21),new Point(3,21),new Point(3,10)});
                    break;
                case "more":
                    using(var fill=new SolidBrush(tint))
                        for(int x=5;x<=19;x+=7)g.FillEllipse(fill,x-1.6f,10.4f,3.2f,3.2f);
                    break;
                case "play":
                    g.DrawPolygon(p,new[]{new Point(6,3),new Point(21,12),new Point(6,21)});break;
                case "add":
                    g.DrawLine(p,4,12,20,12);g.DrawLine(p,12,4,12,20);break;
                case "spark":
                    g.DrawPolygon(p,new[]{new Point(9,4),new Point(11,11),new Point(17,13),new Point(11,15),
                        new Point(9,22),new Point(7,15),new Point(1,13),new Point(7,11)});
                    g.DrawLine(p,18,1,18,9);g.DrawLine(p,14,5,22,5);break;
                case "back":p.Width=2.25f;g.DrawLines(p,new[]{new PointF(15.5f,5),new PointF(8.5f,12),new PointF(15.5f,19)});break;
                case "next":g.DrawLines(p,new[]{new Point(9,5),new Point(16,12),new Point(9,19)});break;
                case "refresh":
                    for(int n=0;n<2;n++){
                        g.DrawArc(p,3.5f,3.5f,17,17,198,132);
                        g.DrawLines(p,new[]{new PointF(20,3.5f),new PointF(20,8.5f),new PointF(15,8.5f)});
                        g.TranslateTransform(24,24);g.RotateTransform(180);
                    }
                    break;
                case "open":
                    g.DrawLine(p,6,18,18,6);g.DrawLines(p,new[]{new Point(6,6),new Point(18,6),new Point(18,18)});break;
                case "exit":
                    g.DrawArc(p,3.5f,4,17,17,-56,292);g.DrawLine(p,12,2.5f,12,12);break;
                case "quick":
                    for(int i=0;i<3;i++){
                        float y=5+i*7,x=i==1?15:8;
                        g.DrawLine(p,2.5f,y,x-2.2f,y);g.DrawLine(p,x+2.2f,y,21.5f,y);
                        g.DrawEllipse(p,x-2.2f,y-2.2f,4.4f,4.4f);
                    }
                    break;
                case "clean":
                    using(var brush=new GraphicsPath()){
                        brush.AddLine(6,12,6,9);brush.AddLine(6,9,10,9);brush.AddLine(10,9,10,4);
                        brush.AddArc(10,2,4,4,180,180);brush.AddLine(14,4,14,9);
                        brush.AddLine(14,9,18,9);brush.AddLine(18,9,18,12);brush.CloseFigure();
                        g.DrawPath(p,brush);
                    }
                    g.DrawLines(p,new[]{new Point(6,12),new Point(3,21),new Point(21,21),new Point(18,12)});
                    g.DrawLine(p,9,17,8,21);g.DrawLine(p,15,17,16,21);break;
                case "gpu":
                    using(var chip=Popup.Round(new Rectangle(5,5,14,14),3))g.DrawPath(p,chip);
                    g.DrawRectangle(p,9,9,6,6);
                    for(int i=8;i<=16;i+=4){g.DrawLine(p,i,2,i,5);g.DrawLine(p,i,19,i,22);g.DrawLine(p,2,i,5,i);g.DrawLine(p,19,i,22,i);}
                    break;
                case "power":g.DrawLines(p,new[]{new Point(14,2),new Point(4,13),new Point(11,13),new Point(10,22),new Point(20,10),new Point(13,10),new Point(14,2)});break;
                case "network":g.DrawArc(p,2.5f,4,19,19,143,254);g.DrawLine(p,12,14,17,9);g.DrawEllipse(p,11,13,2,2);break;
                case "restore":
                    g.DrawArc(p,3,3,18,18,205,313);g.DrawLines(p,new[]{new Point(3,3),new Point(3,9),new Point(9,9)});
                    g.DrawLines(p,new[]{new Point(12,7),new Point(12,12),new Point(16,14)});break;
                case "check":g.DrawLines(p,new[]{new Point(5,12),new Point(10,17),new Point(19,7)});break;
                case "download":case "upload":
                    bool down=icon=="download";g.DrawLine(p,12,3,12,21);
                    g.DrawLines(p,new[]{new Point(5,down?14:10),new Point(12,down?21:3),new Point(19,down?14:10)});break;
                case "latency":g.DrawLines(p,new[]{new Point(2,12),new Point(7,12),new Point(10,4),new Point(14,20),new Point(17,12),new Point(22,12)});break;
                case "grade":g.DrawEllipse(p,3,3,18,18);g.DrawLines(p,new[]{new Point(8,12),new Point(11,15),new Point(16,9)});break;
                default:g.DrawEllipse(p,3,3,18,18);g.DrawLine(p,12,7,12,13);g.DrawLine(p,12,16,12,16.1f);break;
            }
        }
    }
}
sealed class TraySymbolBadge:Control {
    readonly string icon;
    readonly Color tint;
    readonly TrayTween arrival;
    internal TraySymbolBadge(string icon,Color tint){
        this.icon=icon;this.tint=tint;TabStop=false;
        if(icon=="check"||icon=="notice")arrival=new TrayTween(this);
        SetStyle(ControlStyles.UserPaint|ControlStyles.OptimizedDoubleBuffer|ControlStyles.AllPaintingInWmPaint,true);
    }
    protected override void OnPaint(PaintEventArgs e){
        var popup=FindForm() as Popup;if(popup==null)return;
        var g=e.Graphics;popup.PaintBehind(this,g);
        if(arrival==null){TraySymbols.Draw(g,icon,ClientRectangle,tint);return;}
        arrival.To(1,255);
        float progress=arrival.Value;
        g.SmoothingMode=SmoothingMode.AntiAlias;
        int inset=(int)Math.Round((1-progress)*Width*.12);
        using(var fill=new SolidBrush(Color.FromArgb(34,tint)))
            g.FillEllipse(fill,inset,inset,Width-1-inset*2,Height-1-inset*2);
        int pad=popup.Pixels(5);
        g.SetClip(new RectangleF(0,0,Width*progress,Height),CombineMode.Intersect);
        TraySymbols.Draw(g,icon,Rectangle.Inflate(ClientRectangle,-pad,-pad),tint);
    }
    protected override void Dispose(bool disposing){if(disposing&&arrival!=null)arrival.Dispose();base.Dispose(disposing);}
}
}
