using System;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Win32;

namespace TechLoungeSetup {
static class Program {
    public static string Root;
    [STAThread] static int Main(string[] args) {
        bool silent=Array.Exists(args,a=>a.Equals("/S",StringComparison.OrdinalIgnoreCase));
        bool update=Array.Exists(args,a=>a.Equals("/UPDATE",StringComparison.OrdinalIgnoreCase));
        try {
            Root=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs","TechLoungeTweaks");
            using(var key=Registry.CurrentUser.OpenSubKey(@"Software\TechLoungeTweaks"))if(key!=null)Root=Convert.ToString(key.GetValue("InstallRoot",Root));
            for(int i=0;i<args.Length;i++)if(args[i].StartsWith("/D=",StringComparison.OrdinalIgnoreCase)){Root=String.Join(" ",args,i,args.Length-i).Substring(3).Trim('"');break;}
            Root=Path.GetFullPath(Root).TrimEnd(Path.DirectorySeparatorChar);
            if(Root.Length<4 || Root.IndexOf('"')>=0)throw new IOException("Choose a valid application installation folder.");
            bool owner;
            using(var gate=new Mutex(true,@"Local\TechLoungeSetup-"+System.Security.Principal.WindowsIdentity.GetCurrent().User.Value,out owner)){
                if(!owner)return 1618;
                try {
                    using(var run=new Installation(Root,update)){
                        if(silent)return run.Run();
                        Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);
                        using(var form=new SetupWindow(run))Application.Run(form);
                        return run.ExitCode;
                    }
                }finally{gate.ReleaseMutex();}
            }
        } catch(Exception ex){if(!silent)MessageBox.Show(ex.Message,"Tech Lounge setup",MessageBoxButtons.OK,MessageBoxIcon.Error);return 1;}
    }
}

sealed class Installation:IDisposable {
    public readonly string Root;
    public readonly bool Removing=false;
    readonly bool update;
    readonly string cache=Path.Combine(Path.GetTempPath(),"TechLoungeSetup-"+Guid.NewGuid().ToString("N"));
    volatile bool cancel;
    public volatile int Percent,Stage;
    public string Error,Warning;
    public int ExitCode=0;
    public bool CancelRequested {get{return cancel;}}
    public Installation(string root,bool isUpdate){Root=root;update=isUpdate;}
    public void Cancel(){cancel=true;}
    public int Run(){
        try {
            Directory.CreateDirectory(cache);
            string engine=Path.Combine(cache,"engine.exe"),status=Path.Combine(cache,"status.txt");
            using(var input=new FileStream(Assembly.GetExecutingAssembly().Location,FileMode.Open,FileAccess.Read,FileShare.Read))
            using(var output=new FileStream(engine,FileMode.CreateNew,FileAccess.Write,FileShare.None)){
                if(input.Length<16)throw new IOException("Installer payload is missing.");
                input.Position=input.Length-16;byte[] footer=new byte[16];if(input.Read(footer,0,16)!=16||System.Text.Encoding.ASCII.GetString(footer,0,8)!="TLTSETUP")throw new IOException("Installer payload is invalid.");
                long remaining=BitConverter.ToInt64(footer,8);
                if(remaining<=0||remaining>input.Length-16||remaining>1024L*1024*1024)throw new IOException("Installer payload length is invalid.");
                input.Position=input.Length-16-remaining;
                using(var sha=SHA256.Create()){
                    byte[] buffer=new byte[1024*1024];
                    while(remaining>0){if(cancel)return ExitCode=1223;int count=input.Read(buffer,0,(int)Math.Min(buffer.Length,remaining));if(count==0)throw new IOException("Installer payload is incomplete.");sha.TransformBlock(buffer,0,count,null,0);output.Write(buffer,0,count);remaining-=count;}
                    sha.TransformFinalBlock(new byte[0],0,0);
                    if(BitConverter.ToString(sha.Hash).Replace("-","").ToLowerInvariant()!=SetupBuild.EngineHash)throw new IOException("Installer payload verification failed. Download setup again.");
                }
            }
            if(cancel)return ExitCode=1223;
            // Reject an unusable destination before NSIS can select its registered default.
            Directory.CreateDirectory(Root);
            var start=new ProcessStartInfo(engine,"/S "+(update?"/UPDATE ":"")+"/D="+Root){UseShellExecute=false,CreateNoWindow=true};
            start.EnvironmentVariables["TLT_SETUP_STATUS"]=status;
            start.EnvironmentVariables["TLT_SETUP_ROOT"]=Root;
            using(var process=Process.Start(start)){
                while(!process.WaitForExit(100)){
                    ReadProgress(status);
                    if(cancel&&Stage<3)File.WriteAllText(status+".cancel","");
                }
                ReadProgress(status);ExitCode=process.ExitCode;
            }
            if(ExitCode==1223)return ExitCode;
            if(ExitCode!=0)throw new IOException("Installation could not finish. Close Tech Lounge, check free space and try again. ");
            Stage=4;Percent=99;
            string installed=File.ReadAllText(Path.Combine(Root,"current.txt")).Trim();
            if(installed!=SetupBuild.Version)throw new IOException("Installed version did not match this setup package.");
            string folder=Path.Combine(Root,"versions",installed);
            Verify(Path.Combine(folder,"TechLoungeTweaks.exe"),SetupBuild.CoreHash);
            Verify(Path.Combine(folder,"TechLounge.exe"),SetupBuild.TrayHash);
            if(!File.Exists(Path.Combine(Root,"Uninstall.exe")))throw new IOException("Uninstaller is missing.");
            if(File.Exists(status+".warning"))Warning=File.ReadAllText(status+".warning");
            Percent=100;return ExitCode=0;
        }catch(Exception ex){Error=ex.Message;return ExitCode=1;}
        finally{Dispose();}
    }
    void ReadProgress(string path){
        try{using(var stream=new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.ReadWrite))using(var reader=new StreamReader(stream)){
            var fields=reader.ReadToEnd().Split('|');int stage,percent;
            if(fields.Length==2&&Int32.TryParse(fields[0],out stage)&&Int32.TryParse(fields[1],out percent)&&stage>=0&&stage<=4&&percent>=Percent&&percent<=98){Stage=stage;Percent=percent;}
        }}catch(IOException){}
    }
    static void Verify(string path,string expected){using(var sha=SHA256.Create())using(var input=File.OpenRead(path)){
        if(BitConverter.ToString(sha.ComputeHash(input)).Replace("-","").ToLowerInvariant()!=expected)throw new IOException("An installed file could not be verified. Run setup again.");
    }}
    public void Dispose(){try{if(Directory.Exists(cache))Directory.Delete(cache,true);}catch(IOException){}catch(UnauthorizedAccessException){}}
}
}
