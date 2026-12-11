using System;using System.Drawing;using System.Drawing.Drawing2D;using System.Windows.Forms;
namespace TechLounge {
static class TraySymbols {
    internal static void Draw(Graphics g,string icon,Rectangle bounds,Color tint){
        var state=g.Save();g.TranslateTransform(bounds.X,bounds.Y);g.ScaleTransform(bounds.Width/24f,bounds.Height/24f);g.SmoothingMode=SmoothingMode.AntiAlias;
        using(var pen=new Pen(tint,1.7f)){pen.StartCap=pen.EndCap=LineCap.Round;pen.LineJoin=LineJoin.Round;
            if(icon=="clean"){g.DrawLines(pen,new[]{new Point(6,12),new Point(6,8),new Point(10,8),new Point(10,3),new Point(14,3),new Point(14,8),new Point(18,8),new Point(18,12),new Point(6,12),new Point(3,21),new Point(21,21),new Point(18,12)});g.DrawLine(pen,9,17,8,21);g.DrawLine(pen,14,17,15,21);}
            else if(icon=="gpu"){g.DrawRectangle(pen,5,5,14,14);g.DrawRectangle(pen,9,9,6,6);for(int i=8;i<19;i+=4){g.DrawLine(pen,i,2,i,5);g.DrawLine(pen,i,19,i,22);g.DrawLine(pen,2,i,5,i);g.DrawLine(pen,19,i,22,i);}}
            else if(icon=="power"){g.DrawLines(pen,new[]{new Point(13,2),new Point(5,13),new Point(11,13),new Point(10,22),new Point(19,10),new Point(13,10),new Point(13,2)});}
            else if(icon=="network"){g.DrawArc(pen,2,4,20,20,140,260);g.DrawLine(pen,12,14,17,9);g.DrawEllipse(pen,11,13,2,2);}
            else if(icon=="restore"){g.DrawArc(pen,4,4,16,16,225,300);g.DrawLines(pen,new[]{new Point(3,3),new Point(3,9),new Point(9,9)});g.DrawLine(pen,12,7,12,12);g.DrawLine(pen,12,12,16,14);}
            else if(icon=="startup"){g.DrawRectangle(pen,3,5,18,15);g.DrawLine(pen,3,9,21,9);g.DrawLines(pen,new[]{new Point(9,12),new Point(15,15),new Point(9,18),new Point(9,12)});}
            else if(icon=="check"){g.DrawEllipse(pen,2,2,20,20);g.DrawLines(pen,new[]{new Point(6,12),new Point(10,16),new Point(18,8)});}
            else {g.DrawEllipse(pen,2,2,20,20);g.DrawLine(pen,12,7,12,13);g.DrawEllipse(pen,11.5f,17,1,1);}
        }g.Restore(state);
    }
}
sealed class TraySymbolBadge:Control {
    readonly string icon;readonly Color tint;
    internal TraySymbolBadge(string icon,Color tint){this.icon=icon;this.tint=tint;TabStop=false;SetStyle(ControlStyles.UserPaint|ControlStyles.OptimizedDoubleBuffer|ControlStyles.AllPaintingInWmPaint,true);}
    protected override void OnPaint(PaintEventArgs e){var popup=FindForm() as Popup;if(popup==null)return;var offset=popup.PointToClient(PointToScreen(Point.Empty));popup.PaintBackdrop(e.Graphics,new Rectangle(-offset.X,-offset.Y,popup.Width,popup.Height));TraySymbols.Draw(e.Graphics,icon,ClientRectangle,tint);}
}
}
