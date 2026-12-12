using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace TechLounge {
sealed class ThemeMenu:ContextMenuStrip {
    readonly Timer fade=new Timer{Interval=15};
    readonly System.Diagnostics.Stopwatch elapsed=new System.Diagnostics.Stopwatch();
    internal float Highlight {get;private set;}
    public ThemeMenu(){
        DoubleBuffered=true;DropShadowEnabled=false;ShowImageMargin=false;
        BackColor=Color.FromArgb(26,29,37);
        Highlight=1;
        fade.Tick+=(s,e)=>{
            double t=Math.Min(1,elapsed.Elapsed.TotalMilliseconds/135);
            Highlight=(float)(1-.72*(1-t)*(1-t));
            if(t>=1)fade.Stop();
            Invalidate();
        };
    }
    protected override void OnItemAdded(ToolStripItemEventArgs e){
        base.OnItemAdded(e);
        if(!(e.Item is ToolStripSeparator))e.Item.MouseEnter+=BeginHighlight;
    }
    protected override void OnItemRemoved(ToolStripItemEventArgs e){
        e.Item.MouseEnter-=BeginHighlight;
        base.OnItemRemoved(e);
    }
    void BeginHighlight(object sender,EventArgs e){
        if(!PopupMotion.Enabled())return;
        Highlight=.28f;elapsed.Restart();fade.Start();
    }
    protected override void OnClosed(ToolStripDropDownClosedEventArgs e){
        fade.Stop();Highlight=1;
        base.OnClosed(e);
    }
    protected override void Dispose(bool disposing){
        if(disposing)fade.Dispose();
        base.Dispose(disposing);
    }
    protected override void OnSizeChanged(EventArgs e){
        base.OnSizeChanged(e);
        if(Width<24||Height<24)return;
        int radius=(int)Math.Round(14*PopupDpi.PointerScale());
        using(var path=Popup.Round(ClientRectangle,radius)){
            var old=Region;Region=new Region(path);if(old!=null)old.Dispose();
        }
    }
}
sealed class ThemeMenuRenderer:ToolStripRenderer {
    readonly Color accent;readonly float scale;
    public ThemeMenuRenderer(Color accent,float scale){this.accent=accent;this.scale=scale;}
    int P(float n){return (int)Math.Round(n*scale);}
    Color Tint(int r,int g,int b,int divisor){return Color.FromArgb(r+accent.R/divisor,g+accent.G/divisor,b+accent.B/divisor);}
    protected override void OnRenderToolStripBackground(ToolStripRenderEventArgs e){
        e.Graphics.Clear(e.ToolStrip.BackColor);
        e.Graphics.SmoothingMode=SmoothingMode.AntiAlias;
        var box=new Rectangle(0,0,e.ToolStrip.Width-1,e.ToolStrip.Height-1);
        using(var path=Popup.Round(box,P(14)))
        using(var fill=new LinearGradientBrush(box,Color.FromArgb(31,35,45),Color.FromArgb(22,24,31),90f))e.Graphics.FillPath(fill,path);
    }
    protected override void OnRenderToolStripBorder(ToolStripRenderEventArgs e){
        using(var path=Popup.Round(new Rectangle(0,0,e.ToolStrip.Width-1,e.ToolStrip.Height-1),P(14)))
        using(var pen=new Pen(Color.FromArgb(46,166,187,220)))e.Graphics.DrawPath(pen,path);
    }
    protected override void OnRenderMenuItemBackground(ToolStripItemRenderEventArgs e){
        e.Graphics.SmoothingMode=SmoothingMode.AntiAlias;
        if(e.Item.Selected&&e.Item.Enabled){
            var menu=e.ToolStrip as ThemeMenu;
            float opacity=menu==null?1:menu.Highlight;
            var tint=(e.Item.Tag as string)=="exit"?Color.FromArgb(255,114,127):accent;
            using(var path=Popup.Round(new Rectangle(P(1),P(1),e.Item.Width-P(2),e.Item.Height-P(2)),P(9)))
            using(var fill=new SolidBrush(Color.FromArgb((int)(38*opacity),tint)))e.Graphics.FillPath(fill,path);
        }
        var option=e.Item as ToolStripMenuItem;
        if(option!=null&&option.Checked)using(var pen=new Pen(Color.FromArgb(193,218,255),Math.Max(1,P(1.4f)))){
            int x=e.Item.Width-P(23),y=e.Item.Height/2;
            e.Graphics.DrawLines(pen,new[]{new Point(x,y),new Point(x+P(3),y+P(3)),new Point(x+P(9),y-P(4))});
        }
        string glyph=e.Item.Tag as string;
        if(glyph==null)return;
        var state=e.Graphics.Save();e.Graphics.TranslateTransform(P(14),(e.Item.Height-P(16))/2f);e.Graphics.ScaleTransform(scale,scale);
        var ink=glyph=="exit"?Color.FromArgb(255,150,157):glyph=="quick"?Color.White:Tint(130,148,163,3);
        using(var pen=new Pen(e.Item.Enabled?ink:Color.Gray,1.5f)){
            pen.StartCap=pen.EndCap=LineCap.Round;
            if(glyph=="quick"){
                var tile=new Rectangle(-3,-3,22,22);
                using(var shape=Popup.Round(tile,6))
                using(var fill=new LinearGradientBrush(tile,Color.FromArgb(99,205,255),accent,65f))
                    e.Graphics.FillPath(fill,shape);
                using(var knob=new SolidBrush(Color.White))
                    for(int i=0;i<3;i++){
                        float y=3+i*5,x=i==1?10.5f:5.5f;
                        e.Graphics.DrawLine(pen,1.8f,y,14.2f,y);
                        e.Graphics.FillEllipse(knob,x-1.8f,y-1.8f,3.6f,3.6f);
                    }
            }else if(glyph=="open"){
                pen.LineJoin=LineJoin.Round;
                e.Graphics.DrawLines(pen,new[]{new Point(7,3),new Point(1,3),new Point(1,15),new Point(13,15),new Point(13,9)});
                e.Graphics.DrawLine(pen,7,9,15,1);
                e.Graphics.DrawLines(pen,new[]{new Point(10,1),new Point(15,1),new Point(15,6)});
            }else if(glyph=="exit"){
                e.Graphics.DrawArc(pen,2,2,12,12,-55,290);e.Graphics.DrawLine(pen,8,0,8,8);
            }
        }
        e.Graphics.Restore(state);
    }
    protected override void OnRenderItemText(ToolStripItemTextRenderEventArgs e){
        int left=P(e.Item.Tag is string?44:12);
        var box=new Rectangle(left,0,e.Item.Width-left-P(e.Item.Tag is string?12:32),e.Item.Height);
        TextRenderer.DrawText(e.Graphics,e.Text,e.TextFont,box,e.Item.Enabled?e.Item.ForeColor:SystemColors.GrayText,
            TextFormatFlags.Left|TextFormatFlags.VerticalCenter|TextFormatFlags.SingleLine|TextFormatFlags.NoPrefix|TextFormatFlags.PreserveGraphicsClipping|TextFormatFlags.PreserveGraphicsTranslateTransform);
    }
    protected override void OnRenderSeparator(ToolStripSeparatorRenderEventArgs e){
        using(var pen=new Pen(Color.FromArgb(42,171,190,217)))e.Graphics.DrawLine(pen,P(11),e.Item.Height/2,e.Item.Width-P(11),e.Item.Height/2);
    }
}
}
