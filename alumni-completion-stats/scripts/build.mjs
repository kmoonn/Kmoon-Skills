import fs from 'node:fs/promises';
import {createRequire} from 'node:module';
const require=createRequire(import.meta.url);
const [template,dataPath,output]=process.argv.slice(2);
if(!output)throw Error('Usage: build.mjs TEMPLATE DATA_JSON OUTPUT_XLSX');
const pkg=require.resolve('@oai/artifact-tool',{paths:[process.env.ARTIFACT_NODE_MODULES||process.cwd()]});
const {SpreadsheetFile,FileBlob}=await import('file:///'+pkg.replaceAll('\\','/'));
const wb=await SpreadsheetFile.importXlsx(await FileBlob.load(template));
const x=JSON.parse(await fs.readFile(dataPath,'utf8'));
if(!x.detail.length || !x.recommend.length || !x.confirm.length)throw Error('Empty reporting population: create a header-only report following SKILL.md; do not run this template updater.');
const sheets=[wb.worksheets.getItem('校友推荐记录'),wb.worksheets.getItem('用户推荐数量记录'),wb.worksheets.getItem('用户确认疑似校友数量')];
for(const [index,rows,last] of [[0,x.detail,'R'],[1,x.recommend,'H'],[2,x.confirm,'I']]){
 const s=sheets[index],old=s.getUsedRange().values.length,needed=rows.length+1;
 if(needed<old)s.getRange(`A${needed+1}:${last}${old}`).values=Array.from({length:old-needed},()=>Array(rows[0].length).fill(null));
 s.tables.items[0].resize(`A1:${last}${needed}`);
 if(needed>old){
  s.tables.items[0].resize(`A1:${last}${needed}`);
  for(let n=old+1;n<=needed;n++)s.getRange(`A${n}:${last}${n}`).copyFrom(s.getRange(`A${old}:${last}${old}`));
 }
 s.getRange(`A2:${last}${needed}`).values=rows;
}
const [d,a,b]=sheets,dn=x.detail.length+1,un=x.recommend.length+1;
a.getRange('A1:H1').format.font.color='#243746';
a.getRange('A1:H1').format.font.bold=true;
d.getRange(`K2:L${dn}`).setNumberFormat('@');
for(let n=2;n<=un;n++){
 a.getRange(`F${n}`).formulas=[[`=SUM(G${n}:H${n})`]];
 a.getRange(`G${n}:H${n}`).formulas=[['小程序提交','由推荐码提交'].map(label=>`=COUNTIFS('校友推荐记录'!$D$2:$D$${dn},B${n},'校友推荐记录'!$B$2:$B$${dn},"${label}")`)];
 b.getRange(`E${n}`).formulas=[[`=SUM(F${n}:H${n})`]];
}
a.getRange('J1:K8').values=[['统计截至',x.audit.snapshot],['统计起点',x.audit.start_exclusive],['来源','whut_alumni_miniprogram（只读快照）'],['校友明细数（去重后）',null],['已归属推荐数',null],['待归属记录数',null],['合并移除条数',x.audit.removed_ids.length],['数据库原始校友数',x.audit.raw_alumni]];
a.getRange('K4').formulas=[[`=COUNTA('校友推荐记录'!A2:A${dn})`]];
a.getRange('K5').formulas=[[`=SUM(F2:F${un})`]];
a.getRange('K6').formulas=[[`=COUNTIFS('校友推荐记录'!B2:B${dn},"未关联推荐人")`]];
a.getRange('J1:K8').format.font.size=10;a.getRange('J1:J8').format.columnWidth=28;a.getRange('K1:K8').format.columnWidth=47;
b.getRange('K1:L4').values=[['统计截至',x.audit.snapshot],['统计起点',x.audit.start_exclusive],['确认记录总数',null],['排除账号',x.audit.excluded_usernames.join('、')]];
b.getRange('L3').formulas=[[`=SUM(E2:E${un})`]];
b.getRange('K1:L4').format.font.size=10;b.getRange('K1:K4').format.columnWidth=22;b.getRange('L1:L4').format.columnWidth=31;
a.getRange('J9:K10').values=[['排除测试记录数',x.audit.test_ids.length],['排除测试记录ID',x.audit.test_ids.join('、')]];a.getRange('J9:K10').format.font.size=10;
wb.recalculate();await fs.mkdir((await import('node:path')).dirname(output),{recursive:true});
const path=output;
await(await SpreadsheetFile.exportXlsx(wb)).save(path);
const saved=await SpreadsheetFile.importXlsx(await FileBlob.load(path));
console.log((await saved.inspect({kind:'table',range:'用户推荐数量记录!J4:K8',tableMaxRows:5,tableMaxCols:2,maxChars:1600})).ndjson);
console.log((await saved.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#NUM!',options:{useRegex:true,maxResults:10},maxChars:1200})).ndjson);
for(const [i,s] of sheets.entries()){
 const p=await wb.render({sheetName:s.name,range:i===0?'J1:N8':i===1?'A1:H8':'A1:I8',scale:1.5,format:'png'});
 await fs.writeFile(`${output}.preview_${i}.png`,new Uint8Array(await p.arrayBuffer()));
}
const sa=saved.worksheets.getItem(a.name),sd=saved.worksheets.getItem(d.name);
const positive=x.recommend.findIndex(r=>r[6]+r[7]>0);
if(positive>=0){
const testRow=positive+2;
const staff=sa.getRange(`B${testRow}`).values[0][0],before=sa.getRange(`F${testRow}`).values[0][0];
const j=sd.getRange(`A2:R${dn}`).values.findIndex(r=>String(r[3])===String(staff));
sd.getRange(`D${j+2}`).values=[['__verification_only__']];saved.recalculate();
if(sa.getRange(`F${testRow}`).values[0][0]!==before-1)throw Error('Recalculation failed');
console.log('Saved formula recalculation verified; test changes discarded.');
}


