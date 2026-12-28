using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Windows.Forms;

namespace TechLounge {
static class PopupMotionChecks {
    static bool navigationOnly;
    static void Pump(int duration,Action sample=null){
        var watch=Stopwatch.StartNew();
        while(watch.ElapsedMilliseconds<duration){Application.DoEvents();if(sample!=null)sample();System.Threading.Thread.Sleep(4);}
        Application.DoEvents();
    }
    static void Require(bool condition,string message){if(!condition)throw new Exception(message);}
    static GlassButton Plan(Control parent){
        if(parent.AccessibleName=="Power plan")return (GlassButton)parent;
        foreach(Control child in parent.Controls){var result=Plan(child);if(result!=null)return result;}return null;
    }
    static void Motion(){
        using(var window=new Form{Location=new Point(40,40),StartPosition=FormStartPosition.Manual,Size=new Size(180,100),ShowInTaskbar=false})
        using(var motion=new PopupMotion(window,true)){
            window.Shown+=(s,e)=>motion.Show();window.Show();
            Require(window.Opacity==0,"Opening must start invisible");
            var tops=new List<int>();var alpha=new List<double>();
            Pump(420,()=>{tops.Add(window.Top);alpha.Add(window.Opacity);});
            Require(tops.TrueForAll(y=>y==40),"Opening moved away from the tray anchor");
            Require(alpha.Exists(a=>a>0&&a<1),"Entrance did not fade progressively");
            Require(window.Top==40&&window.Opacity==1,"Opening did not settle exactly");
            window.Close();Require(!window.IsDisposed,"Close skipped its animation");Pump(55);
            int top=window.Top;double opacity=window.Opacity;
            Require(opacity>0&&opacity<1,"Close did not fade progressively");
            motion.Reopen();Require(window.Top==top&&window.Opacity==opacity,"Reopening jumped to a different pose");
            Pump(420);Require(!window.IsDisposed&&window.Top==40&&window.Opacity==1,"Interrupted close did not reopen");
            window.Close();Pump(250);Require(window.IsDisposed,"Animated close never completed");
        }
        using(var window=new Form{ShowInTaskbar=false})using(var motion=new PopupMotion(window,false)){
            window.Shown+=(s,e)=>motion.Show();window.Show();Require(window.Opacity==1,"Reduced motion hid the window");
            window.Close();Require(window.IsDisposed,"Reduced motion delayed closure");
        }
    }
    static void Dropdown(){
        using(var tray=new Tray(true))using(var popup=new Popup(tray))
        using(var outside=new Form{ShowInTaskbar=false,Location=new Point(20,20),StartPosition=FormStartPosition.Manual,Size=new Size(160,100)}){
            var work=Screen.FromPoint(Cursor.Position).WorkingArea;popup.Location=new Point(work.Left+40,work.Top+40);
            popup.Show();popup.Activate();Pump(420);
            // Showing on another monitor can rebuild content for its DPI.
            var plan=Plan(popup);plan.Focus();var menu=plan.ContextMenuStrip;
            tray.Window=popup;
            popup.JobChanged("plans");
            Require(Plan(popup)==plan&&!plan.IsDisposed&&plan.Focused,"Plan refresh rebuilt the panel or lost focus");
            plan.PerformClick();Pump(30);Require(menu.Visible,"Power selector did not open");
            CaptureMenu(menu,"tray-power-menu.png");
            popup.JobChanged("plans");
            Require(menu.Visible&&Plan(popup)==plan,"Plan refresh closed an open menu");
            // Model the native menu dismissing itself on the selector's mouse-down,
            // followed by the selector receiving the same click on mouse-up.
            var oldPointer=Cursor.Position;Cursor.Position=plan.PointToScreen(new Point(plan.Width/2,plan.Height/2));
            Require(plan.ClientRectangle.Contains(plan.PointToClient(Cursor.Position)),"Pointer did not reach selector: "+Cursor.Position+" versus "+plan.PointToScreen(Point.Empty)+" size "+plan.Size);
            menu.Close(ToolStripDropDownCloseReason.AppClicked);popup.Activate();plan.PerformClick();Cursor.Position=oldPointer;Pump(30);
            Require(!menu.Visible,"The selector reopened the menu on its dismissal click");
            Pump(520);plan.PerformClick();Pump(30);Require(menu.Visible,"A later click could not reopen the menu; popup disposed="+popup.IsDisposed+" plan disposed="+plan.IsDisposed+" current="+object.ReferenceEquals(plan,Plan(popup))+" focused="+popup.ContainsFocus);
            plan.PerformClick();Pump(30);Require(!menu.Visible,"Visible menu did not toggle closed");
            Require(((ToolStripMenuItem)menu.Items[0]).Checked,"Active power plan lacked a selected marker");
            tray.Window=popup;menu.Items[0].PerformClick();Pump(30);
            Require(Plan(popup)!=null,"Power selection navigated to a confirmation screen");
            Require(!Plan(popup).Enabled,"Power selector allowed overlapping changes");
            tray.Jobs["power"]=new Job{Message="Permission denied."};popup.Render();
            bool errorVisible=false;foreach(Control c in popup.Controls)foreach(Control child in c.Controls)if(child is Label&&child.Text=="Permission denied.")errorVisible=true;
            Require(errorVisible,"Power switch failure disappeared silently");
            var verified=new Dictionary<string,object>{{"plans",new object[]{new Dictionary<string,object>{{"id","ultimate"},{"name","Ultimate Performance"},{"active",true}}}}};
            tray.Jobs["power"]=new Job{Result=verified};tray.Jobs["plans"]=tray.Jobs["power"];popup.Render();
            Require(Plan(popup).Text.StartsWith("Ultimate Performance plan"),"Verified selection did not update the dropdown label");
            Require(((ToolStripMenuItem)Plan(popup).ContextMenuStrip.Items[0]).Checked,"Verified selection did not update its marker");
            Pump(250);Require(popup.Visible&&!popup.IsDisposed,"Atomic page redraw dismissed the popup");
            var handle=popup.Handle;popup.Close();Pump(45);popup.Reveal();Pump(420);
            Require(!popup.IsDisposed&&popup.Handle==handle,"Rapid tray reopening recreated the popup");
            outside.Show();outside.Activate();Pump(300);Require(popup.IsDisposed,"Outside activation did not finish dismissal");
        }
    }
    static void MenuAlignment(ContextMenuStrip menu){
        // Inspect painted text and icon ink, not just the control rectangles.
        float scale=PopupDpi.PointerScale();
        using(var image=new Bitmap(menu.Width,menu.Height)){
            menu.DrawToBitmap(image,menu.ClientRectangle);
            foreach(ToolStripItem item in menu.Items){
                if(!(item.Tag is string))continue;
                int top=image.Height,bottom=-1,left=image.Width,right=-1;
                int textTop=image.Height,textBottom=-1,textLeft=image.Width;
                for(int y=item.Bounds.Top;y<item.Bounds.Bottom;y++)for(int x=0;x<image.Width;x++){
                    Color pixel=image.GetPixel(x,y);
                    if(pixel.R<115&&pixel.G<115&&pixel.B<115)continue;
                    if(x<35*scale){
                        top=Math.Min(top,y);bottom=Math.Max(bottom,y);
                        left=Math.Min(left,x);right=Math.Max(right,x);
                    }else{
                        textTop=Math.Min(textTop,y);textBottom=Math.Max(textBottom,y);
                        textLeft=Math.Min(textLeft,x);
                    }
                }
                Require(right>=left&&textBottom>=textTop&&Math.Abs((left+right)/2f-22*scale)<2&&
                    Math.Abs(textLeft-41*scale)<2*scale&&Math.Abs(top+bottom-textTop-textBottom)<=4*scale,
                    item.Text+" icon or text drifted from the menu grid");
            }
        }
    }
    static void Appearance(bool menuOnly=false){
        using(var tray=new Tray(true))using(var menu=tray.CreateMenu()){
            bool invoked=false;
            var inspect=tray.AddTrayItems(menu,()=>invoked=true);
            menu.Show(new Point(40,40));Pump(40);
            Require(inspect.Text=="Hardware inspector"&&menu.Items.Count==8&&menu.Items[4].Text=="Recent connections"&&
                menu.Items["InspectorOptions"].Text=="Inspector settings · MCP off","Hardware menu entries or MCP status missing");
            Require(menu.Region!=null&&!menu.Region.IsVisible(0,0),"Menu corners remained square");
            foreach(ToolStripItem item in menu.Items)if(!(item is ToolStripSeparator)){
                Require(item.Bounds.Left==menu.ClientSize.Width-item.Bounds.Right,"Menu row has uneven horizontal gutters");
                int reserve=(int)Math.Round(56*PopupDpi.PointerScale());
                Require(item.Width>=TextRenderer.MeasureText(item.Text,menu.Font).Width+reserve,"Menu clipped its icon/text padding");
            }
            menu.Items[0].Select();MenuAlignment(menu);CaptureMenu(menu,"tray-menu.png");Require(menu.Items[0].Selected,"Menu selection failed");menu.Items[0].PerformClick();Require(invoked,"Menu action failed");menu.Close();
            if(menuOnly)return;
            var entries=new List<object>();for(int i=0;i<12;i++)entries.Add(new Dictionary<string,object>{{"id","fixture"+i},{"name","Temporary files "+i},{"human","225 MB"},{"bytes",225L*1024*1024},{"default",true}});
            tray.Jobs["scan"]=new Job{Result=new Dictionary<string,object>{{"items",entries.ToArray()}}};
            using(var popup=new Popup(tray)){
                typeof(Popup).GetField("page",System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Instance).SetValue(popup,"scan");popup.Render();popup.Show();Pump(420);
                var viewport=(TrayBodyPanel)typeof(Popup).GetField("body",System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Instance).GetValue(popup);
                Require(!viewport.AutoScroll,"Native scrollbar chrome remained enabled");
                int rows=0;foreach(Control c in viewport.Controls)if(c is CheckBox&&c.Visible&&c.Bottom<=viewport.Height)rows++;
                Require(rows==12,"Cleanup did not show every complete row together");
                Button clean=null;foreach(Control c in popup.Controls)if(c is Button&&c.Text.StartsWith("Clean up "))clean=(Button)c;
                Require(clean!=null&&clean.Bottom<=popup.ClientSize.Height,"Cleanup action did not stay in the footer");
                Require(Popup.FontFor(10,false).Name.StartsWith("TL Orbit Text"),"Tray failed to load the private Manrope text face");
                CheckBox last=null;foreach(Control c in viewport.Controls)if(c is CheckBox)last=(CheckBox)c;
                Require(FindButton(popup,"Next")==null&&FindButton(popup,"Previous")==null,"Cleanup retained pagination");
                Require(last!=null&&last.Visible&&last.Focus(),"Last cleanup option was not visible/focusable");
                Require(last.Top>=0&&last.Bottom<=viewport.Height,"Cleanup clipped an option");
                popup.Render();Pump(30);
                foreach(Control c in viewport.Controls)if(c is Label&&c.Text=="Disk cleanup")Require(c.Top==0,"Cleanup heading left its fixed header");
                // Keep the twelve-row stress check above. The guide shows the nine real categories.
                if(!string.IsNullOrEmpty(Environment.GetEnvironmentVariable("TLT_TRAY_FIXTURES"))){
                    string[] labels={"Your temp files","Windows temp files","Windows Update cache","Delivery Optimization","Crash dumps","Thumbnail cache","Windows error reports","Prefetch data","Recycle Bin"};
                    string[] sizes={"7.9 GB","0 B","0 B","0 B","475.7 MB","8.1 MB","0 B","0 B","3.8 GB"};
                    long[] bytes={8489562048,0,0,0,498807603,8493465,0,0,4080218931};
                    string[] ids={"user_temp","windows_temp","update_cache","delivery_cache","crash_dumps","thumbnails","error_reports","prefetch","recycle"};
                    entries.Clear();
                    for(int i=0;i<labels.Length;i++)entries.Add(new Dictionary<string,object>{{"id",ids[i]},{"name",labels[i]},{"human",sizes[i]},{"bytes",bytes[i]},{"default",i<7}});
                    tray.Jobs["scan"]=new Job{Result=new Dictionary<string,object>{{"items",entries.ToArray()}}};
                    popup.Render();Pump(320);Capture(popup,"tray-cleanup.png");
                }
                tray.Jobs["clean"]=new Job{Message="Freed 1.6 GB. Skipped 514 files in use or protected by Windows."};
                typeof(Popup).GetField("page",System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Instance).SetValue(popup,"clean");popup.Render();Pump(30);
                Button review=FindButton(popup,"Review cleanup");Label result=null;foreach(Control c in viewport.Controls){if(c is Label&&c.Text.StartsWith("Freed 1.6"))result=(Label)c;}
                Require(result!=null&&result.Height<=popup.Pixels(65),"Short result reserved an oversized empty text area: "+(result==null?"missing":result.Height+" width="+result.Width+" scale80="+popup.Pixels(80)+" font="+result.Font.Size));
                Require(review!=null&&review.Top>=viewport.Bottom&&review.Bottom<=popup.ClientSize.Height,"Review cleanup still required scrolling");Capture(popup,"tray-result.png");
                var current=new Dictionary<string,object>{{"name","NVIDIA GeForce RTX 5090"},{"installed","617.42"},{"latest","617.42"},{"status","current"}};
                var unknown=new Dictionary<string,object>{{"name","Intel UHD Graphics 770"},{"installed","32.0.101.7088"},{"latest",null},{"status","unknown"}};
                tray.Jobs["drivers"]=new Job{Result=new Dictionary<string,object>{{"gpus",new object[]{current,unknown}}}};
                typeof(Popup).GetField("page",System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Instance).SetValue(popup,"drivers");popup.Render();Pump(340);
                int cards=0;bool unknownLabel=false;foreach(Control c in viewport.Controls)if(c is TrayGpuCard){var card=(TrayGpuCard)c;cards++;Require(card.Green==(card.StatusText=="Up to date"),"Unverified GPU status was represented as current");unknownLabel|=card.StatusText=="Couldn’t verify";}
                Require(cards==2&&unknownLabel,"Driver cards lost a GPU or misrepresented unknown status");Capture(popup,"tray-drivers.png");
                var checkAgain=FindButton(popup,"Check again");Require(checkAgain.Focus(),"Driver recheck lost keyboard focus");Pump(30);Require(checkAgain.Top>=0&&checkAgain.Bottom<=checkAgain.Parent.Height,"Driver recheck was clipped");
                var outdated=new Dictionary<string,object>{{"name","NVIDIA GeForce RTX 5090"},{"vendor","NVIDIA"},{"installed","617.20"},{"latest","617.42"},{"status","update"},{"url","https://us.download.nvidia.com/Windows/fixture.exe"}};
                tray.Jobs["drivers"]=new Job{Result=new Dictionary<string,object>{{"gpus",new object[]{outdated}}}};popup.Render();Pump(340);
                Require(FindButton(popup,"Download driver")!=null,"Outdated GPU lacked a download action");Capture(popup,"tray-drivers-update.png");
                outdated["name"]="NVIDIA GeForce RTX 5090 Laptop GPU";popup.Render();Pump(340);
                Require(FindButton(popup,"Download driver").Top>=viewport.Bottom,"Long GPU name clipped the update actions");Capture(popup,"tray-drivers-long-name.png");
                outdated["name"]="NVIDIA GeForce RTX 5090";popup.Render();Pump(340);
                Require(Popup.FontFor(10,true).Bold||Popup.FontFor(10,true).Name.Contains("SemiBold"),"Tray emphasis lost its semibold weight");
                tray.Window=popup;tray.SetUpdateAvailable(true);Require(FindButton(popup,"● Update available")==null,"Update indicator appeared outside Quick actions");
                typeof(Popup).GetField("page",System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Instance).SetValue(popup,"home");popup.Render();
                Require(FindButton(popup,"● Update available")!=null,"Available update lacked its compact indicator");Capture(popup,"tray-update-indicator.png");
                tray.SetUpdateAvailable(false);Require(FindButton(popup,"● Update available")==null&&FindButton(popup,"Updates")==null,"Tray retained a redundant update control");
                Require(FindButton(popup,"Open app").Width==popup.ClientSize.Width-popup.Pixels(40),"Normal footer retained the empty update column");Capture(popup,"companion.png");
                var pageField=typeof(Popup).GetField("page",System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Instance);
                tray.FinishJob("restore",tray.Jobs["restore"]=new Job(),new Dictionary<string,object>{{"ok",true},{"created",true},{"message","Restore point created."}});
                pageField.SetValue(popup,"restore");popup.Render();Pump(340);Capture(popup,"tray-restore.png");
                foreach(Control control in viewport.Controls)Require(control.Bottom<=viewport.Height,"Secondary page overflowed the viewport");
                Require(Math.Abs(Popup.FontFor(10,false,1.5f).Size/Popup.FontFor(10,false,1).Size-1.5)<.01,"Font scale did not match the popup DPI");
                popup.Dispose();
            }
        }
    }
    static void CaptureMenu(ContextMenuStrip menu,string filename){
        string directory=Environment.GetEnvironmentVariable("TLT_TRAY_FIXTURES");
        if(string.IsNullOrEmpty(directory))return;
        using(var image=new Bitmap(menu.Width,menu.Height))
        using(var clipped=new Bitmap(menu.Width,menu.Height)){
            menu.DrawToBitmap(image,menu.ClientRectangle);
            using(var g=Graphics.FromImage(clipped)){
                g.SetClip(menu.Region,System.Drawing.Drawing2D.CombineMode.Replace);
                g.DrawImageUnscaled(image,0,0);
            }
            clipped.Save(Path.Combine(directory,filename),System.Drawing.Imaging.ImageFormat.Png);
        }
    }
    static void SaveFixture(Popup popup,string path){
        if(navigationOnly)return;
        using(var bitmap=popup.Snapshot())bitmap.Save(path);
    }
    static void Capture(Popup popup,string name){string directory=Environment.GetEnvironmentVariable("TLT_TRAY_FIXTURES");if(string.IsNullOrEmpty(directory))return;popup.ActiveControl=null;Pump(340);SaveFixture(popup,Path.Combine(directory,name));}
    static Button FindButton(Control parent,string prefix){
        foreach(Control c in parent.Controls){if(c is Button&&(c.Text.StartsWith(prefix)||c.AccessibleName==prefix))return (Button)c;var child=FindButton(c,prefix);if(child!=null)return child;}return null;
    }
    static GlassButton Dock(Popup popup,string title){
        foreach(Control child in popup.Controls){
            var button=child as GlassButton;
            if(button!=null&&button.DockItem&&button.Text==title)return button;
        }
        throw new Exception("Missing tray tab: "+title);
    }
    static TrayReading Reading(Control parent,string route){
        var reading=parent as TrayReading;
        if(reading!=null&&reading.Route==route)return reading;
        foreach(Control child in parent.Controls){
            var found=Reading(child,route);
            if(found!=null)return found;
        }
        return null;
    }
    static void VerifyHome(Popup popup){
        var plan=Plan(popup);
        Require(plan!=null&&plan.Enabled&&plan.ContextMenuStrip!=null,"Home lost its power plan selector");
        foreach(Control child in plan.Parent.Controls)
            Require(child==plan||(!(child is ButtonBase)&&!child.TabStop),"Home retained an extra interactive shortcut");
        foreach(var route in new[]{"scan","connection","restore","drivers"}){
            var reading=Reading(plan.Parent,route);
            Require(reading!=null&&reading.Visible&&!reading.TabStop,"Missing read-only Home status for "+route);
        }
    }
    static void HomeContinuity(){
        using(var tray=new Tray(true))using(var popup=new Popup(tray)){
            tray.Window=popup;popup.Show();Pump(240);
            var home=Dock(popup,"Home");
            var gpu=Reading(popup,"drivers");
            var grid=(TrayReadings)gpu.Parent;
            popup.ShowReadings(new Dictionary<string,object>{{"cpu",44},{"gpu",36},{"ram",52},{"cleanupEstimate","2.6 GB"}});
            Require(Reading(popup,"scan").Value=="2.6 GB","Tray did not use the shared estimate");
            Label temperatures=null;
            foreach(Control child in grid.Parent.Controls)if(child is Label&&child.Text.Contains("CPU"))temperatures=(Label)child;
            Require(temperatures!=null&&temperatures.Text.Contains("44 °C")&&temperatures.Text.Contains("36 °C")&&
                temperatures.Text.Contains("52%")&&temperatures.Bottom<=grid.Top,"Missing or overlapping hardware readings");
            Capture(popup,"home-sensors.png");
            popup.ShowReadings(new Dictionary<string,object>{{"gpu",35},{"ram",53}});
            Require(temperatures.Text.Contains("CPU N/A")&&temperatures.Text.Contains("35 °C"),"Missing sensor kept an old value");
            double angle=gpu.Orbit.Angle;
            for(int i=0;i<10;i++){
                home.PerformClick();Pump(18);
                Require(Reading(popup,"drivers")==gpu&&!gpu.IsDisposed,"Re-selecting Home restarted the indicators");
            }
            Require(grid.Animating==PopupMotion.Enabled(),"Home ignored the motion preference");
            Require((angle!=gpu.Orbit.Angle)==grid.Animating,"Home motion did not match its timer");
            angle=gpu.Orbit.Angle;
            tray.DriverChecked(DriverStatus.Checking);
            Require(gpu.Busy&&gpu.Orbit.Angle==angle,"Starting a check moved the orbit");
            Pump(55);
            angle=gpu.Orbit.Angle;
            tray.DriverChecked(DriverStatus.Current);
            Require(!gpu.Busy&&gpu.Orbit.Angle==angle,"Completing a check moved the orbit");
            popup.Render();
            Require(Reading(popup,"drivers").Orbit.Angle==angle,"A layout refresh reset the orbit");
            Require(!grid.Animating,"Layout refresh left an old timer running");
            grid=(TrayReadings)Reading(popup,"drivers").Parent;
            Dock(popup,"Speed").PerformClick();Pump(38);
            Require(!grid.Animating,"Home timer kept running on another tab");
            home.PerformClick();
            var returning=Reading(popup,"drivers");
            Require(returning.Orbit.Angle==angle,"Returning Home jumped to a different phase");
            Pump(65);
            home.PerformClick();
            Require(Reading(popup,"drivers")==returning,"Home click interrupted a returning transition");
            Require((returning.Orbit.Angle!=angle)==PopupMotion.Enabled(),"Home did not resume its previous motion");
            var preference=typeof(PopupMotion).GetField("reduceMotion",System.Reflection.BindingFlags.Static|System.Reflection.BindingFlags.NonPublic);
            try{
                preference.SetValue(null,true);
                popup.Render();
                var still=Reading(popup,"drivers");
                angle=still.Orbit.Angle;Pump(70);
                Require(!((TrayReadings)still.Parent).Animating&&still.Orbit.Angle==angle,"Reduce motion kept animating Home");
            }finally{PopupMotion.ReloadPreference();}
        }
    }
    static void DownloadWhileBrowsing(){
        // Drive the real click handlers with preview jobs. No worker or installer runs.
        using(var tray=new Tray(true))using(var popup=new Popup(tray)){
            tray.Window=popup;
            tray.Jobs["scan"]=new Job{Running=true};
            var speed=tray.Jobs["connection"]=new Job{Running=true};
            var gpu=new Dictionary<string,object>{{"name","GPU"},{"vendor","NVIDIA"},{"installed","1"},{"latest","2"},{"status","update"},{"url","https://us.download.nvidia.com/Windows/fixture.exe"}};
            tray.Jobs["drivers"]=new Job{Result=new Dictionary<string,object>{{"gpus",new object[]{gpu}}}};
            popup.Show();
            foreach(var title in new[]{"Cleanup","Speed"}){
                Dock(popup,title).PerformClick();
                Dock(popup,"Home").PerformClick();
            }
            Dock(popup,"Drivers").PerformClick();
            FindButton(popup,"Download driver").PerformClick();
            var download=tray.Jobs["drivers"];
            Require(download.Running,"Download did not start");
            Dock(popup,"Home").PerformClick();
            var cleanup=Reading(popup,"scan");
            Require(cleanup!=null&&cleanup.Busy,"Home lost the running scan");
            for(int percent=0;percent<=100;percent++){
                tray.ApplyProgress("drivers",download,new Dictionary<string,object>{{"label","Downloading driver… "+percent+"%"}});
                tray.ApplyProgress("connection",speed,new Dictionary<string,object>{{"label","Testing… "+percent}});
                Require(!cleanup.IsDisposed,"Driver progress replaced Disk cleanup at "+percent+"%");
            }
            Dock(popup,"Cleanup").PerformClick();
            Require(Dock(popup,"Cleanup").Selected,"Disk cleanup stopped responding during download");
            Dock(popup,"Home").PerformClick();
            Dock(popup,"Drivers").PerformClick();
            Require(tray.Jobs["drivers"]==download&&download.Message.EndsWith("100%"),"Reopening lost the active download");
            Dock(popup,"Home").PerformClick();
            var drivers=Reading(popup,"drivers");
            Require(drivers!=null&&drivers.Busy,"Driver download lost its Home progress");
            download.Running=false;download.Message="Driver installer opened.";tray.RefreshJob("drivers");
            Require(!drivers.IsDisposed&&!drivers.Busy,"Driver completion replaced the Home reading or left it busy");
        }
    }
    static void ResponsiveProgress(){
        DownloadWhileBrowsing();
        using(var tray=new Tray(true))using(var popup=new Popup(tray)){
            tray.Window=popup;var job=new Job{Running=true,Message="Measuring idle latency"};tray.Jobs["connection"]=job;
            typeof(Popup).GetField("page",System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Instance).SetValue(popup,"connection");popup.Render();popup.Show();Pump(420);
            var back=Dock(popup,"Home");Require(back.Enabled,"Connection screen lacked an active Home tab");
            for(int i=0;i<100;i++){job.Message="Testing download "+i;popup.JobChanged("connection");Require(!back.IsDisposed,"Progress replaced the navigation controls");}
            back.PerformClick();var connection=Reading(popup,"connection");Require(connection!=null&&connection.Busy&&job.Running,"Home did not retain the running test");
            for(int i=0;i<100;i++){job.Message="Testing upload "+i;popup.JobChanged("connection");Require(!connection.IsDisposed,"Background progress rebuilt the home screen");}
            Dock(popup,"Speed").PerformClick();Require(object.ReferenceEquals(tray.Jobs["connection"],job),"Reopening started a second connection test");
            Require(Dock(popup,"Speed").Selected,"Could not return to the running test");
            popup.Close();Pump(40);popup.Reveal();Pump(750);
            var viewport=(Control)typeof(Popup).GetField("body",System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Instance).GetValue(popup);
            Require(!popup.IsDisposed&&viewport.Left==popup.Pixels(20),"Interrupted page motion did not settle after close/reopen");
            popup.Dispose();
        }
    }
    static void PageMotion(){
        using(var window=new Form{Location=new Point(40,40),StartPosition=FormStartPosition.Manual,Size=new Size(380,400),ShowInTaskbar=false})
        using(var body=new Panel{Location=new Point(24,94),Size=new Size(332,200)}){
            window.Controls.Add(body);window.Show();var original=window.Bounds;var taller=new Rectangle(original.Left,original.Top-90,original.Width,original.Height+90);
            using(var motion=new TrayPageMotion(window,body,24,()=>body.Height=window.ClientSize.Height-172,()=>false)){
                motion.Start(original,taller,20,true);Require(body.Left==44&&window.Bounds==original,"Page entrance skipped its initial pose");
                var offsets=new List<int>();var heights=new List<int>();Pump(360,()=>{offsets.Add(body.Left-24);heights.Add(window.Height);});
                Require(offsets.Exists(x=>x>0&&x<20)&&offsets.TrueForAll(x=>x>=0&&x<=20),"Page content skipped intermediate positions or overshot");
                Require(heights.Exists(h=>h>original.Height&&h<taller.Height),"Cleanup viewport height snapped instead of animating");
                Require(body.Left==24&&window.Bounds==taller&&!motion.Running,"Page entrance did not settle exactly");
                motion.Start(taller,original,-20,true);Pump(55);int position=motion.Offset;var current=window.Bounds;motion.Pause();motion.Start(current,taller,position,true);
                Require(motion.Offset==position&&window.Bounds==current,"Rapid page reversal jumped to a new pose");Pump(360);
                motion.Start(taller,original,-20,false);Require(window.Bounds==original&&body.Left==24&&!motion.Running,"Reduced motion did not switch immediately");
            }
        }
    }
    sealed class PaintProbe:Control {internal int Frames;protected override void OnPaint(PaintEventArgs e){Frames++;e.Graphics.Clear(Color.MidnightBlue);base.OnPaint(e);}}
    static void AtomicRedraw(){
        using(var window=new Form{Location=new Point(40,40),StartPosition=FormStartPosition.Manual,Size=new Size(220,160),ShowInTaskbar=false,TopMost=true})
        using(var body=new Panel{Bounds=new Rectangle(0,0,180,100)})using(var probe=new PaintProbe{Bounds=new Rectangle(0,0,160,80)}){
            window.Controls.Add(body);window.Show();Pump(30);
            using(var batch=new TrayRedrawBatch(window,body)){body.Controls.Add(probe);probe.CreateControl();probe.Invalidate();window.Invalidate(true);Pump(40);Require(probe.Frames==0,"Rebuilding controls exposed intermediate painted frames");}
            Pump(40);Require(probe.Frames>0&&window.Visible&&body.Visible,"Atomic redraw failed to restore the visible page");
        }
    }
    static GlassButton PrimaryButton(Popup popup){
        GlassButton action=null;
        int count=0,selected=0;
        foreach(Control c in popup.Controls){
            var b=c as GlassButton;
            if(b==null||!b.Visible)continue;
            if(b.Primary){Require(action==null,"Duplicate primary action");action=b;}
            if(b.DockItem){
                count++;
                if(b.Selected)selected++;
                Require(b.Bottom<=popup.ClientSize.Height&&b.Enabled,"Unreachable tab");
            }
        }
        Require(count==5&&selected==1,"Expected five tabs and one active page");
        Require(action!=null&&action.Top==popup.ClientSize.Height-popup.Pixels(120)&&
            action.Height==popup.Pixels(40),"Action moved out of the fixed footer");
        return action;
    }
    static void UpdateNavigation(){
        using(var tray=new Tray(true))using(var popup=new Popup(tray)){
            tray.Window=popup;popup.Show();Pump(340);
            var options=(ContextMenuStrip)typeof(Popup).GetField("options",System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Instance).GetValue(popup);
            Action<bool,bool> verifyMenu=(open,updates)=>{
                FindButton(popup,"More actions").PerformClick();Pump(60);
                Require(options.Visible&&options.Items[0].Visible==open&&options.Items[1].Visible==updates,"Menu duplicated or lost an action");
                int height=options.Padding.Vertical;
                foreach(ToolStripItem item in options.Items)if(item.Visible)height+=item.Height;
                Require(options.Items[3].Visible&&options.Height==height,"Menu retained space for a hidden action");
            };
            verifyMenu(false,true);
            options.Items[1].PerformClick();options.Close();Pump(340);
            var action=PrimaryButton(popup);
            Require(action.Text=="Check now"&&!tray.Jobs.ContainsKey("updates"),"Opening Updates started work or left the tray");
            verifyMenu(true,false);options.Close();Pump(70);
            tray.Jobs["updates"]=new Job{Running=true,Message="Checking for updates…"};tray.RefreshJob("updates");
            Require(!action.Enabled&&action.Text=="In progress","Running update offered a duplicate check");
            tray.Jobs["updates"]=new Job{Failed=true,Message="Will retry later.",Completed=DateTime.Now};tray.RefreshJob("updates");
            Require(action.Enabled&&action.Text=="Check now","Update retry was unavailable");
            Dock(popup,"Speed").PerformClick();Pump(320);
            verifyMenu(true,true);options.Close();Pump(70);
            Dock(popup,"Home").PerformClick();Pump(320);
            verifyMenu(false,true);options.Close();
            tray.SetUpdateAvailable(true);FindButton(popup,"● Update available").PerformClick();
            Require(action.Text=="Check now","Update indicator failed to open tray status");
        }
    }
    static void NavigateDock(){
        UpdateNavigation();
        using(var tray=new Tray(true))using(var popup=new Popup(tray)){
            tray.Window=popup;
            popup.Show();Pump(340);
            VerifyHome(popup);
            var action=PrimaryButton(popup);
            foreach(string title in new[]{"Speed","Restore","Home","Restore","Speed","Home"}){
                var tab=Dock(popup,title);
                tab.PerformClick();
                Require(tab.Selected&&action==PrimaryButton(popup),"Tab selection or action surface changed");
                Require(action.Text==(title=="Home"?"Open app":title=="Speed"?"Start test":"Create point"),"Wrong action for "+title);
            }
            Require(!tray.Jobs.ContainsKey("restore")&&!tray.Jobs.ContainsKey("connection"),"Opening a tab started a task");
        }
    }
    static void CleanupFooter(){
        NavigateDock();
        using(var tray=new Tray(true))using(var popup=new Popup(tray)){
            tray.Window=popup;popup.Show();Pump(420);
            var page=typeof(Popup).GetField("page",System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Instance);
            var body=(TrayBodyPanel)typeof(Popup).GetField("body",System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Instance).GetValue(popup);
            Action verify=()=>{
                var clean=PrimaryButton(popup);
                Require(clean.Left==popup.Pixels(20)&&clean.Right==popup.ClientSize.Width-popup.Pixels(20),"Cleanup button lost its equal margins");
                Require(body.Bottom<=clean.Top-popup.Pixels(12),"Cleanup rows overlapped the footer");
            };
            tray.Jobs["scan"]=new Job{Running=true,Message="Scanning disk"};page.SetValue(popup,"scan");popup.Render();
            Pump(350,verify);Require(!PrimaryButton(popup).Enabled,"Cleanup was enabled before scan results");
            var names=new[]{"Your temp files","Windows temp files","Windows Update cache","Delivery Optimization","Crash dumps","Thumbnail cache","Windows error reports","Prefetch data","Recycle Bin"};
            var sizes=new[]{"285.2 MB","116 B","0 B","1.5 MB","0 B","0 B","0 B","0 B","3.2 MB"};
            long[] bytes={299053875,116,0,1572864,0,0,0,0,3355443};
            var entries=new List<object>();for(int i=0;i<names.Length;i++)entries.Add(new Dictionary<string,object>{{"id","fixture"+i},{"name",names[i]},{"human",sizes[i]},{"bytes",bytes[i]},{"default",i<7}});
            tray.Jobs["scan"]=new Job{Result=new Dictionary<string,object>{{"items",entries.ToArray()}}};popup.Render();Pump(80,verify);
            Require(PrimaryButton(popup).Enabled,"Cleanup did not enable after a selected result");
            var empty=FindButton(popup,"5 empty categories");Require(empty!=null,"Unused categories were not folded");
            empty.PerformClick();Pump(320);
            int disabled=0;
            foreach(Control c in body.Controls)if(c is CheckBox&&!c.Enabled)disabled++;
            Require(disabled==5,"Empty categories should be visible and unavailable after expanding");
            FindButton(popup,"Hide empty categories").PerformClick();Pump(320);
            foreach(Control c in body.Controls)if(c is CheckBox)((CheckBox)c).Checked=false;
            Require(!PrimaryButton(popup).Enabled,"Empty cleanup selection remained actionable");
            foreach(Control c in body.Controls)if(c is CheckBox){((CheckBox)c).Checked=true;break;}
            Require(PrimaryButton(popup).Enabled,"Re-selecting a category did not restore cleanup");
            string chosen=PrimaryButton(popup).Text;
            PrimaryButton(popup).PerformClick();
            var cancel=FindButton(popup,"Cancel");
            Require(cancel!=null&&PrimaryButton(popup).Text.StartsWith("Delete ")&&!cancel.Bounds.IntersectsWith(PrimaryButton(popup).Bounds),
                "Cleanup lost its separate confirmation");
            PrimaryButton(popup).PerformClick();
            Require(!tray.Jobs.ContainsKey("clean"),"A double-click bypassed the delete confirmation");
            cancel.PerformClick();
            Require(PrimaryButton(popup).Text==chosen&&!tray.Jobs.ContainsKey("clean"),"Cancel changed the selection or started deletion");
            Dock(popup,"Home").PerformClick();Pump(55);
            var available=Reading(popup,"scan");
            Require(available!=null&&available.Value==289.9.ToString("0.#")+" MB"&&available.AccessibleDescription!=null&&available.AccessibleDescription.Contains(available.Value),
                "Home should include unselected files in the available amount");
            Dock(popup,"Cleanup").PerformClick();Pump(350,verify);
            Require(PrimaryButton(popup).Text==chosen,"Home changed the amount selected for deletion");
            string screenshot=Environment.GetEnvironmentVariable("TLT_POPUP_SCREENSHOT");
            if(!string.IsNullOrEmpty(screenshot))SaveFixture(popup,screenshot);
            popup.Dispose();
        }
    }
    sealed class ResizeProbe:NativeWindow,IDisposable {
        internal int Sizes;internal bool Copied;
        internal ResizeProbe(Control window){AssignHandle(window.Handle);}
        protected override void WndProc(ref Message message){
            if(message.Msg==0x47&&message.LParam!=IntPtr.Zero){var position=(TrayGeometry.WindowPosition)System.Runtime.InteropServices.Marshal.PtrToStructure(message.LParam,typeof(TrayGeometry.WindowPosition));if((position.Flags&1)==0){Sizes++;Copied|=(position.Flags&0x100)==0;}}
            base.WndProc(ref message);
        }
        public void Dispose(){ReleaseHandle();}
    }
    static void TransitionPixels(){
        using(var tray=new Tray(true))using(var popup=new Popup(tray)){
            tray.Window=popup;
            tray.Jobs["scan"]=new Job{Result=new Dictionary<string,object>{{"items",new object[]{new Dictionary<string,object>{{"id","fixture"},{"name","Your temp files"},{"human","225 MB"},{"bytes",225L*1024*1024},{"default",true}}}}}};
            tray.Jobs["connection"]=new Job{Running=true,Message="Testing download"};
            var page=typeof(Popup).GetField("page",System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Instance);
            // A scan rendered before Show must also reserve the action and navigation area.
            page.SetValue(popup,"scan");popup.Render();
            // Keep screen comparisons away from Windows notification toasts.
            popup.Left=Screen.FromRectangle(popup.Bounds).WorkingArea.Left+popup.Pixels(40);
            popup.Show();Pump(420);
            var original=PrimaryButton(popup);IntPtr handle=original.Handle;
            Require(original.Text.StartsWith("Clean up "),"Hidden-to-visible cleanup lost its primary action");
            var stableBounds=popup.Bounds;int stableFooterTop=original.PointToScreen(Point.Empty).Y;
            using(var resize=new ResizeProbe(popup)){
            foreach(string route in new[]{"scan","home","connection","scan","home","drivers","scan","home"}){
                page.SetValue(popup,route);popup.Render();Pump(340,()=>{Require(popup.Left==stableBounds.Left&&popup.Width==stableBounds.Width&&Math.Abs(popup.Bottom-stableBounds.Bottom)<=1&&Math.Abs(original.PointToScreen(Point.Empty).Y-stableFooterTop)<=1,"Navigation moved the anchored footer during "+route+": "+stableBounds+" to "+popup.Bounds+", footer "+stableFooterTop+" to "+original.PointToScreen(Point.Empty).Y);});
                Require(object.ReferenceEquals(original,PrimaryButton(popup))&&original.Handle==handle,"Navigation recreated the footer HWND");
                using(var actual=new Bitmap(popup.Width,popup.Height,System.Drawing.Imaging.PixelFormat.Format24bppRgb))
                using(var expected=new Bitmap(popup.Width,popup.Height,System.Drawing.Imaging.PixelFormat.Format24bppRgb)){
                    using(var graphics=Graphics.FromImage(actual))graphics.CopyFromScreen(popup.Location,Point.Empty,popup.Size);
                    popup.DrawToBitmap(expected,popup.ClientRectangle);
                    long error=0;int count=0;
                    for(int y=popup.ClientSize.Height-popup.Pixels(62);y<popup.ClientSize.Height-popup.Pixels(14);y+=2)for(int x=popup.Pixels(22);x<popup.ClientSize.Width-popup.Pixels(22);x+=2){var a=actual.GetPixel(x,y);var b=expected.GetPixel(x,y);error+=Math.Abs(a.R-b.R)+Math.Abs(a.G-b.G)+Math.Abs(a.B-b.B);count+=3;}
                    long bodyError=0;int bodyCount=0;
                    for(int y=popup.Pixels(94);y<popup.ClientSize.Height-popup.Pixels(80);y+=4)for(int x=popup.Pixels(24);x<popup.ClientSize.Width-popup.Pixels(20);x+=4){var a=actual.GetPixel(x,y);var b=expected.GetPixel(x,y);bodyError+=Math.Abs(a.R-b.R)+Math.Abs(a.G-b.G)+Math.Abs(a.B-b.B);bodyCount+=3;}
                    Require((double)bodyError/bodyCount<.3,"Native page retained old pixels during "+route+": "+((double)bodyError/bodyCount).ToString("F3"));
                    Require((double)error/count<.2,"Native footer retained old pixels during "+route+": "+((double)error/count).ToString("F3"));
                }
                // Late background messages must not recreate the chrome either.
                if(route=="connection"){tray.Jobs["connection"].Running=false;tray.Jobs["connection"].Message="Test complete. Download 1684 Mbps.";}
                tray.RefreshJob("connection");Require(original.Handle==handle,"Background result recreated the footer");
            }
            Require(resize.Sizes==0,"Ordinary navigation must keep the rounded window and footer stationary");}
            tray.Accent=Color.MediumPurple;popup.Render();Require(((GlassButton)original).Tint==tray.Accent,"Persistent footer lost selected theme tint");
            popup.Dispose();
        }
    }
    static void ConnectionResults(){
        using(var waiting=new TrayMetricCard("Upload",null,"Mbps","upload",Color.Blue)){
            waiting.UpdateValue(0.0,"Mbps",false,true,true);
            Require(waiting.Value=="…"&&waiting.Caption=="Testing…","Stalled upload displayed a measured zero");
            waiting.UpdateValue(null,"Mbps",false,false);
            Require(waiting.Value=="Unavailable"&&waiting.Caption=="Not measured","Failed upload retained live state");
        }
        Require(TrayMetricCard.Number(0,true)=="Unavailable"&&TrayMetricCard.Number(null,true)=="Unavailable"&&TrayMetricCard.Number(double.NaN,false)=="Unavailable","Invalid speed became a measured result");
        Require(TrayMetricCard.Number(119.48,true)==119.5.ToString("0.0")&&TrayMetricCard.Number(7.43,false)==7.43.ToString("0.##"),"Metric precision changed");
        using(var tray=new Tray(true))using(var popup=new Popup(tray)){
            tray.Window=popup;tray.Jobs["connection"]=new Job{Result=new Dictionary<string,object>{{"download_mbps",0.0},{"upload_mbps",119.48},{"idle_ms",7.43},{"grade","A+"}}};
            typeof(Popup).GetField("page",System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Instance).SetValue(popup,"connection");popup.Render();popup.Show();Pump(420);
            var body=(TrayBodyPanel)typeof(Popup).GetField("body",System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Instance).GetValue(popup);int cards=0;
            foreach(Control control in body.Controls){Require(control.Bottom<=body.Height,"Connection results require scrolling");var card=control as TrayMetricCard;if(card==null)continue;cards++;if(card.AccessibleName.StartsWith("Download"))Require(card.Caption=="Not measured","Zero download shown as success");if(card.AccessibleName.StartsWith("Bufferbloat"))Require(card.Value=="A+"&&card.StatusColor==Color.FromArgb(61,220,151),"A+ lost green status");}
            Require(cards==4&&FindButton(popup,"Test again")!=null,"Connection metrics/retry missing");
            var before=new List<TrayMetricCard>();foreach(Control control in body.Controls)if(control is TrayMetricCard)before.Add((TrayMetricCard)control);
            var running=new Job{Running=true,Message="Measuring idle latency"};tray.Jobs["connection"]=running;popup.JobChanged("connection");Require(before.TrueForAll(card=>card.Value=="…"),"Retry retained old results instead of placeholders");Capture(popup,"tray-connection-testing.png");
            tray.ApplyProgress("connection",running,new Dictionary<string,object>{{"label","Testing download"},{"res",new Dictionary<string,object>{{"idle_ms",7.43}}}});
            Require(before[2].Value==7.43.ToString("0.##")&&before[0].Value=="…"&&before[0].Caption=="Testing…"&&before[1].Value=="…","Idle partial did not populate independently");Capture(popup,"tray-connection-partial.png");
            tray.ApplyProgress("connection",running,new Dictionary<string,object>{{"res",new Dictionary<string,object>{{"idle_ms",7.43},{"download_mbps",850.4}}}});
            Require(before[0].Value==850.4.ToString("0.0")&&before[1].Value=="…","Download partial waited for upload");
            foreach(var card in before)Require(body.Controls.Contains(card)&&!card.IsDisposed,"Partial results replaced native cards");
            Require(!FindButton(popup,"Testing…").Enabled,"Running connection allowed duplicate tests");
            tray.ApplyProgress("connection",running,new Dictionary<string,object>{{"res",new Dictionary<string,object>{{"idle_ms",7.43},{"download_mbps",850.4},{"upload_mbps",90.0},{"grade","A+"},{"live_fields",new[]{"upload_mbps","grade"}}}}});
            Require(running.Down==null&&running.Up.Count==1&&running.Up[0]==90,"Chart included unmeasured samples");
            Require(before[1].Caption.Contains("Live")&&before[3].Caption=="Live estimate","Live fields were not marked provisional");
            tray.ApplyProgress("connection",running,new Dictionary<string,object>{{"res",new Dictionary<string,object>{{"idle_ms",7.43},{"latency_live_ms",12.0},{"latency_phase","Upload"},{"download_mbps",850.4},{"upload_mbps",150.0},{"grade","A+"},{"live_fields",new[]{"upload_mbps","grade","idle_ms"}}}}});
            Require(before[2].Caption=="ms · Idle"&&before[2].Value==7.43.ToString("0.##"),"Latency card displayed loaded latency instead of idle ping");
            var speeds=new List<double>();Pump(230,()=>{double speed;if(double.TryParse(before[1].Value,out speed))speeds.Add(speed);});
            if(PopupMotion.Enabled())Require(speeds.Exists(speed=>speed>90&&speed<150),"Live speed jumped directly to its next value");
            if(PopupMotion.Enabled())Require(double.Parse(before[1].Value)<145,"Live number transition is still too abrupt");
            Pump(1300);Require(Math.Abs(double.Parse(before[1].Value)-150)<.2,"Live speed failed to approach its target: "+before[1].Value);
            // Synthetic samples exercise both traces and the rolling limit.
            var snapshot=new Dictionary<string,object>{{"idle_ms",7.43},{"download_server","Clouvider London"},{"upload_server","Clouvider Amsterdam"},{"grade","A+"}};
            foreach(string field in new[]{"download_mbps","upload_mbps"}){
                snapshot["live_fields"]=new[]{field};
                for(int i=0;i<52;i++){
                    snapshot[field]=(field=="download_mbps"?850.4:119.48)*(1-.7*Math.Exp(-i*.14)+.04*Math.Sin(i*.69));
                    tray.ApplyProgress("connection",running,new Dictionary<string,object>{{"res",snapshot}});
                }
            }
            Require(running.Down.Count==48&&running.Up.Count==48,"Speed traces were not bounded");
            Require(before[0].Server=="London"&&before[1].Server=="Amsterdam","Each direction needs its own server");
            tray.FinishJob("connection",running,new Dictionary<string,object>{{"download_mbps",850.4},{"upload_mbps",119.48},{"idle_ms",7.43},{"grade","A+"},{"download_server","Clouvider London"},{"upload_server","Clouvider Amsterdam"}});
            Pump(1350);
            Require(tray.LastSpeedTest==running,"Completed speed test was not remembered");
            Require(before[0].Server=="London"&&before[0].Samples==running.Down&&before[1].Samples==running.Up,"Charts lost server or rate history");
            Require(before[2].Value==7.43.ToString("0.##")&&before[2].Caption=="ms · Idle","Final latency failed to restore the idle baseline");
            Require(before[3].Value=="A+"&&FindButton(popup,"Test again").Enabled,"Completed results lost grade/retry");
            Require(PrimaryButton(popup).Text=="Test again"&&FindButton(popup,"More actions")!=null,"Connection lost retry or app access");
            Capture(popup,"tray-connection.png");
            string screenshot=Environment.GetEnvironmentVariable("TLT_CONNECTION_SCREENSHOT");if(!string.IsNullOrEmpty(screenshot))SaveFixture(popup,screenshot);
            popup.Dispose();
        }
    }
    static void LoadingNavigation(){
        using(var tray=new Tray(true))using(var popup=new Popup(tray)){
            tray.Window=popup;popup.Show();Pump(420);
            tray.Jobs["restore"]=new Job{Running=true,Message="Working…"};typeof(Popup).GetField("page",System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Instance).SetValue(popup,"restore");popup.Render();Pump(360);
            var body=(Control)typeof(Popup).GetField("body",System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Instance).GetValue(popup);TrayActivityIndicator indicator=null;foreach(Control control in body.Controls)if(control is TrayActivityIndicator)indicator=(TrayActivityIndicator)control;
            Require(indicator!=null,"Running action has no spinner");var timer=(Timer)typeof(TrayActivityIndicator).GetField("frames",System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Instance).GetValue(indicator);
            if(PopupMotion.Enabled()){
                Require(timer.Enabled,"Navigation redraw left the visible spinner timer stopped");
                using(var first=new Bitmap(indicator.Width,indicator.Height))using(var second=new Bitmap(indicator.Width,indicator.Height)){
                    using(var graphics=Graphics.FromImage(first))graphics.CopyFromScreen(indicator.PointToScreen(Point.Empty),Point.Empty,indicator.Size);Pump(130);using(var graphics=Graphics.FromImage(second))graphics.CopyFromScreen(indicator.PointToScreen(Point.Empty),Point.Empty,indicator.Size);
                    int changed=0;for(int y=0;y<first.Height;y++)for(int x=0;x<first.Width;x++)if(first.GetPixel(x,y)!=second.GetPixel(x,y))changed++;Require(changed>5,"Visible spinner pixels did not animate after page navigation");
                }
            }
        }
    }
    static void RefreshFeedback(){
        using(var tray=new Tray(true)){
            var gpu=new Dictionary<string,object>{{"name","NVIDIA GeForce RTX 5090"},{"installed","621.47"},{"status","current"}};
            var result=new Dictionary<string,object>{{"gpus",new object[]{gpu}}};
            tray.Jobs["drivers"]=new Job{Result=result};
            using(var popup=new Popup(tray,true)){
                tray.Window=popup;popup.Show();Pump(310);
                var refresh=(GlassButton)FindButton(popup,"Check again");
                var more=FindButton(popup,"More actions");
                Require(refresh.Text=="Check again"&&more.Text=="More actions",
                    "Windows must have native names for both icon buttons");
                Require(refresh.Top==more.Top&&refresh.Size==more.Size&&refresh.Width==refresh.Height&&!refresh.Busy,
                    "More and refresh must share a button size and centre line");
                refresh.PerformClick();Pump(45);
                refresh=(GlassButton)FindButton(popup,"Check again");
                var running=tray.Jobs["drivers"];
                Require(running.Running&&refresh.Busy&&!refresh.Enabled&&running.Result==result,
                    "Driver recheck must retain readings and disable repeat clicks");
                bool checking=false;
                var viewport=(Control)typeof(Popup).GetField("body",System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Instance).GetValue(popup);
                foreach(Control control in viewport.Controls)
                    if(control is TrayGpuCard)checking=((TrayGpuCard)control).Checking;
                Require(checking,"Previous GPU reading vanished during refresh");
                refresh.PerformClick();
                Require(tray.Jobs["drivers"]==running,"Recheck queued a second worker");
                Require(refresh.Spinning==PopupMotion.Enabled(),"Driver refresh ignored motion preference");
                if(PopupMotion.Enabled()){
                    using(var a=new Bitmap(refresh.Width,refresh.Height))
                    using(var b=new Bitmap(refresh.Width,refresh.Height)){
                        refresh.DrawToBitmap(a,refresh.ClientRectangle);Pump(90);refresh.DrawToBitmap(b,refresh.ClientRectangle);
                        int changed=0;
                        for(int y=0;y<a.Height;y++)for(int x=0;x<a.Width;x++)if(a.GetPixel(x,y)!=b.GetPixel(x,y))changed++;
                        Require(changed>10,"Refresh arrows did not rotate during the check");
                    }
                }
                Capture(popup,"tray-drivers-refresh.png");
                Dock(popup,"Home").PerformClick();
                Require(!refresh.Visible&&!refresh.Spinning,"Hidden refresh kept its animation timer");
                var drivers=Reading(popup,"drivers");
                Require(drivers!=null&&drivers.Busy,"In-progress driver check lost its home indicator");
                Dock(popup,"Drivers").PerformClick();Pump(1220);
                refresh=(GlassButton)FindButton(popup,"Check again");
                Require(!running.Running&&!refresh.Spinning&&!refresh.Busy&&refresh.Enabled,
                    "Completed refresh kept animating or failed to re-enable");
            }
        }
    }
    static void LoadingIcons(){
        RefreshFeedback();
        using(var tray=new Tray(true))foreach(string action in new[]{"scan","drivers","restore"})using(var popup=new Popup(tray)){
            tray.Window=popup;tray.Jobs[action]=new Job{Running=true,Message="Working…"};typeof(Popup).GetField("page",System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Instance).SetValue(popup,action);popup.Render();popup.Show();
            var body=(Control)typeof(Popup).GetField("body",System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Instance).GetValue(popup);
            int symbols=0,spinners=0;Label progress=null;TrayActivityIndicator indicator=null;
            foreach(Control control in popup.Controls)if(control is TrayHeader&&((TrayHeader)control).Symbol!="")symbols++;
            foreach(Control control in body.Controls){if(control is TraySymbolBadge)symbols++;if(control is TrayActivityIndicator){spinners++;indicator=(TrayActivityIndicator)control;}if(control is Label&&control.Text==Job.Starting(action))progress=(Label)control;}
            Require(symbols==1&&spinners==1,"Running "+action+" must have one heading icon and one spinner");Require(progress!=null&&progress.Bottom<indicator.Top&&indicator.Bottom<=body.Height&&progress.TextAlign==ContentAlignment.MiddleCenter,"Progress label and animated line must align without overlapping");
            var timer=(Timer)typeof(TrayActivityIndicator).GetField("frames",System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Instance).GetValue(indicator);
            if(PopupMotion.Enabled()){
                Require(timer.Enabled,"Visible loading animation did not start");
                using(var first=new Bitmap(indicator.Width,indicator.Height))using(var second=new Bitmap(indicator.Width,indicator.Height)){indicator.DrawToBitmap(first,indicator.ClientRectangle);System.Threading.Thread.Sleep(80);indicator.DrawToBitmap(second,indicator.ClientRectangle);int changed=0;for(int y=0;y<first.Height;y++)for(int x=0;x<first.Width;x++)if(first.GetPixel(x,y)!=second.GetPixel(x,y))changed++;Require(changed>5,"Loading frames did not visibly advance");}
            }
            indicator.Visible=false;Require(!timer.Enabled,"Hidden indicator kept its animation timer running");indicator.Visible=true;
            indicator.Report("Downloading driver… 35%");
            Require(!timer.Enabled&&indicator.AccessibleName=="35% complete","Known progress still animated continuously");
            indicator.Report(Job.Starting(action));
            string directory=Environment.GetEnvironmentVariable("TLT_TRAY_FIXTURES");if(!string.IsNullOrEmpty(directory))SaveFixture(popup,Path.Combine(directory,"tray-"+action+"-loading.png"));
        }
    }
    [STAThread] static int Main(string[] args){
        try{PopupDpi.Enable();Application.EnableVisualStyles();
            if(args.Length==2&&args[1]=="--menu-only"){
                Appearance(true);
                File.WriteAllText(args[0],"PASS: tray menu routes, MCP status, icon alignment, sizing and selection.");
                return 0;
            }
            navigationOnly=args.Length>1&&args[1]=="--navigation-only";
            HomeContinuity();
            if(navigationOnly){
                CleanupFooter();ResponsiveProgress();ConnectionResults();
                File.WriteAllText(args[0],"PASS: Home animation continuity, read-only indicators, Updates menu, tab navigation, cleanup totals and selection, background progress and connection results. No screen capture or app actions ran.");
                return 0;
            }
            if(args.Length>1&&args[1]=="--pages-only"){LoadingNavigation();LoadingIcons();Appearance();CleanupFooter();TransitionPixels();ResponsiveProgress();ConnectionResults();File.WriteAllText(args[0],"PASS: one correct heading icon on every running action, compact progress, cleanup layout, persistent footer geometry/pixels, background navigation and independent connection results. No app actions ran.");return 0;}LoadingNavigation();LoadingIcons();Motion();PageMotion();AtomicRedraw();Dropdown();Appearance();CleanupFooter();TransitionPixels();ResponsiveProgress();ConnectionResults();File.WriteAllText(args[0],"PASS: driver refresh movement and retained results, menu gutters, anchored native entrance, opacity frames, exact settling, close/reopen continuity, reduced motion, dropdown dismissal-click guard, rounded menu sizing, all cleanup rows visible together, stable non-overlapping footer through loading and animated reversal, selection enablement, selection persistence, inline power selection, 200 progress updates without replacing navigation controls, background navigation, bounded page motion frames, animated height, rapid reversal, reduced page motion, atomic redraw without intermediate paints, persistent chrome HWNDs, native footer/page pixel comparisons during rapid navigation, bottom-anchored popup and footer throughout every navigation frame, theme updates, partial connection results without replacing cards, pending/retry/error states, mixed-DPI fonts and outside dismissal. No app actions ran.");return 0;}
        catch(Exception error){File.WriteAllText(args[0],error.ToString());return 1;}
    }
}
}
