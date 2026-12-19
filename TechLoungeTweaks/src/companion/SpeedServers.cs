using System;
using System.Collections.Generic;
using System.Drawing;
using System.Linq;
using System.Windows.Forms;
using Data=System.Collections.Generic.Dictionary<string,object>;

namespace TechLounge {
sealed partial class Popup {
    Action refreshServers;
    const string ServerSetting="SpeedTestServer";
    Data SelectedServer(){
        if(tray.Preview)return null;
        string raw=Program.Setting(ServerSetting,"");
        if(raw.Length==0||raw.Length>1024)return null;
        try{
            var saved=Program.Json.Deserialize<Data>(raw);
            object id;
            if(saved!=null&&saved.TryGetValue("id",out id)&&id is int&&(int)id>0)return saved;
        }catch(ArgumentException){}
        catch(InvalidOperationException){}
        catch(OverflowException){}
        return null;
    }
    static string ServerTitle(Data selected){
        if(selected==null)return "Speedtest.net · Auto";
        object label;
        if(selected.TryGetValue("label",out label)&&label is string&&!String.IsNullOrWhiteSpace((string)label))
            return (string)label;
        return "Speedtest.net · #"+selected["id"];
    }
    void ChooseServer(Data selected){
        try{
            if(!tray.Preview)Program.Save(ServerSetting,Program.Json.Serialize(selected));
            Open("connection");
        }catch(UnauthorizedAccessException){MessageBox.Show(this,"Couldn’t save this server.","Speed test");}
        catch(System.IO.IOException){MessageBox.Show(this,"Couldn’t save this server.","Speed test");}
    }
    void ServerPicker(){
        var saved=SelectedServer();
        header.Describe("Speed test","Servers","",ServerTitle(saved),"network");
        Label("Search by provider, town or server ID",0,0,BodyWidth,21,9,false,body).ForeColor=muted;
        var field=new Panel{BackColor=Color.FromArgb(37,46,65)};
        field.SetBounds(0,Pixels(24),Pixels(BodyWidth-78),Pixels(33));
        body.Controls.Add(field);
        var input=new TextBox{AccessibleName="Provider, town or server ID",MaxLength=96,BorderStyle=BorderStyle.None,
            Font=FontAt(10,false),BackColor=field.BackColor,ForeColor=ForeColor};
        field.Controls.Add(input);
        input.SetBounds(Pixels(9),(field.Height-input.PreferredHeight)/2,field.Width-Pixels(18),input.PreferredHeight);
        Button("Auto",BodyWidth-72,24,72,33,()=>ChooseServer(new Data()),body,saved==null);
        int index=0,capacity=Math.Max(1,(BodyHeight-101)/35);
        var rows=new List<GlassButton>();
        var status=Label("",0,BodyHeight-32,BodyWidth-118,32,9,false,body);
        status.ForeColor=muted;
        var back=Button("Back",BodyWidth-114,BodyHeight-32,54,32,()=>{index--;refreshServers();},body);
        var next=Button("Next",BodyWidth-56,BodyHeight-32,56,32,()=>{index++;refreshServers();},body);
        Action<string,string,Action,bool> add=(title,id,click,selected)=>{
            var button=Button(title,0,63+35*rows.Count,BodyWidth,31,click,body,selected);
            button.Font=FontAt(9,true);
            button.TrailingText=id;
            button.AccessibleName=title+" "+id+(selected?", selected":"");
            rows.Add(button);
        };
        refreshServers=()=>{
            foreach(var button in rows)button.Dispose();
            rows.Clear();
            Job job;
            tray.Jobs.TryGetValue("speed-servers",out job);
            string query=input.Text.Trim().TrimStart('#');
            string[] words=query.Split(new[]{' '},StringSplitOptions.RemoveEmptyEntries);
            var matches=new List<Data>();
            int number;
            bool offerId=Int32.TryParse(query,out number)&&number>0&&number.ToString()==query;
            bool available=false;
            if(Has(job,"servers"))foreach(var server in Rows(job,"servers")){
                available=true;
                string name=server["label"]+" "+server["id"];
                if(!words.All(word=>name.IndexOf(word,StringComparison.OrdinalIgnoreCase)>=0))continue;
                if((int)server["id"]==number)offerId=false;
                matches.Add(server);
            }
            if(offerId)matches.Add(new Data{{"id",number},{"label",""}});
            index=Math.Max(0,Math.Min(index,(matches.Count-1)/capacity));
            int start=index*capacity,end=Math.Min(matches.Count,start+capacity);
            for(int i=start;i<end;i++){
                var server=matches[i];
                string name=(string)server["label"];
                add(name==""?"Use server ID":name,"#"+server["id"],()=>ChooseServer(server),
                    saved!=null&&saved["id"].Equals(server["id"]));
            }
            back.Visible=next.Visible=matches.Count>capacity;
            back.Enabled=index>0;next.Enabled=end<matches.Count;
            if(job!=null&&job.Running)status.Text="Finding servers…";
            else if(!available){
                if(rows.Count<capacity)add(job==null?"Find nearby servers":"Retry lookup","",()=>tray.Run("speed-servers",null,false),false);
                status.Text=job==null?"Uses Ookla’s client":"List unavailable. Try an ID.";
            }else if(matches.Count==0)status.Text="No match. Try a server ID.";
            else status.Text=matches.Count==1?"1 server":(start+1)+"–"+end+" of "+matches.Count;
        };
        input.TextChanged+=(s,e)=>{index=0;refreshServers();};
        input.KeyDown+=(s,e)=>{
            if(e.KeyCode==Keys.Enter&&rows.Count>0&&(rows.Count==1||rows[0].Text=="Use server ID")){
                e.SuppressKeyPress=true;
                rows[0].PerformClick();
            }
        };
        refreshServers();
        Primary("Use built-in servers",()=>{if(SaveSpeedNetwork(false))Open("connection");});
        openFooter.Primary=false;
    }
}
}
