using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Text;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Windows.Forms;

namespace TechLounge {
// Manrope captions and Inter headings are private to the process. GDI and GDI+ must see
// the same static faces. Register them once, on the first visible menu/popup.
static class TrayType {
    [DllImport("gdi32.dll")] static extern IntPtr AddFontMemResourceEx(IntPtr data,uint size,IntPtr reserved,ref uint count);
    static readonly PrivateFontCollection collection=new PrivateFontCollection();
    static readonly Dictionary<string,FontFamily> families=new Dictionary<string,FontFamily>();
    static readonly Dictionary<string,Font> fonts=new Dictionary<string,Font>();
    static TrayType(){
        foreach(string face in new[]{"Medium","SemiBold","Bold"}){
            using(var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream(face)){
                if(stream==null)continue;
                var bytes=new byte[stream.Length];
                stream.Read(bytes,0,bytes.Length);
                // PrivateFontCollection retains the memory for the lifetime of the family.
                var data=Marshal.AllocHGlobal(bytes.Length);
                Marshal.Copy(bytes,0,data,bytes.Length);
                uint count=0;
                if(AddFontMemResourceEx(data,(uint)bytes.Length,IntPtr.Zero,ref count)==IntPtr.Zero){
                    Marshal.FreeHGlobal(data);continue;
                }
                collection.AddMemoryFont(data,bytes.Length);
            }
        }
        foreach(var family in collection.Families){
            // Some versions of GDI+ append the weight to the text face.
            string key=family.Name.StartsWith("TL Orbit Text",StringComparison.Ordinal)?"TL Orbit Text":family.Name;
            families[key]=family;
        }
    }
    internal static Font At(int size,bool bold,float scale){
        var key=size+":"+bold+":"+scale;
        Font font;
        if(fonts.TryGetValue(key,out font))return font;
        string name="TL Orbit "+(bold?(size>=13?"Bold":"SemiBold"):"Text");
        float px=(size==10?13.5f:size==9?12.5f:size*4f/3)*scale;
        FontFamily family;
        font=families.TryGetValue(name,out family)
            ?new Font(family,px,FontStyle.Regular,GraphicsUnit.Pixel)
            :new Font("Segoe UI",px,bold?FontStyle.Bold:FontStyle.Regular,GraphicsUnit.Pixel);
        fonts.Add(key,font);
        return font;
    }
}

// Keep the mountain layer static. Changes to the count and the cleanup dial
// repaint only the header, without rerendering the controls underneath it.
sealed class TrayHeader:Control {
    readonly Popup popup;
    readonly Bitmap sky=Load("Alpine"),mark=Load("Mark");
    readonly TrayTween arc;
    Bitmap background;
    string value="",unit="",caption="",symbol="";
    internal string Symbol {get{return symbol;}}
    int percent=-1;
    internal static readonly Color Surface=Color.FromArgb(20,25,38);
    static readonly Color Dim=Color.FromArgb(211,224,247);
    static Bitmap Load(string resource){
        using(var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream(resource))
        using(var bitmap=new Bitmap(stream))return new Bitmap(bitmap);
    }
    internal TrayHeader(Popup owner){
        popup=owner;arc=new TrayTween(this);
        SetStyle(ControlStyles.UserPaint|ControlStyles.AllPaintingInWmPaint|ControlStyles.OptimizedDoubleBuffer|ControlStyles.ResizeRedraw,true);
        TabStop=false;AccessibleRole=AccessibleRole.StaticText;
    }
    internal void Describe(string title,string main,string tail,string note,string icon="",int selection=-1){
        if(Text==title&&value==main&&unit==tail&&caption==note&&symbol==icon&&percent==selection)return;
        if(symbol.Length==0&&icon.Length!=0||symbol.Length!=0&&icon.Length==0){
            if(background!=null){background.Dispose();background=null;}
        }
        Text=title;value=main;unit=tail;caption=note;symbol=icon;
        AccessibleName=title+". "+main+" "+tail+". "+note;
        if(selection>=0)arc.To(selection/100f,190,percent<0);
        percent=selection;
        Invalidate();
    }
    int P(int n){return popup.Pixels(n);}
    void EnsureArt(){
        if(background!=null&&background.Size==Size)return;
        if(background!=null)background.Dispose();
        background=new Bitmap(Width,Height,System.Drawing.Imaging.PixelFormat.Format32bppPArgb);
        using(var g=Graphics.FromImage(background)){
            g.InterpolationMode=InterpolationMode.HighQualityBicubic;
            g.PixelOffsetMode=PixelOffsetMode.Half;
            g.Clear(Surface);
            g.DrawImage(sky,new Rectangle(-2,-2,Width+4,Height+4));
            if(symbol.Length!=0){
                using(var shade=new LinearGradientBrush(new Rectangle(0,0,Width,Height),Color.Transparent,Color.Transparent,90f)){
                    var ink=Color.FromArgb(7,15,37);
                    shade.InterpolationColors=new ColorBlend{Positions=new float[]{0,.2f,.59f,.82f,1},
                        Colors=new Color[]{Color.FromArgb(0,ink),Color.FromArgb(0,ink),Color.FromArgb(150,ink),Color.FromArgb(114,ink),Color.FromArgb(0,ink)}};
                    g.FillRectangle(shade,ClientRectangle);
                }
            }
            g.DrawImage(mark,new Rectangle(P(20),P(18),P(24),P(24)));
        }
    }
    internal void PaintBase(Graphics g,Point offset){
        EnsureArt();g.DrawImageUnscaled(background,offset);
    }
    const TextFormatFlags Flags=TextFormatFlags.SingleLine|TextFormatFlags.NoPrefix|TextFormatFlags.NoPadding|TextFormatFlags.VerticalCenter;
    void Line(Graphics g,string text,Font font,int x,int cy,int width,Color colour,bool centre=false){
        TextRenderer.DrawText(g,text,font,new Rectangle(x,cy-font.Height/2,Math.Max(1,width),font.Height+1),
            colour,Flags|TextFormatFlags.EndEllipsis|(centre?TextFormatFlags.HorizontalCenter:0));
    }
    protected override void OnPaint(PaintEventArgs e){
        var g=e.Graphics;PaintBase(g,Point.Empty);
        g.SmoothingMode=SmoothingMode.AntiAlias;
        var ink=Color.FromArgb(245,248,255);
        Line(g,Text,popup.FontAt(13,true),P(54),P(30),Width-P(151),ink);
        int x=P(20),mid=(P(52)+Height)/2,cy=mid-P(12);
        if(symbol.Length!=0&&caption.Length==0)cy=mid;
        if(percent>=0){
            int d=Math.Min(P(70),Height-P(70));
            if(d>P(22)){
                var box=new Rectangle(x+P(5),mid-d/2,d,d);
                using(var track=new Pen(Color.FromArgb(55,76,110),P(6)))g.DrawEllipse(track,box);
                using(var fill=new Pen(popup.Highlight,P(6))){
                    fill.StartCap=fill.EndCap=LineCap.Round;
                    if(arc.Value>0)g.DrawArc(fill,box,-90,360f*arc.Value);
                }
                Line(g,percent+"%",popup.FontAt(d>=P(59)?12:9,true),box.Left,mid,d,ink,true);
                x+=d+P(28);
            }
        }else if(symbol.Length!=0){
            int d=Math.Min(P(60),Height-P(64));
            if(d>P(24)){
                var box=new Rectangle(x,mid-d/2,d,d);
                using(var path=Popup.Round(box,Math.Min(d/3,P(20))))
                using(var fill=new SolidBrush(Color.FromArgb(225,25,40,72)))
                using(var edge=new Pen(Color.FromArgb(64,135,168,225))){
                    g.FillPath(fill,path);g.DrawPath(edge,path);
                }
                TraySymbols.Draw(g,symbol,Rectangle.Inflate(box,-d/4,-d/4),TraySymbols.Colour(symbol));
                x+=d+P(17);
            }
        }
        int room=Width-P(14)-x;
        if(unit.Length>0){
            var font=popup.FontAt(25,true);
            int number=TextRenderer.MeasureText(g,value,font,Size.Empty,Flags).Width;
            Line(g,value,font,x,cy,number+P(1),ink);
            Line(g,unit,popup.FontAt(15,true),x+number+P(5),cy+P(5),room-number-P(5),Dim);
        }else{
            var font=popup.FontAt(14,true);
            if(TextRenderer.MeasureText(g,value,font,Size.Empty,Flags).Width>room)font=popup.FontAt(12,true);
            Line(g,value,font,x,cy,room,ink);
        }
        Line(g,caption,popup.FontAt(10,false),x,mid+P(symbol.Length==0?20:14),room,Dim);
    }
    protected override void Dispose(bool disposing){
        if(disposing){arc.Dispose();if(background!=null)background.Dispose();sky.Dispose();mark.Dispose();}
        base.Dispose(disposing);
    }
}
}
