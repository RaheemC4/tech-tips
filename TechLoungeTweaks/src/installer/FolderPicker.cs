using System;
using System.IO;
using System.Runtime.InteropServices;

namespace TechLoungeSetup {
// Use the Explorer folder picker even on the .NET Framework build. The built-in
// FolderBrowser "tree" can't paste addresses or navigate pinned locations.
static class FolderPicker {
    [ComImport, Guid("DC1C5A9C-E88A-4DDE-A5A1-60F82A20AEF7")]
    class FileOpenDialog {}

    [ComImport, Guid("43826D1E-E718-42EE-BC55-A1E261C37BFE"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IShellItem {
        void BindToHandler(IntPtr context,ref Guid handler,ref Guid id,out IntPtr result);
        void GetParent(out IShellItem parent);
        void GetDisplayName(uint type,[MarshalAs(UnmanagedType.LPWStr)]out string path);
    }
    [ComImport, Guid("42F85136-DB7E-439C-85F1-E4075D135FC8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IFileDialog {
        [PreserveSig] int Show(IntPtr parent);
        void SetFileTypes(uint count,IntPtr types);
        void SetFileTypeIndex(uint index);
        void GetFileTypeIndex(out uint index);
        void Advise(IntPtr events,out uint cookie);
        void Unadvise(uint cookie);
        void SetOptions(uint options);
        void GetOptions(out uint options);
        void SetDefaultFolder(IShellItem folder);
        void SetFolder(IShellItem folder);
        void GetFolder(out IShellItem folder);
        void GetCurrentSelection(out IShellItem item);
        void SetFileName([MarshalAs(UnmanagedType.LPWStr)]string name);
        void GetFileName([MarshalAs(UnmanagedType.LPWStr)]out string name);
        void SetTitle([MarshalAs(UnmanagedType.LPWStr)]string title);
        void SetOkButtonLabel([MarshalAs(UnmanagedType.LPWStr)]string text);
        void SetFileNameLabel([MarshalAs(UnmanagedType.LPWStr)]string label);
        void GetResult(out IShellItem item);
    }
    [DllImport("shell32.dll",CharSet=CharSet.Unicode,ExactSpelling=true)]
    static extern int SHCreateItemFromParsingName(string path,IntPtr bind,ref Guid id,out IShellItem folder);

    public static string Choose(IntPtr owner,string current){
        var dialog=(IFileDialog)new FileOpenDialog();
        IShellItem start=null,chosen=null;
        try{
            const uint pickFolders=0x20, forceFileSystem=0x40, noChangeDirectory=8, pathMustExist=0x800;
            uint options;
            dialog.GetOptions(out options);
            dialog.SetOptions(options|pickFolders|forceFileSystem|noChangeDirectory|pathMustExist);
            dialog.SetTitle("Choose where to put the TechLoungeTweaks folder");
            dialog.SetOkButtonLabel("Use this folder");
            string path;
            try{path=InstallLocation.Normalize(current);}
            catch(IOException){path=InstallLocation.Default;}
            var parent=Directory.GetParent(path);
            while(parent!=null&&!parent.Exists)parent=parent.Parent;
            var id=typeof(IShellItem).GUID;
            if(parent!=null&&SHCreateItemFromParsingName(parent.FullName,IntPtr.Zero,ref id,out start)==0)
                dialog.SetFolder(start);
            int result=dialog.Show(owner);
            if(result==unchecked((int)0x800704C7))return null;
            Marshal.ThrowExceptionForHR(result);
            dialog.GetResult(out chosen);
            chosen.GetDisplayName(0x80058000,out path); // SIGDN_FILESYSPATH
            return InstallLocation.Under(path);
        }finally{
            if(chosen!=null)Marshal.ReleaseComObject(chosen);
            if(start!=null)Marshal.ReleaseComObject(start);
            Marshal.ReleaseComObject(dialog);
        }
    }
}
}
