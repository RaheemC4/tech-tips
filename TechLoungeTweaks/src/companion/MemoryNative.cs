using System;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Security.AccessControl;
using System.Security.Principal;
using System.Text;
using Microsoft.Win32;
using Microsoft.Win32.SafeHandles;

namespace TechLounge {
static class MemoryNative {
    [StructLayout(LayoutKind.Sequential)]
    internal struct Status {
        internal uint length,load;
        internal ulong total,available,page,freePage,virt,freeVirt,extended;
        internal long? Available {get{return total==0?null:(long?)available;}}
        internal long? Used {get{return (long)total-Available;}}
    }
    [DllImport("kernel32.dll")] static extern bool GlobalMemoryStatusEx(ref Status status);
    internal static Status Sample(){
        var s=new Status{length=(uint)Marshal.SizeOf(typeof(Status))};
        return GlobalMemoryStatusEx(ref s) && s.available<=s.total && s.total<=long.MaxValue?s:new Status();
    }

    const uint SetQuota=0x0100, QueryLimited=0x1000;
    [DllImport("kernel32.dll",SetLastError=true)]
    static extern SafeProcessHandle OpenProcess(uint access,bool inherit,int id);
    [DllImport("kernel32.dll",CharSet=CharSet.Unicode)]
    static extern bool QueryFullProcessImageName(SafeProcessHandle process,int flags,StringBuilder path,ref int size);
    [DllImport("kernel32.dll")] static extern bool ProcessIdToSessionId(int id,out int session);
    [DllImport("advapi32.dll")] static extern bool OpenProcessToken(SafeProcessHandle process,int access,out SafeAccessTokenHandle token);
    [DllImport("psapi.dll",SetLastError=true)] static extern bool EmptyWorkingSet(SafeProcessHandle process);

    internal static SafeProcessHandle Open(int pid,bool trim=true){
        return OpenProcess(QueryLimited | (trim?SetQuota:0),false,pid);
    }
    internal static string Owner(SafeProcessHandle process){
        SafeAccessTokenHandle token;
        if(!OpenProcessToken(process,8,out token))return null;
        using(token)using(var identity=new WindowsIdentity(token.DangerousGetHandle()))return identity.User.Value;
    }
    // Keep the handle open from verification through the trim, even if the PID exits.
    internal static string Image(SafeProcessHandle process,int pid,int session){
        int actual;
        var path=new StringBuilder(1024);
        int length=path.Capacity;
        if(session<=0 || process.IsInvalid || !ProcessIdToSessionId(pid,out actual) || actual!=session ||
           !QueryFullProcessImageName(process,0,path,ref length))return null;
        return path.ToString();
    }
    internal static bool IsDwm(string image){
        return String.Equals(image,Path.Combine(Environment.SystemDirectory,"dwm.exe"),StringComparison.OrdinalIgnoreCase);
    }
    internal static int Trim(SafeProcessHandle process){
        return EmptyWorkingSet(process)?0:Marshal.GetLastWin32Error();
    }

    internal static string ProgramFiles {
        get {
            using(var machine=RegistryKey.OpenBaseKey(RegistryHive.LocalMachine,RegistryView.Registry64))
            using(var key=machine.OpenSubKey(@"SOFTWARE\Microsoft\Windows\CurrentVersion"))
                return (string)key.GetValue("ProgramFilesDir",null,RegistryValueOptions.DoNotExpandEnvironmentNames);
        }
    }
    internal static string Folder(string sid){
        return Path.Combine(ProgramFiles,"TechLoungeTweaks.Memory-"+new SecurityIdentifier(sid).Value);
    }
    internal const string FileName="DwmCheck.exe";
    static bool Trusted(string sid){
        return sid=="S-1-5-18" || sid=="S-1-5-32-544" ||
            sid=="S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464"; // TrustedInstaller
    }
    internal static void RequireProtected(FileSystemInfo item){
        item.Refresh();
        if(!item.Exists || (item.Attributes&FileAttributes.ReparsePoint)!=0)throw new IOException("Invalid memory helper location.");
        var directory=item as DirectoryInfo;
        FileSystemSecurity security=directory!=null ? (FileSystemSecurity)directory.GetAccessControl() : ((FileInfo)item).GetAccessControl();
        if(!Trusted(security.GetOwner(typeof(SecurityIdentifier)).Value))throw new UnauthorizedAccessException();
        foreach(FileSystemAccessRule rule in security.GetAccessRules(true,true,typeof(SecurityIdentifier))){
            if(rule.AccessControlType!=AccessControlType.Allow || (rule.PropagationFlags&PropagationFlags.InheritOnly)!=0)continue;
            if(!Trusted(rule.IdentityReference.Value) &&
               (rule.FileSystemRights & ~(FileSystemRights.ReadAndExecute|FileSystemRights.Synchronize))!=0)
                throw new UnauthorizedAccessException("Unsafe memory helper permissions.");
        }
    }
    internal static string ProtectedExe(string sid){
        RequireProtected(new DirectoryInfo(ProgramFiles));
        string folder=Folder(sid);
        RequireProtected(new DirectoryInfo(folder));
        var file=new FileInfo(Path.Combine(folder,FileName));
        RequireProtected(file);
        return file.FullName;
    }
}
}
