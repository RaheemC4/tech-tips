
'use strict';
// Fictional device names and events. No captured instance paths, labels or serials.
const make=(id,bus,name,kind,link='',maximum='',state='info',details={},extra={})=>
  ({id,bus,name,kind,link,maximum,state,details,note:'',...extra});
const rows=[
  make('ssd','USB','Portable SSD T7','External drive','480 Mbps','10 Gbps+','slow',
     {'Hub port':'3','Requested power':'500 mA (configuration limit)'},{parent:'hub',mbps:480,
     note:'This device supports a faster link. Try a direct SuperSpeed port and a data cable rated for that speed.'}),
  make('display','Display','Studio display','Monitor','120 Hz','240 Hz','slow',
     {Resolution:'3840 × 2160',Connector:'DisplayPort',Rates:'240, 144, 120, 60'},{note:'A higher rate is available at this resolution. Check Advanced display in Windows.'}),
  make('gpu','PCIe','NVIDIA GeForce RTX 5090','Display','Gen 5 ×16','Gen 5 ×16','full',
     {Driver:'621.47',Location:'PCI bus 1, device 0, function 0'},{parent:'cpu'}),
  make('disk','Storage','Samsung SSD 990 PRO','NVMe','Gen 4 ×4','Gen 4 ×4','full',
     {Capacity:'1,863 GB',Health:'Healthy',Temperature:'37 °C',Wear:'2%'},{parent:'controller'}),
  make('lan','Network','Intel Ethernet Controller','Ethernet','10 Gbps','10 Gbps','full',
     {Duplex:'Full','Errors in / out':'0 / 0'},{mbps:10000}),
  make('ram','Memory','16 GB DDR5 · DIMM A2','Module','6000 MT/s','6000 MT/s','full',
     {Clock:'3000 MHz',Bank:'Channel A'},{parent:'cpu'}),
  make('ram2','Memory','16 GB DDR5 · DIMM B2','Module','6000 MT/s','6000 MT/s','full',
     {Clock:'3000 MHz',Bank:'Channel B'},{parent:'cpu'}),
  make('bt','Bluetooth','Wireless headphones','Headset','','','info',{Battery:'76%'}),
  make('board','Board','Z790 Gaming WiFi','Motherboard'),
  make('cpu','Board','Intel Core i9-14900K','Processor','','','info',{Cores:'24',Threads:'32'},{parent:'board'}),
  make('controller','PCIe','NVMe controller','Storage','Gen 4 ×4','Gen 4 ×4','full',{}, {parent:'cpu'}),
  make('hub','USB','Desktop hub','USB hub','480 Mbps','','info',{}, {parent:'usb'}),
  make('usb','PCIe','USB host controller','Controller','','','info',{}, {parent:'board'}),
  make('usb2','USB','Mechanical keyboard','Keyboard','12 Mbps','','info',{}, {parent:'hub'}),
  make('mouse','HID','Wireless mouse','Mouse'),
  make('camera','USB','Studio webcam','Camera','5 Gbps','5 Gbps','full',{}, {mbps:5000}),
  make('drive','Storage','Portable SSD T7','USB','','','info',{Health:'Healthy'},{eject:true,parent:'ssd'}),
  ...Array.from({length:4},(_,i)=>make('port'+i,'USB','Desktop hub · Port '+(i+4),'Port','','','free',{}, {parent:'hub',note:'Logical port. Two ports can share one socket.'})),
  make('hidden','Windows','System resource','System','','','info',{}, {hidden:true})
];
const event=(event,name,detail,seconds)=>({event,name,detail,time:1798369200-seconds,id:'ssd'});
module.exports={rows,live:true,time:1798369200,ms:184,revision:1,options:{monitor:false,notify:false,mcp:false},warnings:[],
  events:[event('Scan','Manual','17 devices',0),event('New issue','Studio display','A higher refresh rate is available.',3),
    event('Link changed','Portable SSD T7','5 Gbps → 480 Mbps',114),event('Possible dropout','Portable SSD T7','Reconnected within 60 seconds. This may have been intentional.',117),
    event('Connected','Portable SSD T7','5 Gbps',117),event('Disconnected','Portable SSD T7','',126),
    event('Connected','Studio webcam','5 Gbps',155)]
};
