using System;
using System.Diagnostics;
using System.IO;
using System.Threading;
using System.Windows.Forms;

namespace TechLoungeSetup {
// Invoked from the uninstaller's temporary directory. The helper and its
// private engine copy stay outside the installation until removal finishes.
sealed class Installation : IDisposable {
    public readonly string Root;
    public readonly bool Removing=true;
    internal bool ExplainApproval {get{return true;}}
    public volatile int Percent,Stage;
    public string Error;
    public string Warning {get{return null;}}
    public int ExitCode=1223;
    public bool CancelRequested {get{return false;}}
    public void Cancel(){}
    public void Reset(string root){Percent=Stage=0;Error=null;ExitCode=1223;}
    public Installation(string root,bool update){Root=root;}
    public void Dispose(){}
    [STAThread] static int Main(string[] args){
        if(args.Length!=1 || !Path.IsPathRooted(args[0])) return 1;
        bool owner;
        using(var gate=new Mutex(true,@"Local\TechLoungeSetup-"+System.Security.Principal.WindowsIdentity.GetCurrent().User.Value,out owner)){
            if(!owner)return 1618;
            try {
                TechLounge.PopupDpi.Enable();
                Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);
                var run=new Installation(Path.GetFullPath(args[0]),false);
                using(var form=new SetupWindow(run))Application.Run(form);
                return run.ExitCode;
            }finally{gate.ReleaseMutex();}
        }
    }
    public int Run(){
        try{
            string engine=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"remove-engine.exe");
            Percent=10;
            File.Copy(Path.Combine(Root,"Uninstall.exe"),engine,true);
            Percent=30;
            using(var process=Process.Start(new ProcessStartInfo(engine,"/S _?="+Root){UseShellExecute=false,CreateNoWindow=true})){
                Stage=1;
                process.WaitForExit();
                if(process.ExitCode==1223)throw new IOException("Removal cancelled. Approve the Windows prompt to remove the DWM check.");
                if(process.ExitCode!=0)throw new IOException("Close Tech Lounge, finish quick actions and approve removal of the DWM check.");
            }
            Percent=95;
            if(File.Exists(Path.Combine(Root,"current.txt"))||File.Exists(Path.Combine(Root,"TechLounge.exe")))
                throw new IOException("Windows is still using some files. Close the app and try again.");
            Percent=100;return ExitCode=0;
        }catch(Exception e){Error=e.Message;return ExitCode=1;}
    }
}
}
