'use strict';
const fs=require('node:fs/promises');
const {createReadStream}=require('node:fs');
const path=require('node:path');
const {createHash}=require('node:crypto');
const {parseArgs}=require('node:util');
const {select}=require('./catalog.cjs');
const flat=value=>String(value??'').replace(/[\r\n\t\u0000-\u001f]/gu,' ').trim();
async function sha(file){
  const hash=createHash('sha256');
  for await(const chunk of createReadStream(file))hash.update(chunk);
  return hash.digest('hex');
}
async function checkFile(root,relative,expected,folder){
  if(typeof relative!=='string' || !relative.startsWith(folder+'/') || !/^[a-f0-9]{64}$/u.test(expected||''))return null;
  root=await fs.realpath(root);
  const file=path.resolve(root,relative);
  const inside=file=>{const rel=path.relative(root,file);return rel && !rel.startsWith('..'+path.sep) && rel!=='..' && !path.isAbsolute(rel);};
  if(!inside(file))return null;
  try{
    const real=await fs.realpath(file);
    if(!inside(real) || !(await fs.stat(real)).isFile() || await sha(real)!==expected)return null;
    return real;
  }catch{return null;}
}
function ris(entries){
  const lines=[];
  for(const row of entries){
    const item=['TY  - '+(/硕士|博士/u.test(row.type)?'THES':/会议/u.test(row.type)?'CONF':/期刊/u.test(row.type)?'JOUR':'GEN'),
      'TI  - '+flat(row.title)];
    // Split only explicit separators; do not guess where space-separated Chinese names split.
    for(const author of String(row.author||'').split(/[;；\r\n]+/u).map(flat).filter(Boolean))item.push('AU  - '+author);
    if(row.source)item.push('JO  - '+flat(row.source));
    const year=String(row.date||'').match(/^\d{4}/u)?.[0];
    if(year)item.push('PY  - '+year);
    if(row.detailUrl)item.push('UR  - '+flat(row.detailUrl));
    if(row.id)item.push('ID  - '+flat(row.id));
    item.push('N1  - CNKI metadata only; no abstract, native keywords, references or citation counts were collected.');
    item.push('ER  - ','');
    lines.push(...item);
  }
  return lines.join('\n')+'\n';
}
async function handoff(args){
  const {values:v}=parseArgs({args,strict:true,options:{catalog:{type:'string'},out:{type:'string'},
    id:{type:'string',multiple:true},'download-report':{type:'string'},help:{type:'boolean'}}});
  if(v.help){
    console.log('node handoff.cjs --catalog catalog.json --out NEW_DIRECTORY [--id CNKI_ID]... [--download-report download-report.json]');
    return;
  }
  if(!v.catalog || !v.out)throw new Error('需要 --catalog 和尚不存在的 --out 目录。');
  const source=path.resolve(v.catalog),out=path.resolve(v.out);
  const catalog=JSON.parse(await fs.readFile(source,'utf8'));
  if(catalog.version!==1 || !Array.isArray(catalog.entries))throw new Error('需要本配件 search 产生的 catalog.json。');
  const rows=v.id?.length?select(catalog.entries,v.id):catalog.entries;
  if(rows.some(r=>!r || typeof r.title!=='string' || !r.title.trim()))throw new Error('题录存在缺失题名的条目。');
  const selectedIds=rows.filter(r=>r.id).map(r=>r.id);
  if(new Set(selectedIds).size!==selectedIds.length)throw new Error('重复知网编号需先在题录中核查。');
  let report,reportPath;
  if(v['download-report']){
    reportPath=path.resolve(v['download-report']);
    report=JSON.parse(await fs.readFile(reportPath,'utf8'));
    if(!report.items || typeof report.items!=='object' || Array.isArray(report.items))throw new Error('下载报告缺少 items。');
  }
  const entries=[];
  for(const row of rows){
    const item=report?.items[row.id];
    const base=reportPath && path.dirname(reportPath);
    const raw=item && await checkFile(base,item.raw,item.rawSha256,'raw');
    const pdf=item?.status==='ok' && await checkFile(base,item.pdf,item.pdfSha256,'pdf');
    entries.push({...row,core:null,evidence:{
      metadata:true,abstractAvailable:false,nativeKeywordsAvailable:false,referencesAvailable:false,
      downloadStatus:item?.status || 'not_requested',rawVerified:!!raw,rawPath:raw||null,
      fulltextVerified:!!pdf,pdfPath:pdf||null,
      verification:'Download-report SHA-256 and current local file; no semantic source reading performed.'
    }});
  }
  const output={version:1,topic:catalog.topic,searchStatus:catalog.status,query:catalog.query,
    retrievedAt:catalog.updatedAt||null,createdAt:new Date().toISOString(),sourceCatalogSha256:await sha(source),
    entries,missingFields:['abstract','nativeKeywords','doi','references','citedCount','coreDirectoryEvidence'],
    limitations:['仅覆盖检索参数限定的已采集题录，不代表领域全部文献。',
      '命中词是检索过程信息，不是作者关键词；题录不是全文证据。',
      'RIS 为页面字段派生文件，非知网原生导出；年份来自页面日期，网络首发与正刊年份需核对。',
      '核心期刊目录需另行按版本核验，未核验不标为非核心。']};
  // Create an exclusive destination so repeated exports cannot silently overwrite an earlier snapshot.
  await fs.mkdir(path.dirname(out),{recursive:true});
  await fs.mkdir(out);
  await fs.writeFile(path.join(out,'handoff.json'),JSON.stringify(output,null,2)+'\n',{flag:'wx'});
  await fs.writeFile(path.join(out,'literature.json'),JSON.stringify({entries},null,2)+'\n',{flag:'wx'});
  await fs.writeFile(path.join(out,'records.ris'),ris(entries),{flag:'wx'});
  await fs.writeFile(path.join(out,'source-catalog.json'),await fs.readFile(source),{flag:'wx'});
  if(reportPath)await fs.writeFile(path.join(out,'source-download-report.json'),await fs.readFile(reportPath),{flag:'wx'});
  console.log(JSON.stringify({status:'handoff_ready',entries:entries.length,fulltextVerified:entries.filter(r=>r.evidence.fulltextVerified).length,
    rawVerified:entries.filter(r=>r.evidence.rawVerified).length,searchStatus:catalog.status,out},null,2));
}
if(require.main===module)handoff(process.argv.slice(2)).catch(e=>{console.error(e.message);process.exitCode=1;});
module.exports={handoff,ris};
