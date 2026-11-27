'use strict';
const fs=require('node:fs/promises');
const {constants,createReadStream}=require('node:fs');
const {randomUUID,createHash}=require('node:crypto');
const path=require('node:path');
const {setTimeout: sleep}=require('node:timers/promises');
const {terms,mergePage,ordered,select,cnkiDetail}=require('./catalog.cjs');
const pauses=new Set(['login_required','captcha_required','network_error','unknown_page','page_unchanged','download_not_confirmed']);
const cell=s=>String(s ?? '').replace(/[\r\n]/gu,' ').replace(/[&<>|\\`*_\[\]]/gu,c=>'&#'+c.codePointAt(0)+';');
const relative=(dir,file)=>path.relative(dir,file).split(path.sep).join('/');
async function renameSafe(src, dest) {
  for (let attempt = 0; attempt < 5; attempt++) {
    try {
      await fs.rename(src, dest);
      return;
    } catch (e) {
      if (process.platform === 'win32' && ['EPERM', 'EACCES', 'EBUSY'].includes(e.code) && attempt < 4) {
        await sleep(60 * (attempt + 1));
        continue;
      }
      throw e;
    }
  }
}
async function write(file,text) {
  const tmp=file+'.'+randomUUID()+'.tmp';
  try { await fs.writeFile(tmp,text,{encoding:'utf8',flag:'wx'}); await renameSafe(tmp,file); }
  finally {await fs.unlink(tmp).catch(()=>{});}
}
function save(file,data){return write(file,JSON.stringify(data,null,2)+'\n');}
async function load(file) {
  try {return JSON.parse(await fs.readFile(file,'utf8'));}
  catch(e) {if(e.code==='ENOENT')return null;throw e;}
}
function markdown(report){
  const out=['# 知网题录：'+cell(report.topic),'',`状态：${report.status} · 题录：${report.entries.length} 条 · 本次设定年份：${report.query.from || '不限'}–${report.query.to || '不限'}`,'',
    '| 文献编号 | 题名 | 作者 | 来源 | 日期 | 命中词 |',
    '| --- | --- | --- | --- | --- | --- |'];
  for(const x of report.entries) {
    const link=cnkiDetail(x.detailUrl);
    const label=link ? `[${cell(x.title)}](<${link.replace(/[<>]/gu,encodeURIComponent)}>)` : cell(x.title);
    out.push(`| ${x.id || '—'} | ${label} | ${cell(x.author)} | ${cell(x.source)} | ${cell(x.date)} | ${cell(x.matchedBy.join('、'))} |`);
  }
  return out.join('\n')+'\n';
}
async function search(browser,opts){
  await fs.mkdir(opts.out,{recursive:true});
  const stateFile=path.join(opts.out,'search-progress.json');
  const query={keywords:terms(opts.topic,opts.keywords),pages:opts.pages,limit:opts.limit,from:opts.from||null,to:opts.to||null};
  const old=await load(stateFile);
  if (old && (old.version!==1 || old.topic!==opts.topic || JSON.stringify(old.query)!==JSON.stringify(query))) throw new Error('该目录已有另一组检索参数。请更换 --out，或用原参数继续。');
  const state=old || {version:1,topic:opts.topic,query,completed:[],entries:[]};
  async function publish(status,keyword=null){
    Object.assign(state,{status,pausedAt:keyword,updatedAt:new Date().toISOString()});
    await save(stateFile,state);
    const report={...state,entries:ordered(state.entries,opts.from,opts.to)};
    await save(path.join(opts.out,'catalog.json'),report);
    await write(path.join(opts.out,'catalog.md'),markdown(report));
    return report;
  }
  const resumeKeyword=old?.pausedAt;
  if (!old) await publish('in_progress');
  for(const keyword of query.keywords){
    if(opts.stopped?.())return publish('interrupted',keyword);
    if(state.completed.includes(keyword))continue;
    let current=await browser.search(keyword,{resume:keyword===resumeKeyword});
    let count=0;
    for(let page=1;page<=opts.pages;page++){
      if(opts.stopped?.())return publish('interrupted',keyword);
      if(['no_results','no_next_page'].includes(current.status))break;
      if(current.status!=='results') return publish(current.status,keyword);
      const rows=current.rows.slice(0,opts.limit-count);
      mergePage(state.entries,rows,keyword,page);
      count+=rows.length;
      await publish('in_progress',keyword);
      if(count>=opts.limit || page===opts.pages || !current.next)break;
      current=await browser.next(current);
    }
    state.completed.push(keyword);
    await publish('in_progress');
  }
  return publish('complete');
}
const name=id=>id.split(':').map(x=>x.slice(0,34)).join('+')+'-'+createHash('sha256').update(id).digest('hex').slice(0,12);
async function sha(file) {
  const h=createHash('sha256');
  for await(const bytes of createReadStream(file)) h.update(bytes);
  return h.digest('hex');
}
function owned(root, file, subdir) {
  if (typeof file!=='string' || !file.startsWith(subdir+'/')) return null;
  const base=path.resolve(root,subdir), target=path.resolve(root,file);
  return path.dirname(target)===base ? target : null;
}
async function isCurrent(file,hash){
  if(!file || !hash)return false;
  try {return (await fs.lstat(file)).isFile() && await sha(file)===hash;} catch {return false;}
}
async function download(browser,catalog,opts,convert){
  const selected=select(catalog.entries,opts.ids);
  const out=opts.out;
  await fs.mkdir(out,{recursive:true});
  const reportFile=path.join(out,'download-report.json');
  const prior=await load(reportFile);
  if(prior && (prior.version!==1 || !prior.items || Array.isArray(prior.items))) throw new Error('无法读取已有下载报告。请使用新目录。');
  const report=prior || {version:1,items:{}};
  async function publish(status){
    report.status=status;
    report.selected=selected.map(r=>r.id);
    report.summary=Object.fromEntries([...new Set(report.selected.map(id=>report.items[id].status))].map(s=>[s,report.selected.filter(id=>report.items[id].status===s).length]));
    report.updatedAt=new Date().toISOString();
    await save(reportFile,report);
    return report;
  }
  for(const r of selected) report.items[r.id] ||= {id:r.id,title:r.title,status:'pending'};
  await publish('in_progress');
  for(const r of selected){
    if(opts.stopped?.())return publish('interrupted');
    const item=report.items[r.id];
    let raw=owned(out,item.raw,'raw');
    const pdf=owned(out,item.pdf,'pdf');
    if(item.status==='ok' && await isCurrent(pdf,item.pdfSha256))continue;
    if(item.status==='unsupported_format' && await isCurrent(raw,item.rawSha256))continue;
    if(!await isCurrent(raw,item.rawSha256)){
      const stage=await fs.mkdtemp(path.join(out,'.incoming-'));
      let attempt;
      try {attempt=await browser.download(r,stage);}
      catch(e){attempt={status:'download_not_confirmed',error:e.message};}
      item.status=attempt.status;
      if(attempt.error)item.error=attempt.error;else delete item.error;
      if(attempt.status!=='downloaded'){
        await fs.rmdir(stage).catch(()=>{item.incoming=relative(out,stage);});
        await publish('in_progress');
        if(pauses.has(item.status))return publish(item.status);
        continue;
      }
      if(!/^[\w-]{1,100}$/u.test(attempt.guid || '')) throw new Error('无效的浏览器下载编号。');
      const source=path.join(stage,attempt.guid);
      const stat=await fs.lstat(source).catch(()=>null);
      if(!stat?.isFile() || !stat.size) {item.status='download_not_confirmed';item.incoming=relative(out,stage);return publish(item.status);}
      const suffix=String(attempt.suggestedFilename).match(/\.(pdf|caj)$/iu)?.[0].toLowerCase() || '.download';
      await fs.mkdir(path.join(out,'raw'),{recursive:true});
      raw=path.join(out,'raw',name(r.id)+'-'+randomUUID().slice(0,8)+suffix);
      await fs.copyFile(source,raw,constants.COPYFILE_EXCL);
      Object.assign(item,{status:'downloaded',raw:relative(out,raw),rawSha256:await sha(raw)});
      await publish('in_progress');
      await fs.unlink(source);
      await fs.rmdir(stage).catch(()=>{});
    }
    const target=path.join(out,'pdf',name(r.id)+'.pdf');
    let result;
    try {result=await convert(raw,target);}
    catch(e){result={status:'conversion_failed',error:e.message};}
    Object.assign(item,result);
    if(result.status==='ok')Object.assign(item,{pdf:relative(out,target),pdfSha256:await sha(target)});
    else {delete item.pdf;delete item.pdfSha256;}
    await publish('in_progress');
  }
  return publish(selected.every(r=>report.items[r.id].status==='ok')?'complete':'completed_with_exceptions');
}
module.exports={search,download,load,save};
