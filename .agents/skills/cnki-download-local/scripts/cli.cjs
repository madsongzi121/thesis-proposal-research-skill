'use strict';
const fs=require('node:fs/promises');
const path=require('node:path');
const {parseArgs}=require('node:util');
const {findChrome,localState,launch,CNKIBrowser}=require('./browser.cjs');
const {terms,select}=require('./catalog.cjs');
const {python,setup,converter}=require('./python.cjs');
const {search,download,load}=require('./workflow.cjs');
const help=`知网本地检索（CNKI Local）
  node cnki.cjs doctor
  node cnki.cjs search --topic "主题" --out "输出目录" [--keyword "同义或子题"]...
                      [--from YYYY] [--to YYYY] [--pages 1–10] [--limit 1–200]
  node cnki.cjs open
  node cnki.cjs setup-pdf
  node cnki.cjs download --catalog "输出目录/catalog.json" --id "库代码:文献编号"
                        [--id "另一个编号"]... --out "输出目录"
通用选项：--chrome "Chrome 可执行文件"；--state-dir "专用会话目录"。
search 只查题录，默认每词 2 页、每词最多 40 条。download 只处理明确给出的编号。
`;
const options={
  doctor:[],open:[], 'setup-pdf':[],
  search:['topic','keyword','from','to','pages','limit','out'],
  download:['catalog','id','out'],
};
const manual={
  captcha_required:'请在本 Skill 的 Chrome 窗口手动完成验证，再用原命令继续。',
  login_required:'请在本 Skill 的 Chrome 窗口登录或确认机构授权，再用原命令继续。',
  access_denied:'该会话或记录缺少访问权限；请检查授权。程序没有购买或重试。',
  network_error:'Chrome 无法访问知网；请检查网络，再运行原命令。',
  unknown_page:'未识别到结果、无结果或验证提示。请查看专用 Chrome 中的页面；当前题录可能不完整。',
  page_unchanged:'未确认下一页已加载；已保留当前题录，可检查浏览器后重跑。',
  download_not_confirmed:'没有观察到与该条记录匹配的已完成下载；请先查看专用 Chrome，再决定是否重跑。',
};
class BadArgs extends Error {}
function number(v,key,lo,hi,def) {
  if(v===undefined)return def;
  if(!/^\d+$/u.test(v) || +v<lo || +v>hi)throw new BadArgs(`--${key} 必须是 ${lo}–${hi} 的整数。`);
  return +v;
}
function parse(args) {
  const [command,...rest]=args;
  if(!command || command==='--help'||command==='-h'||rest.includes('--help'))return {};
  if(!Object.hasOwn(options,command))throw new BadArgs('未知命令：'+command);
  const supported=[...options[command],'chrome','state-dir'];
  const schema=Object.fromEntries(supported.map(key=>[key,{type:'string',...(['id','keyword'].includes(key)?{multiple:true}:{})}]));
  let v;
  try {v=parseArgs({args:rest,options:schema,strict:true}).values;}catch(e){throw new BadArgs(e.message);}
  const state=path.resolve(v['state-dir']||localState());
  if(command==='search'){
    const topic=v.topic?.trim();
    if(!topic || !v.out?.trim())throw new BadArgs('search 需要 --topic 和 --out。');
    const keywords=terms(topic,v.keyword);
    if(keywords.length>16 || keywords.some(k=>k.length>240))throw new BadArgs('最多 16 个检索词（含主题），每词不超过 240 字符。');
    const from=number(v.from,'from',1000,9999),to=number(v.to,'to',1000,9999);
    if(from&&to&&from>to)throw new BadArgs('起始年份不能晚于结束年份。');
    return {command,state,chrome:v.chrome,topic,keywords:keywords.slice(1),out:path.resolve(v.out),from,to,
      pages:number(v.pages,'pages',1,10,2),limit:number(v.limit,'limit',1,200,40)};
  }
  if(command==='download'){
    if(!v.id?.length || !v.catalog?.trim() || !v.out?.trim())throw new BadArgs('download 需要 --catalog、至少一个 --id，以及 --out。');
    if(v.id.length>50)throw new BadArgs('一次最多显式指定 50 条。');
    return {command,state,chrome:v.chrome,ids:v.id,catalog:path.resolve(v.catalog),out:path.resolve(v.out)};
  }
  return {command,state,chrome:v.chrome};
}
async function lock(dir,filename,task) {
  await fs.mkdir(dir,{recursive:true});
  const file=path.join(dir,filename);
  let handle;
  try {handle=await fs.open(file,'wx');}
  catch(e){
    if(e.code==='EEXIST')throw new Error(`另一个任务正在运行（${file}）。如果上次强制退出，确认没有任务在跑后可移除该锁文件。`);
    throw e;
  }
  // Stop the next task at a boundary, without removing a lock while the current item is writing.
  let interrupted=false;
  const requestStop=()=>{interrupted=true;process.exitCode=130;};
  process.once('SIGINT',requestStop);
  try {
    await handle.writeFile(JSON.stringify({pid:process.pid,startedAt:new Date().toISOString()}));
    return await task(()=>interrupted);
  } finally {
    process.removeListener('SIGINT',requestStop);
    await handle.close();
    await fs.unlink(file).catch(()=>{});
  }
}
const print=o=>console.log(JSON.stringify(o,null,2));
async function main(args) {
  try {
    if(+process.versions.node.split('.')[0]<22)throw new BadArgs('请使用 Node.js 22 或更新版本。');
    const opts=parse(args);
    const {command,state}=opts;
    if(!command){console.log(help);return;}
    if(command==='setup-pdf'){
      const out=await lock(state,'.run.lock',()=>setup(state));print(out);return;
    }
    const chrome=await findChrome(opts.chrome||process.env.CNKI_CHROME);
    if(command==='doctor'){
      const [base, pdf]=await Promise.all([python(state),python(state,true)]);
      print({status:chrome?'ready_for_search':'missing_chrome',platform:process.platform,arch:process.arch,node:process.versions.node,
        chrome,state,python:base?.version||null,pdf:pdfInfo(pdf)});
      if(!chrome)process.exitCode=2;
      return;
    }
    let input, convert;
    if(command==='download'){
      input=await load(opts.catalog);
      if(!input || input.version!==1 || !Array.isArray(input.entries))throw new BadArgs('请提供 search 生成的 catalog.json。');
      select(input.entries,opts.ids);
      const p=await python(state,true);
      if(!p)throw new BadArgs('全文模式需要 Python 与 pypdf，请先运行 node cnki.cjs setup-pdf。');
      convert=converter(p);
    }
    if(!chrome)throw new BadArgs('未找到 Google Chrome，请安装或使用 --chrome 指定其可执行文件。');
    await lock(state,'.run.lock',async stopped=>{
      const info=await launch(chrome,path.join(state,'chrome-profile'));
      const browser=await new CNKIBrowser(info).start();
      let keep=command==='open';
      try {
        if(command==='open'){
          await browser.page.send('Page.navigate',{url:'https://kns.cnki.net/'});
          print({status:'browser_open',message:'请在专用 Chrome 中按需要登录或连接有权限的机构网络。'});
          return;
        }
        const report=await lock(opts.out,'.cnki.lock',stopOut=>{
          opts.stopped=()=>stopped()||stopOut();
          return command==='search'?search(browser,opts):download(browser,input,opts,convert);
        });
        keep=Object.hasOwn(manual,report.status);
        print(command==='search'?{status:report.status,entries:report.entries.length,topic:report.topic,pausedAt:report.pausedAt,
          catalog:path.join(opts.out,'catalog.json'),markdown:path.join(opts.out,'catalog.md'),message:manual[report.status]}:
          {status:report.status,summary:report.summary,report:path.join(opts.out,'download-report.json'),message:manual[report.status]});
        if(report.status!=='complete' && process.exitCode!==130)process.exitCode=3;
      } finally {await browser.close(keep);}
    });
  } catch(e) {
    console.error(e.message);
    if(process.exitCode!==130)process.exitCode=e instanceof BadArgs ? 2 : 1;
  }
}
const pdfInfo=pdf=>pdf ? {status:'ready',pypdf:pdf.pypdf} : {status:'optional_setup_needed',message:'仅下载/转换需要 setup-pdf。'};
module.exports={main,parse};
if(require.main===module)main(process.argv.slice(2));
