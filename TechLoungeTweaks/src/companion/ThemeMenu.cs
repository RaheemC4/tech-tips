using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace TechLounge {
sealed class ThemeMenu:ContextMenuStrip {
    readonly Timer fade=new Timer{Interval=15};
    readonly System.Diagnostics.Stopwatch elapsed=new System.Diagnostics.Stopwatch();
    internal float Highlight {get;private set;}
    // DropDownMenu reapplies DefaultPadding during layout to reserve its
    // native image gutter. Our renderer already owns the whole icon column.
    int inset;
    protected override Padding DefaultPadding {get{return new Padding(0,inset,0,inset);}}
    internal void SizeGutters(float scale){inset=(int)Math.Round(3*scale);Padding=DefaultPadding;}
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
        e.Graphics.SmoothingMode=SmoothingMode.AntiAlias;
        using(var path=Popup.Round(new Rectangle(0,0,e.ToolStrip.Width-1,e.ToolStrip.Height-1),P(14)))
        using(var pen=new Pen(Color.FromArgb(46,166,187,220)))e.Graphics.DrawPath(pen,path);
    }
    protected override void OnRenderMenuItemBackground(ToolStripItemRenderEventArgs e){
        e.Graphics.SmoothingMode=SmoothingMode.AntiAlias;
        if(e.Item.Selected&&e.Item.Enabled){
            var menu=e.ToolStrip as ThemeMenu;
            float opacity=menu==null?1:menu.Highlight;
            var tint=(e.Item.Tag as string)=="exit"?Color.FromArgb(255,114,127):accent;
            using(var path=Popup.Round(new Rectangle(P(4),P(1),e.Item.Width-2*P(4),e.Item.Height-2*P(1)),P(10)))
            using(var fill=new SolidBrush(Color.FromArgb((int)(38*opacity),tint)))e.Graphics.FillPath(fill,path);
        }
        var option=e.Item as ToolStripMenuItem;
        if(option!=null&&option.Checked){
            int tick=P(16);
            TraySymbols.Draw(e.Graphics,"check",new Rectangle(e.Item.Width-P(26),(e.Item.Height-tick)/2,tick,tick),Color.FromArgb(193,218,255));
        }
        string glyph=e.Item.Tag as string;
        if(glyph==null)return;
        int size=P(18);
        var colour=glyph=="exit"?TraySymbols.Colour("exit"):glyph=="quick"?Tint(128,158,169,3):Color.FromArgb(186,207,240);
        TraySymbols.Draw(e.Graphics,glyph,new Rectangle(P(13),(e.Item.Height-size)/2+1,size,size),colour);
    }
    protected override void OnRenderItemText(ToolStripItemTextRenderEventArgs e){
        int left=P(e.Item.Tag is string?41:13);
        // GDI centres the line box, leaving the visible Segoe glyphs a little low.
        var box=new Rectangle(left,-P(1),e.Item.Width-left-P(e.Item.Tag is string?11:31),e.Item.Height);
        TextRenderer.DrawText(e.Graphics,e.Text,e.TextFont,box,e.Item.Enabled?e.Item.ForeColor:SystemColors.GrayText,
            TextFormatFlags.Left|TextFormatFlags.NoPadding|TextFormatFlags.VerticalCenter|TextFormatFlags.SingleLine|TextFormatFlags.NoPrefix|TextFormatFlags.PreserveGraphicsClipping|TextFormatFlags.PreserveGraphicsTranslateTransform);
    }
    protected override void OnRenderSeparator(ToolStripSeparatorRenderEventArgs e){
        using(var pen=new Pen(Color.FromArgb(42,171,190,217)))e.Graphics.DrawLine(pen,P(11),e.Item.Height/2,e.Item.Width-P(11),e.Item.Height/2);
    }
}
}
