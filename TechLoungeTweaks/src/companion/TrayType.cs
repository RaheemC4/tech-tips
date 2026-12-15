using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Text;
using System.Reflection;
using System.Runtime.InteropServices;

namespace TechLounge {
// Manrope captions and Inter headings are private to the process. GDI and GDI+ must see
// the same static faces. Register them once, on first use.
static class TrayType {
    [DllImport("gdi32.dll")] static extern IntPtr AddFontMemResourceEx(IntPtr data,uint size,IntPtr reserved,ref uint count);
    static readonly PrivateFontCollection collection=new PrivateFontCollection();
    static readonly Dictionary<string,FontFamily> families=new Dictionary<string,FontFamily>();
    static readonly Dictionary<string,Font> fonts=new Dictionary<string,Font>();
    static TrayType(){
        foreach(string face in new[]{"Medium","SemiBold","Bold"}){
            using(var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream(face)){
                if(stream==null)continue;
                var bytes=new byte[stream.Length];
                stream.Read(bytes,0,bytes.Length);
                // PrivateFontCollection retains the memory for the lifetime of the family.
                var data=Marshal.AllocHGlobal(bytes.Length);
                Marshal.Copy(bytes,0,data,bytes.Length);
                uint count=0;
                if(AddFontMemResourceEx(data,(uint)bytes.Length,IntPtr.Zero,ref count)==IntPtr.Zero){
                    Marshal.FreeHGlobal(data);continue;
                }
                collection.AddMemoryFont(data,bytes.Length);
            }
        }
        foreach(var family in collection.Families){
            // Some versions of GDI+ append the weight to the text face.
            string key=family.Name.StartsWith("TL Orbit Text",StringComparison.Ordinal)?"TL Orbit Text":family.Name;
            families[key]=family;
        }
    }
    internal static Font At(int size,bool bold,float scale){
        var key=size+":"+bold+":"+scale;
        Font font;
        if(fonts.TryGetValue(key,out font))return font;
        string name="TL Orbit "+(bold?(size>=13?"Bold":"SemiBold"):"Text");
        float px=(size==10?13.5f:size==9?12.5f:size*4f/3)*scale;
        FontFamily family;
        font=families.TryGetValue(name,out family)
            ?new Font(family,px,FontStyle.Regular,GraphicsUnit.Pixel)
            :new Font("Segoe UI",px,bold?FontStyle.Bold:FontStyle.Regular,GraphicsUnit.Pixel);
        fonts.Add(key,font);
        return font;
    }
}

}
