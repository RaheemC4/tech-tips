using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Security.Cryptography;
using System.Security.Principal;
using System.Text;
using Microsoft.Win32;

namespace TechLounge {
// Shared by setup and the Explorer command. A silent upgrade must never ask for UAC.
// The only privileged inputs are the embedded build and a fixed choice of operation.
static class MemorySetup {
    internal const string Pending="MemorySetupPending";
    internal static bool CanProvision(bool admin,bool silent,bool update){
        return admin || (!silent && !update);
    }
    internal static bool Elevated(){
        using(var identity=WindowsIdentity.GetCurrent())
            return new WindowsPrincipal(identity).IsInRole(WindowsBuiltInRole.Administrator);
    }
    internal static bool AfterInstall(bool silent,bool update){
        using(var key=Registry.CurrentUser.CreateSubKey(@"Software\TechLoungeTweaks"))
            key.SetValue(Pending,1,RegistryValueKind.DWord);
        bool admin=Elevated();
        return CanProvision(admin,silent,update) && Provision(false,admin)==0;
    }
    internal static bool NeedsSetup(string sid){
        using(var key=Registry.CurrentUser.OpenSubKey(@"Software\TechLoungeTweaks")){
            if(key!=null && Object.Equals(key.GetValue(Pending),1))return true;
        }
        return !File.Exists(Path.Combine(MemoryNative.Folder(sid),MemoryNative.FileName));
    }
    static string Digest(Stream input){
        using(var sha=SHA256.Create())return BitConverter.ToString(sha.ComputeHash(input)).Replace("-","");
    }
    internal static bool MatchesBundle(Stream installed){
        using(var payload=Assembly.GetExecutingAssembly().GetManifestResourceStream("DwmHelper"))
            return payload!=null && installed.Length==payload.Length && Digest(installed)==Digest(payload);
    }
    internal static ProcessStartInfo Command(string file,string digest,bool manual,bool admin){
        if(digest.Length!=64 || !System.Text.RegularExpressions.Regex.IsMatch(digest,@"\A[A-F0-9]{64}\z"))
            throw new InvalidDataException("Invalid embedded memory digest.");
        string path=Convert.ToBase64String(Encoding.Unicode.GetBytes(file));
        string action=manual?"exit [TechLoungeMemory.DwmCheck]::InstallAndReduce($bytes)":
                             "[TechLoungeMemory.DwmCheck]::Install($bytes);exit 0";
        string script="$ErrorActionPreference='Stop';"+
            "$p=[Text.Encoding]::Unicode.GetString([Convert]::FromBase64String('"+path+"'));"+
            "$bytes=[IO.File]::ReadAllBytes($p);"+
            "$sha=[Security.Cryptography.SHA256]::Create();"+
            "if([BitConverter]::ToString($sha.ComputeHash($bytes)).Replace('-','') -ne '"+digest+"'){exit 13};"+
            "$null=[Reflection.Assembly]::Load($bytes);"+action;
        string system=Environment.SystemDirectory;
        return new ProcessStartInfo(Path.Combine(system,@"WindowsPowerShell\v1.0\powershell.exe"),
            "-NoProfile -NonInteractive -EncodedCommand "+Convert.ToBase64String(Encoding.Unicode.GetBytes(script))){
            UseShellExecute=!admin,Verb=admin?"":"runas",WorkingDirectory=system,
            CreateNoWindow=true,WindowStyle=ProcessWindowStyle.Hidden};
    }
    internal static int Provision(bool manual,bool admin){
        // Keep the transfer read-only until the child exits. Hash the embedded resource,
        // never a file from the user's profile. Verify and load the same bytes in memory.
        string file=Path.Combine(Path.GetTempPath(),"TechLounge-"+Guid.NewGuid().ToString("N")+".bin");
        using(var input=Assembly.GetExecutingAssembly().GetManifestResourceStream("DwmHelper")){
            string digest=Digest(input);
            input.Position=0;
            using(var output=new FileStream(file,FileMode.CreateNew,FileAccess.Write,FileShare.Read))
                input.CopyTo(output);
            try{
                using(var guard=File.OpenRead(file))
                using(var child=Process.Start(Command(file,digest,manual,admin)))
                    return child.WaitForExit(60000)?child.ExitCode:1460;
            }finally{File.Delete(file);}
        }
    }
}
}
