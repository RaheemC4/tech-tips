using System;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Windows.Forms;
class InstallerScreenshot {
 [STAThread] static int Main(string[] args){
  Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);
  var assembly=Assembly.LoadFrom(Path.GetFullPath(args[0]));
  // Capture a fresh install on a sample account. Never publish the operator's
  // user name, real drive capacity or registered app path.
  string root=@"C:\Users\Alex\AppData\Local\Programs\TechLoungeTweaks";
  var location=assembly.GetType("TechLoungeSetup.InstallLocation",true);
  location.GetField("Default").SetValue(null,root);
  location.GetField("Registered").SetValue(null,null);
  using(var runner=(IDisposable)Activator.CreateInstance(assembly.GetType("TechLoungeSetup.Installation",true),new object[]{root,false}))
  using(var form=(Form)Activator.CreateInstance(assembly.GetType("TechLoungeSetup.SetupWindow",true),new object[]{runner}))
  using(var timer=new Timer{Interval=250}){
   timer.Tick+=(s,e)=>{
    var flags=BindingFlags.NonPublic|BindingFlags.Instance;
    if(!(bool)runner.GetType().GetField("Removing").GetValue(runner)){
     var space=form.GetType().GetField("space",flags).GetValue(form);
     if(space==null)throw new Exception("Setup could not read the sample destination.");
     space.GetType().GetField("Free").SetValue(space,128L*1024*1024*1024);
    }
    timer.Stop();
    using(var bitmap=new Bitmap(form.Width,form.Height)){form.DrawToBitmap(bitmap,form.ClientRectangle);bitmap.Save(args[1],System.Drawing.Imaging.ImageFormat.Png);}
    form.Close();
   };
   form.Shown+=(s,e)=>timer.Start();Application.Run(form);
  }return 0;
 }
}
