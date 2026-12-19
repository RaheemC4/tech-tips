using System;
using System.IO;
using System.Text.RegularExpressions;

namespace TechLounge {
static class RadeonFeed {
    internal const string Prefix="https://www.amd.com/en/support/downloads/drivers.html/graphics/radeon-rx/";
    internal static string Lookup(string card){
        var match=Regex.Match(card??"", @"\A(?:AMD )?Radeon(?:\(TM\)|™)? RX ([5679][0-9]{3})\s*(XTX|XT|GRE)?\z",
                              RegexOptions.IgnoreCase|RegexOptions.CultureInvariant);
        if(!match.Success)return null;
        string model=match.Groups[1].Value,suffix=match.Groups[2].Value.ToLowerInvariant();
        return Prefix+"radeon-rx-"+model[0]+"000-series/amd-radeon-rx-"+model+(suffix==""?"":"-"+suffix)+".html";
    }
    internal static int Number(string version){
        var m=Regex.Match(version??"",@"\A([1-9][0-9])\.([0-9]{1,2})\.([0-9]{1,2})\z");
        if(!m.Success)return 0;
        int month=int.Parse(m.Groups[2].Value);
        return month<1||month>12?0:int.Parse(m.Groups[1].Value)*10000+month*100+int.Parse(m.Groups[3].Value);
    }
    internal static string Format(int version){
        return (version/10000)+"."+(version/100%100)+"."+(version%100);
    }
    internal static string Latest(string url,string html){
        var title=Regex.Match(html,@"<title>([^<]+) Drivers and Downloads\b",RegexOptions.IgnoreCase);
        int start=html.IndexOf("Windows 11 - 64-Bit Edition",StringComparison.OrdinalIgnoreCase);
        int end=start<0?-1:html.IndexOf("Windows 10 - 64-Bit Edition",start,StringComparison.OrdinalIgnoreCase);
        if(!title.Success||Lookup(title.Groups[1].Value)!=url||start<0||end<=start)
            throw new InvalidDataException("No matching Radeon Windows 11 driver page.");
        string section=html.Substring(start,end-start);
        var match=Regex.Match(section,@"<p>\s*Adrenalin\s+([0-9.]+)\s+WHQL\s+\(Recommended\)\s*</p>",RegexOptions.IgnoreCase);
        string version=match.Groups[1].Value;
        if(Number(version)==0||!Regex.IsMatch(section,
            @"href=""https://drivers\.amd\.com/drivers/whql-amd-software-adrenalin-edition-"+Regex.Escape(version)+
            @"-win11(?:-[a-z0-9]+)*\.exe""",RegexOptions.IgnoreCase))
            throw new InvalidDataException("No matching recommended Radeon download.");
        return version;
    }
}
}
