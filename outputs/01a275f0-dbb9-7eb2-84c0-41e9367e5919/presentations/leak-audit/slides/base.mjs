import fs from 'node:fs';
const read=n=>JSON.parse(fs.readFileSync(new URL('../'+n+'.json',import.meta.url),'utf8'));
export const notes=read('speech'),data=read('data');
export const dark='#102E34', teal='#056763', paper='#FFFFFF', muted='#425E63',risk='#A43322',mint='#AADDD1';
export const f=(x,n=3)=>Number(x).toFixed(n).replace('.',',');
export function sheet(p,c,n,kicker,title='',invert=false,more=''){
 const s=p.slides.add();s.background.fill=invert?dark:paper;
 const t=(name,value,x,y,w,h,size,opt={})=>c.addText(s,{name,text:value,x,y,w,h,fontSize:size,bold:false,color:invert?paper:dark,typeface:'Segoe UI',valign:'middle',...opt});
 const footer=value=>t('source',value,64,647,1150,53,16,{color:invert?mint:muted});
 t('kicker',kicker,64,32,985,37,20,{color:invert?mint:teal,bold:true});
 t('page',String(n)+' / 9',1103,34,112,34,17,{color:invert?mint:muted,align:'right'});
 if(title)t('claim',title,62,81,1160,76,45,{bold:true});
 const [name,time,label,speech]=notes[n-1];
 s.speakerNotes.textFrame.setText(name+', '+time+'\n\n'+speech+(more?'\n\n'+more:''));
 return {s,t,footer};
}
export function table(s,c,values,widths,y,heights,opt={}){
 const tbl=s.tables.add({rows:values.length,columns:widths.length,values,columnWidths:widths,left:opt.x??64,top:y,width:widths.reduce((a,b)=>a+b),height:heights.reduce((a,b)=>a+b)});
 tbl.styleOptions={firstRow:false,bandRow:false,bandCol:false};
 for(let i=0;i<values.length;i++){
   tbl.rows[i].height=heights[i];
   for(let j=0;j<widths.length;j++){
    const cell=tbl.getCell(i,j),marked=j===opt.col,key=i===opt.row;
    cell.fill=i===0?(marked?risk:dark):marked?'#FCEDE9':key?'#DEF0EB':i%2?'#F0F5F5':'#F8FAFA';
    const line=c.line(paper,2);
    cell.borders={top:line,bottom:line,left:line,right:line};
    cell.margins={left:15,right:15,top:6,bottom:6};
    cell.anchor='center';
    cell.text.typeface='Segoe UI';
    cell.text.fontSize=i===0?(opt.head||20):(opt.body||23);
    cell.text.bold=i===0||j===0||key||marked;
    cell.text.color=i===0?paper:marked?risk:key?teal:dark;
    cell.text.alignment=j==0||j===opt.left?'left':'center';
    cell.text.verticalAlignment='middle';
   }
 }
}
