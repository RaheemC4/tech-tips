using System;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using Microsoft.Win32;

namespace TechLoungeSetup {
static class InstallLocation {
    const string AppFolder="TechLoungeTweaks";
    const string Pending=".techlounge-setup";
    public static readonly string Default=Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs",AppFolder);
    public static readonly string Registered=ReadRoot();
    public static string Initial {get{return String.IsNullOrWhiteSpace(Registered)?Default:Registered;}}

    static string ReadRoot(){
        using(var key=Registry.CurrentUser.OpenSubKey(@"Software\TechLoungeTweaks"))
            return key==null?null:key.GetValue("InstallRoot") as string;
    }

    public static bool Same(string a,string b){return String.Equals(a,b,StringComparison.OrdinalIgnoreCase);}
    public static string Under(string parent){
        var path=parent.TrimEnd('\\');
        if(Same(path,Registered)||Same(Path.GetFileName(path),AppFolder))return path;
        return Path.Combine(parent,AppFolder);
    }

    // Shared by the visible setup and /S. Never resolve a relative /D against
    // the launcher's working directory or fall back to a different destination.
    public static string Normalize(string input){
        string path=(input??"").Replace('/','\\').TrimEnd('\\');
        if(!Regex.IsMatch(path,@"^[A-Za-z]:\\.")||path.Contains(@"\\"))
            throw new IOException(@"Choose a folder on this PC, for example D:\Apps\TechLoungeTweaks.");
        if(path.Length>SetupLayout.MaxRoot)
            throw new IOException("Choose a shorter path ("+SetupLayout.MaxRoot+" characters or fewer).");
        foreach(string part in path.Substring(3).Split('\\')){
            if(part.IndexOfAny(Path.GetInvalidFileNameChars())>=0||part.EndsWith(".")||part.EndsWith(" ")||
               Regex.IsMatch(part,@"^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]) *(?:\.|$)",RegexOptions.IgnoreCase))
                throw new IOException("This folder name is not valid in Windows. Choose another folder.");
        }
        path=Path.GetFullPath(path);
        if(!String.IsNullOrEmpty(Registered)&&path.StartsWith(Registered+"\\",StringComparison.OrdinalIgnoreCase))
            throw new IOException("Choose a folder outside your current installation.");
        return path;
    }

    static bool IsInstall(string path){
        return File.Exists(Path.Combine(path,"current.txt"))&&File.Exists(Path.Combine(path,"TechLounge.exe"))
            &&Directory.Exists(Path.Combine(path,"versions"))&&File.Exists(Path.Combine(path,"Uninstall.exe"));
    }

    public static void CheckFolder(string path){
        for(var dir=new DirectoryInfo(path);dir!=null&&dir.Parent!=null;dir=dir.Parent){
            if(File.Exists(dir.FullName))throw new IOException("A file already uses that name. Choose another folder.");
            if(!dir.Exists)continue;
            if((dir.Attributes&FileAttributes.ReparsePoint)!=0)
                throw new IOException("Choose a local folder outside linked or synced folders.");
            if(!Same(dir.FullName,path)&&IsInstall(dir.FullName))
                throw new IOException("Choose a folder outside the existing app.");
        }
        if(!Directory.Exists(path))return;
        var versions=new DirectoryInfo(Path.Combine(path,"versions"));
        if(versions.Exists&&(versions.Attributes&FileAttributes.ReparsePoint)!=0)
            throw new IOException("The app folder contains a link. Choose another location.");
        if(!IsInstall(path)&&!File.Exists(Path.Combine(path,Pending))&&Directory.EnumerateFileSystemEntries(path).Any())
            throw new IOException("This folder contains other files. Choose an empty folder or use Browse.");
    }

    public static void Prepare(string path){
        if(!InstallSpace.Read(path,true).Fits)
            throw new IOException("There isn't enough space here. Choose another drive or free up space.");
        Directory.CreateDirectory(path);
        CheckFolder(path);
        using(File.Create(Path.Combine(path,Guid.NewGuid().ToString("N")+".tmp"),1,FileOptions.DeleteOnClose)){}
        // A cancelled first extraction can be retried without claiming an unrelated folder.
        string marker=Path.Combine(path,Pending);
        if(!IsInstall(path)&&!File.Exists(marker))using(File.Create(marker)){}
    }
    public static void Finish(string path){
        try{File.Delete(Path.Combine(path,Pending));}
        catch(IOException){}catch(UnauthorizedAccessException){}
    }
}
}
