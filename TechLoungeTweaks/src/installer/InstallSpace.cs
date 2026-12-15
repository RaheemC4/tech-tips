using System;
using System.Globalization;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;

namespace TechLoungeSetup {
// Count the actual files in this build. An update keeps the previous version
// available, so only files replaced at the exact same path get space credit.
sealed class InstallSpace {
    [DllImport("kernel32.dll",CharSet=CharSet.Unicode)]
    static extern bool GetDiskFreeSpace(string root,out uint sectors,out uint bytes,out uint free,out uint total);
    public long Installed,Required,Free;
    public string Drive;
    public bool Temporary;
    public bool Fits {get{return Free>=Required;}}
    public bool Tight {get{return Fits&&Free-Required<(Required+3)/4;}}
    public string Detail {get{return String.Format("{0:N0} bytes installed. {1:N0} bytes needed on {2} during setup. {3:N0} bytes free.",Installed,Required,Drive,Free);}}

    public static string Format(long bytes){
        if(bytes<1048576)return bytes<1024?bytes+" B":String.Format("{0:0.##} KB",bytes/1024d);
        return bytes>=1073741824?String.Format("{0:0.##} GB",bytes/1073741824d):String.Format("{0:0.##} MB",bytes/1048576d);
    }
    static long RoundUp(long size,long cluster){return (size+cluster-1)/cluster*cluster;}
    static long Allocation(DriveInfo drive){
        uint sectors,bytes,free,total;
        if(!drive.IsReady||(drive.DriveType!=DriveType.Fixed&&drive.DriveType!=DriveType.Removable)
           ||!GetDiskFreeSpace(drive.Name,out sectors,out bytes,out free,out total)||sectors==0||bytes==0)
            throw new IOException("Choose a connected local drive.");
        return (long)sectors*bytes;
    }
    public static InstallSpace Read(string path,bool staged){
        var drive=new DriveInfo(Path.GetPathRoot(path));
        long cluster=Allocation(drive);
        InstallLocation.CheckFolder(path);
        var space=new InstallSpace{Drive=drive.Name.Substring(0,2)};
        var assembly=Assembly.GetExecutingAssembly();
        bool existing=Directory.Exists(path);
        long engine;
        using(var reader=new StreamReader(assembly.GetManifestResourceStream("Files"))){
            engine=Int64.Parse(reader.ReadLine(),CultureInfo.InvariantCulture);
            string line;
            while((line=reader.ReadLine())!=null){
                int tab=line.IndexOf('\t');
                long size=Int64.Parse(line.Substring(0,tab),CultureInfo.InvariantCulture);
                space.Installed+=size;
                long needed=RoundUp(size,cluster);
                string name=line.Substring(tab+1);
                // The version pointer is written next to the original and renamed.
                if(existing&&name!="current.txt"){
                    var file=new FileInfo(Path.Combine(path,name));
                    if(file.Exists&&(file.Attributes&(FileAttributes.Compressed|FileAttributes.SparseFile|FileAttributes.ReparsePoint))==0)
                        needed=Math.Max(0,needed-RoundUp(file.Length,cluster));
                }
                space.Required+=needed;
            }
        }
        if(!staged){
            var temp=new DriveInfo(Path.GetPathRoot(Path.GetTempPath()));
            long scratch=RoundUp(engine,Allocation(temp));
            if(InstallLocation.Same(drive.Name,temp.Name))space.Required+=scratch;
            else if(temp.AvailableFreeSpace<scratch){
                space.Drive=temp.Name.Substring(0,2);
                space.Required=scratch;
                space.Free=temp.AvailableFreeSpace;
                space.Temporary=true;
                return space;
            }
        }
        space.Free=drive.AvailableFreeSpace;
        return space;
    }
}
}
