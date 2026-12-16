// Reproducible procurement screen; no Digital, no physical signoff.
import {readFileSync} from 'node:fs';
function screen(csv,bom){
 const check=(x,m)=>{if(!x)throw Error(m)};
 const rows=csv.trim().split(/\r?\n/).slice(1).map(l=>{const [net,cls,block,ref,pin,fn,type]=l.split(",");return {net,cls,block,ref,pin:+pin,fn,type}});
 const get=(a,r,p)=>a.find(x=>x.ref===r&&x.pin===p)?.net;
 const net=(a,n)=>a.filter(x=>x.net===n);
 const nc=(a,r,p)=>get(a,r,p)?.startsWith("unconnected-");
 const nandPins=[[1,2,3],[4,5,6],[9,10,8],[12,13,11]];
 const branches=[["CLK_31M25",18,["U1.3","U1.11","U2.3","U2.11","U3.3","U3.11"]],["CLK_CAPTURE",16,["U5.3","U5.11","U55.11","U6.3","U6.11","U7.3","U9.11"]],["CLK_SRAM",14,["U45.3","U46.3","U46.11","U47.3","U55.3","U9.3"]]];
 const same=(a,b)=>JSON.stringify([...a].sort())===JSON.stringify([...b].sort());
 function topology(a){
  check(a.length===1418,"terminal count");
  check(new Set(a.map(x=>x.ref+"."+x.pin)).size===a.length,"duplicate terminal");
  for(const [r,offset] of [["U21",0],["U29",4]]){check(get(a,r,7)==="GND"&&get(a,r,14)==="+5V","NAND power");nandPins.forEach(([p,q,y],i)=>check(get(a,r,p)==="ACC"+(offset+i)&&get(a,r,q)==="OPB"+(offset+i)&&get(a,r,y)==="NAND"+(offset+i),"NAND wiring"));}
  const u221=["/Raster VGA/Q0_LINE","+5V","H_LOAD_N","/Raster VGA/Q6_VSYNC","+5V","VGA_VSYNC_N","GND","/Raster VGA/KEY_TERM_N","KEY_RAW7","SYNC_MODE_N","KEY_MUX7","/Raster VGA/KEY_TERM_N","SYNC_TERM_N","+5V"];
  u221.forEach((n,i)=>check(get(a,"U221",i+1)===n,"U221 wiring"));
  for(const p of [1,8,10,11,13,15,17,19])check(get(a,"U58",p)==="GND","buffer ground/enable");
  for(const p of [2,4,6])check(get(a,"U58",p)==="CLK_SOURCE","buffer input");
  for(const p of [3,5,7,9,12])check(nc(a,"U58",p),"unused output");
  check(get(a,"U58",20)==="+5V","buffer power");
  for(const [n,p,ends] of branches){check(get(a,"U58",p)===n,"branch output");check(same(net(a,n).map(x=>x.ref+"."+x.pin),["U58."+p,...ends]),"branch endpoints");check(net(a,n).filter(x=>x.ref!=="U58").every(x=>x.type==="input"),"branch direction");}
  check(nc(a,"X56",1)&&get(a,"X56",7)==="GND"&&get(a,"X56",8)==="XO_OUT"&&get(a,"X56",14)==="+5V","oscillator pinout");
  for(const [r,p,n] of [["R3",1,"XO_OUT"],["R3",2,"XO_DAMPED"],["J8",1,"XO_DAMPED"],["J8",2,"CLK_SOURCE"],["J8",3,"CLK_EXT"],["R5",1,"CLK_SOURCE"],["R5",2,"GND"],["U59",1,"POWER_GOOD_N"],["U55",1,"POWER_GOOD_N"],["U55",13,"POWER_GOOD_N"]])check(get(a,r,p)===n,"source/reset path");
  for(const c of ["C21","C29","C221","C56","C58","C63"])check(get(a,c,1)==="+5V"&&get(a,c,2)==="GND","decoupling "+c);
 }
 topology(rows);
 let negatives=0;for(const [r,p,n] of [["U21",1,"ACC1"],["U221",8,"GND"],["U58",19,"+5V"],["U58",16,"CLK_SRAM"],["U9",3,"CLK_CAPTURE"],["X56",7,"+5V"],["J8",1,"CLK_EXT"],["U55",13,"GND"],["C58",2,"+5V"]]){const a=rows.map(x=>x.ref===r&&x.pin===p?{...x,net:n}:x);let rejected=false;try{topology(a)}catch{rejected=true}check(rejected,"undetected negative");negatives++;}
 let vectors=0;for(let a=0;a<256;a++)for(let b=0;b<256;b++){let out=0;for(let bit=0;bit<8;bit++){const r=bit<4?"U21":"U29", [p,q,y]=nandPins[bit%4];const aa=+get(rows,r,p).slice(3),bb=+get(rows,r,q).slice(3),yy=+get(rows,r,y).slice(4);out|=(1-(((a>>aa)&1)&((b>>bb)&1)))<<yy;}check(out===((~(a&b))&255),"NAND vector");vectors++;}
 let loads=[];for(const cin of [3,5,10])for(const parasitic of [5,10,20]){const c=branches.map(x=>x[2].length*cin+parasitic);loads.push({cin,parasitic,c,cd50:c.every(x=>x<=50),sn150:c.every(x=>x<=150)});}
 let source=[];for(const parasitic of [2,5,10,20,25]){const c=30+parasitic;source.push({parasitic,c,within50:c<=50,edge30:c<=30,start15:c<=15});}
 const pulse=1e9/(20e6*1.00005)*.45;
 const pulseCases=[];for(const loss of [0,2,5,10,21])pulseCases.push({loss,room:pulse-loss-18,wide:pulse-loss-23});
 const outLoads=["NAND0","NAND1","NAND2","NAND3","NAND4","NAND5","NAND6","NAND7","H_LOAD_N","VGA_VSYNC_N","/Raster VGA/KEY_TERM_N","KEY_MUX7"].map(n=>({net:n,inputs:net(rows,n).filter(x=>x.type==="input").length}));
 const lines=bom.trim().split(/\r?\n/).filter(l=>l.startsWith("CI,")).map(l=>l.split(","));
 const installed=lines.reduce((s,l)=>s+Number(l[4]),0),base=lines.reduce((s,l)=>s+Number(l[6]),0);
 const qty=lines.map(l=>({mpn:l[1],installed:+l[4],buy:+l[6]+(l[1]==="CD74HC161E"?1:l[1]==="CD74HCT153E"?3:0)}));
 check(installed===64&&base===91&&qty.reduce((s,x)=>s+x.buy,0)===95&&lines.length===21,"BOM invariant");
 check(loads.filter(x=>x.cd50).length===5&&loads.every(x=>x.sn150),"load discrimination");
 check(source.some(x=>!x.within50)&&pulseCases[0].wide<0&&pulseCases[0].room>0,"negative boundary");
 return {vectors,negatives,installed,base,qty,loads,source,pulse,pulseCases,outLoads,resetProxyMs:150-10};
}
console.log(JSON.stringify(screen(readFileSync('docs/proto64/terminals.csv','utf8'),readFileSync('docs/REV10_BOM_64_SELECTED.csv','utf8')),null,2));
