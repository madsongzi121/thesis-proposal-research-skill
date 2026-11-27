'use strict';
const fs = require('node:fs/promises');
const path = require('node:path');
const os = require('node:os');
const {spawn} = require('node:child_process');
const {setTimeout: sleep} = require('node:timers/promises');
const {recordId} = require('./catalog.cjs');
const searchEndpoint = 'https://kns.cnki.net/kns8s/defaultresult/index?crossids=YSTT4HG0,LSTPFY1C,JUP3MUPD,MPMFIG1A,WQ0UVIAA,BLZOG7CK,PWFIRAGL,EMRPGLPA,NLBO1Z6R,NN3FJMUV&korder=SU&kw=';
function chromeCandidates(platform = process.platform, env = process.env) {
  if (platform === 'win32') {
    const roots = [...new Set([env.LOCALAPPDATA, env.ProgramFiles, env['ProgramFiles(x86)'], env.ProgramW6432].filter(Boolean))];
    return roots.map(dir => path.win32.join(dir, 'Google', 'Chrome', 'Application', 'chrome.exe'));
  }
  if (platform === 'darwin') return ['/Applications', path.join(os.homedir(),'Applications')]
    .map(dir => path.join(dir,'Google Chrome.app','Contents','MacOS','Google Chrome'));
  return ['/usr/bin/google-chrome', '/usr/bin/google-chrome-stable', '/usr/bin/chromium'];
}
async function findChrome(override) {
  for (const candidate of override ? [path.resolve(override)] : chromeCandidates()) {
    try {
      if ((await fs.stat(candidate)).isFile()) return candidate;
    } catch {}
  }
  return null;
}
function localState() {
  const home = os.homedir();
  const base = process.platform === 'win32' ? (process.env.LOCALAPPDATA || path.join(home,'AppData','Local')) :
    process.platform === 'darwin' ? path.join(home,'Library','Application Support') : path.join(home,'.local','state');
  return path.join(base,'CNKI-Local');
}
async function json(url, method = 'GET') {
  const response = await fetch(url,{method, signal:AbortSignal.timeout(3000), redirect:'error'});
  if (!response.ok) throw new Error('Chrome 调试接口 HTTP '+response.status);
  return response.json();
}
async function activeChrome(profile) {
  try {
    const [p, id] = (await fs.readFile(path.join(profile,'DevToolsActivePort'),'utf8')).trim().split(/\r?\n/u);
    if (!/^\d{1,5}$/u.test(p) || +p < 1 || +p > 65535 || !/^\/devtools\/browser\/[\w-]+$/u.test(id)) return null;
    const http = 'http://127.0.0.1:'+p;
    const info = await json(http+'/json/version');
    const ws = 'ws://127.0.0.1:'+p+id;
    if (info.webSocketDebuggerUrl !== ws) return null;
    return {http,ws};
  } catch { return null; }
}
async function launch(chrome, profile, extra = []) {
  const current = await activeChrome(profile);
  if (current) return current;
  await fs.mkdir(profile,{recursive:true});
  await fs.unlink(path.join(profile,'DevToolsActivePort')).catch(()=>{});
  let failure;
  const child = spawn(chrome,['--user-data-dir='+profile,'--remote-debugging-address=127.0.0.1',
    '--remote-debugging-port=0','--no-first-run','--no-default-browser-check', ...extra, 'about:blank'],
    {stdio:'ignore',detached:true,windowsHide:false});
  child.on('error',e=>{ failure=e; });
  child.unref();
  const until = Date.now()+18000;
  do {
    if (failure) throw new Error('Chrome 无法启动：'+failure.message);
    const info = await activeChrome(profile);
    if (info) return info;
    await sleep(250);
  } while (Date.now()<until);
  throw new Error('未能连接本 Skill 的 Chrome。请关闭它的专用浏览器窗口后重试。');
}
class CDP {
  constructor(ws, port) {
    const u = new URL(ws);
    if (u.protocol !== 'ws:' || u.hostname !== '127.0.0.1' || u.port !== String(port) || !/^\/devtools\/(?:browser|page)\/[\w-]+$/u.test(u.pathname) || u.search || u.hash || u.username || u.password) {
      throw new Error('拒绝连接不属于本地 Chrome 的调试地址。');
    }
    this.ws = ws;
    this.id = 0;
    this.pending = new Map();
    this.events = new Map();
  }
  async open() {
    this.socket = new WebSocket(this.ws);
    await new Promise((resolve,reject)=>{
      const t = setTimeout(()=>{this.close();reject(new Error('Chrome 调试连接超时。'));},5000);
      this.socket.addEventListener('open',()=>{clearTimeout(t);resolve();},{once:true});
      this.socket.addEventListener('error',()=>{clearTimeout(t);reject(new Error('Chrome 调试连接失败。'));},{once:true});
    });
    this.socket.addEventListener('close',()=>{
      for (const p of this.pending.values()) {clearTimeout(p.t);p.reject(new Error('Chrome 连接已关闭。'));}
      this.pending.clear();
    });
    this.socket.addEventListener('message',({data})=>{
      let msg;
      try { msg=JSON.parse(data); } catch { return; }
      if (msg.id) {
        const p=this.pending.get(msg.id);
        if (!p) return;
        this.pending.delete(msg.id);
        clearTimeout(p.t);
        if (msg.error) p.reject(new Error(msg.error.message)); else p.resolve(msg.result);
      } else {
        for (const cb of this.events.get(msg.method) || []) cb(msg.params || {});
      }
    });
    return this;
  }
  send(method, params = {}) {
    const id=++this.id;
    return new Promise((resolve,reject)=>{
      const t=setTimeout(()=>{this.pending.delete(id);reject(new Error(`Chrome 命令超时：${method}`));},12000);
      this.pending.set(id,{t,resolve,reject});
      try {this.socket.send(JSON.stringify({id,method,params}));} catch (e) {clearTimeout(t);this.pending.delete(id);reject(e);}
    });
  }
  on(method, cb) {
    if (!this.events.has(method)) this.events.set(method,new Set());
    this.events.get(method).add(cb);
    return ()=>this.events.get(method)?.delete(cb);
  }
  close() { if (this.socket?.readyState < 2) this.socket.close(); }
}
function isCnki(url) {
  try { const u=new URL(url); return u.protocol==='https:' && !u.port && !u.username && !u.password && /^(?:[a-z0-9-]+\.)*cnki\.(?:net|com\.cn)$/iu.test(u.hostname); }
  catch { return false; }
}
function classify(url, text, count) {
  if (!isCnki(url)) return 'unknown_page';
  if (/\/(?:verify|captcha)(?:\/|[.?]|$)|captcha_required/iu.test(url) || /拖动.{0,20}(?:拼图|滑块)|请完成.{0,12}(?:安全验证|人机验证)|访问异常/u.test(text)) return 'captcha_required';
  if (count) return 'results';
  if (/暂无.{0,6}(?:下载|访问)权限|无权访问|无下载权限|机构未订购|不在.{0,12}订购范围|购买该文献|付费下载|请先购买/u.test(text)) return 'access_denied';
  if (/^https:\/\/(?:login|passport)\./iu.test(url) || /\/(?:login|signin)(?:\/|[.?]|$)/iu.test(url) || /请先登录|登录后.{0,10}(?:下载|访问)/u.test(text)) return 'login_required';
  if (/抱歉.{0,4}暂无数据|暂无数据|未找到相关结果|没有找到相关结果|没有检索到|检索结果为\s*0|共找到\s*0/u.test(text)) return 'no_results';
  return 'unknown_page';
}
// These routines execute inside the controlled tab. No tokens, cookies or page HTML are persisted.
function readDom(wanted, expected) {
  const onKnS = location.protocol==='https:' && location.hostname==='kns.cnki.net';
  if (wanted && !onKnS) return {status:'unexpected_origin'};
  const visible = el => el && !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  const records = (onKnS ? [...document.querySelectorAll('table tr')] : []).flatMap(tr=>{
    const carrier=tr.querySelector('[data-dbname][data-filename]');
    const checkbox=tr.querySelector('input[name="CookieName"]');
    const nameCell=tr.querySelector('td.name, td.title');
    if (!carrier && !checkbox && !nameCell) return [];
    const anchors=[...(nameCell || tr.cells[1] || tr).querySelectorAll('a')];
    const link=anchors.find(a=>/\/kcms2?\/(?:article\/abstract|detail)(?:[/?#]|$)/iu.test(a.href)) ||
      (carrier || checkbox ? anchors.find(a=>a.matches('.fz14') && /^https:\/\//iu.test(a.href)) : null);
    if (!link || !link.textContent.trim()) return [];
    let db=carrier?.getAttribute('data-dbname') || '';
    let file=carrier?.getAttribute('data-filename') || '';
    if (!db || !file) {
      try {
        const params=new URL(link.href).searchParams;
        db ||= params.get('dbcode') || params.get('dbname') || '';
        file ||= params.get('filename') || '';
      } catch {}
    }
    return [{tr,link,db,file}];
  });
  if (wanted) {
    const found=records.filter(r=>r.db.toUpperCase()+':'+r.file.toUpperCase()===wanted);
    if (found.length!==1) return {status:'id_not_unique'};
    const a=[...found[0].tr.querySelectorAll('a')].find(x=>x.textContent.trim()==='下载' || x.title.trim()==='下载' || x.classList.contains('icon-download'));
    if (!a || !visible(a)) return {status:'no_download_link'};
    const url=a.href;
    if (!expected) return {status:'ready',url};
    if (url!==expected) return {status:'download_link_changed'};
    const old=a.getAttribute('target');
    try { a.target='_self'; a.click(); }
    finally { if(old===null)a.removeAttribute('target');else a.setAttribute('target',old); }
    return {status:'clicked'};
  }
  const next=document.querySelector('#PageNext, .pages a.next');
  const rows=records.map(({tr,link,db,file})=>{
    const value=(selector,index)=>(tr.querySelector(selector) || tr.cells[index])?.textContent.trim() || '';
    return {title:link.textContent.trim(), author:value('td.author',2), source:value('td.source',3),
      date:value('td.date',4), type:value('td.data',5), database:db, filename:file, detailUrl:link.href};
  });
  const captchaRoots=[...document.querySelectorAll('#tcaptcha_transform_dy, iframe[src*="captcha"], .verify-bar, .slider-verify')];
  const active=node=>{
    if(!visible(node))return false;
    const r=node.getBoundingClientRect();
    if(r.bottom<=0 || r.right<=0 || r.top>=innerHeight || r.left>=innerWidth)return false;
    for(let e=node;e;e=e.parentElement){
      const style=getComputedStyle(e);
      if(style.display==='none' || style.visibility!=='visible' || Number(style.opacity)===0)return false;
    }
    return true;
  };
  const captcha=captchaRoots.some(active);
  let text=document.body?.innerText || '';
  for(const hidden of captchaRoots.filter(node=>!active(node))){
    if(hidden.innerText)text=text.replace(hidden.innerText,'');
  }
  for(const {tr} of records){
    const rowText=tr.innerText;
    if(rowText)text=text.replace(rowText,'');
  }
  return {url:location.href, timeOrigin:performance.timeOrigin, text:text.slice(0,6500), captcha,
    rows, next:!!(visible(next) && !next.matches('.disabled,[disabled],[aria-disabled="true"]')),
    page:document.querySelector('#pageNumber .cur, .pages .cur, .pages [aria-current="page"]')?.textContent.trim() || ''};
}
async function evaluate(cdp, expression, gesture=false) {
  const r=await cdp.send('Runtime.evaluate',{expression,returnByValue:true,userGesture:gesture});
  if (r.exceptionDetails) throw new Error('知网页面无法读取；可能发生了跳转或页面结构变更。');
  return r.result?.value;
}
async function waitForPage(page, previous=null, previousNavigation=null, timeout=12500) {
  const until=Date.now()+timeout;
  let last;
  do {
    try {
      const p=await evaluate(page,`(${readDom.toString()})()`);
      const detected=p.captcha ? 'captcha_required' : classify(p.url,p.text,p.rows.length);
      const status=p.timeOrigin===previousNavigation ? 'unknown_page' : detected;
      const fingerprint=JSON.stringify(p.rows.map(row=>[row.database,row.filename,row.title]));
      last={...p,status,fingerprint};
      if (status!=='unknown_page' && (previous===null || fingerprint!==previous || status!=='results')) return last;
    } catch (e) {
      if (!/跳转|context|navigation|target/i.test(e.message)) throw e;
    }
    await sleep(350);
  } while (Date.now()<until);
  return {...last,status:previous!==null && last?.fingerprint===previous ? 'page_unchanged' : 'unknown_page'};
}
function href(url) {
  if(!isCnki(url)) return null;
  const u=new URL(url);
  u.hash='';
  return u.href;
}
function trackDownloadChain(cdp,frame,start){
  const initial=href(start);
  const allowed=new Set(initial ? [initial] : []);
  const requests=new Map();
  const off=cdp.on('Network.requestWillBeSent',p=>{
    if(p.frameId!==frame)return;
    const url=href(p.request?.url);
    if(!p.redirectResponse && url && url===initial)requests.set(p.requestId,url);
    else if(url && p.redirectResponse && requests.get(p.requestId)===href(p.redirectResponse.url)){
      requests.set(p.requestId,url);
      allowed.add(url);
    } else requests.delete(p.requestId);
  });
  return {allows:url=>allowed.has(href(url)),close:off};
}
function waitDownload(cdp, frame, timeout, acceptUrl) {
  const candidates=new Map();
  let finish, closed=false;
  const promise=new Promise(resolve=>{finish=resolve;});
  const done=value=>{
    if(closed)return;
    closed=true;
    clearTimeout(timer);
    clearInterval(interval);
    offA(); offB();
    finish(value);
  };
  const check=()=>{
    for(const [guid, info] of candidates){
      if(info.completed && acceptUrl(info.url))return done({guid,suggestedFilename:info.suggestedFilename});
    }
  };
  const timer=setTimeout(()=>done(null),timeout);
  const interval=setInterval(check,75);
  const offA=cdp.on('Browser.downloadWillBegin',p=>{
    if(p.frameId===frame && isCnki(p.url) && /^[\w-]{1,100}$/u.test(p.guid || '') && candidates.size<64)
      candidates.set(p.guid,{url:p.url,suggestedFilename:p.suggestedFilename});
  });
  const offB=cdp.on('Browser.downloadProgress',p=>{
    const info=candidates.get(p.guid);
    if(!info)return;
    if(p.state==='canceled')candidates.delete(p.guid);
    if(p.state==='completed'){info.completed=true;check();}
  });
  return {promise,cancel(){done(null);}};
}
class CNKIBrowser {
  constructor(info) {this.info=info;this.port=new URL(info.http).port;}
  async start() {
    this.browser=await new CDP(this.info.ws,this.port).open();
    try {
      const page=await json(this.info.http+'/json/new?about:blank','PUT');
      this.target=page.id;
      this.page=await new CDP(page.webSocketDebuggerUrl,this.port).open();
      await this.page.send('Page.enable');
      return this;
    } catch (e) { await this.close(); throw e; }
  }
  async resumeVerified(term) {
    const pages=await json(this.info.http+'/json/list');
    for(const tab of pages){
      if(tab.type!=='page' || tab.id===this.target)continue;
      let u;
      try {u=new URL(tab.url);} catch {continue;}
      if(u.origin!=='https://kns.cnki.net' || u.pathname!=='/kns8s/defaultresult/index' || u.searchParams.get('kw')!==term)continue;
      let client;
      try {
        client=await new CDP(tab.webSocketDebuggerUrl,this.port).open();
        const state=await waitForPage(client,null,null,1000);
        if(state.status!=='results' || state.page!=='1')continue;
        await client.send('Page.enable');
        await json(this.info.http+'/json/close/'+encodeURIComponent(this.target)).catch(()=>{});
        this.page.close();
        this.target=tab.id;
        this.page=client;
        client=null;
        return state;
      } catch {} finally {client?.close();}
    }
    return null;
  }
  async search(term, options={}) {
    if(options.resume){
      const verified=await this.resumeVerified(term);
      if(verified)return verified;
    }
    const prior=await evaluate(this.page,'performance.timeOrigin').catch(()=>null);
    try{
      const result=await this.page.send('Page.navigate',{url:searchEndpoint+encodeURIComponent(term)});
      if(result.errorText)return {status:'network_error'};
    }catch(e){
      if(!e.message.includes('Chrome 命令超时：Page.navigate'))throw e;
    }
    return waitForPage(this.page,null,prior);
  }
  async next(old) {
    const clicked=await evaluate(this.page,`(() => {
      if (location.protocol !== 'https:' || location.hostname !== 'kns.cnki.net') return false;
      const a=document.querySelector('#PageNext, .pages a.next');
      if (!a || a.matches('.disabled,[disabled],[aria-disabled="true"]')) return false;
      a.click(); return true;
    })()`,true);
    return clicked ? waitForPage(this.page,old.fingerprint) : {status:'no_next_page'};
  }
  async locate(record) {
    const visited=new Set();
    for (const loc of (record.locations || []).slice(0,5)) {
      if (typeof loc.keyword!=='string' || !loc.keyword.trim() || loc.keyword.length>240 || !Number.isInteger(loc.page) || loc.page<1 || loc.page>10 || visited.has(loc.keyword)) continue;
      visited.add(loc.keyword);
      let state=await this.search(loc.keyword);
      for (let page=1; page<=loc.page; page++) {
        if (state.status==='no_results') break;
        if (state.status!=='results') return state.status;
        if (state.rows.filter(row=>recordId(row)===record.id).length===1) return 'located';
        if (page<loc.page && state.next) state=await this.next(state);
        else break;
      }
    }
    return 'record_not_found';
  }
  async download(record, dir) {
    const located=await this.locate(record);
    if (located!=='located') return {status:located};
    const expression=`(${readDom.toString()})`;
    const selection=await evaluate(this.page,`${expression}(${JSON.stringify(record.id)})`);
    if(selection.status!=='ready')return {status:selection.status};
    if(!href(selection.url))return {status:'unverified_download_link'};
    await this.page.send('Network.enable');
    const tree=await this.page.send('Page.getFrameTree');
    const frame=tree.frameTree.frame.id;
    const before=new Set((await json(this.info.http+'/json/list')).map(p=>p.id));
    await this.browser.send('Browser.setDownloadBehavior',{behavior:'allowAndName',downloadPath:dir,eventsEnabled:true});
    const chain=trackDownloadChain(this.page,frame,selection.url);
    const watcher=waitDownload(this.browser,frame,60000,chain.allows);
    try {
      const clicked=await evaluate(this.page,`${expression}(${JSON.stringify(record.id)},${JSON.stringify(selection.url)})`,true);
      if (clicked.status!=='clicked') return {status:clicked.status};
      const ended=await watcher.promise;
      if (ended) return {status:'downloaded', ...ended};
      const pages=await json(this.info.http+'/json/list');
      for (const p of pages.filter(p=>p.id===this.target || !before.has(p.id))) {
        let probe;
        try {
          if (p.id!==this.target) probe=await new CDP(p.webSocketDebuggerUrl,this.port).open();
          const s=await evaluate(probe || this.page,`(${readDom.toString()})()`);
          const status=s.captcha ? 'captcha_required' : classify(s.url,s.text,0);
          if (['captcha_required','access_denied','login_required'].includes(status)) return {status};
        } catch {} finally {probe?.close();}
      }
      return {status:'download_not_confirmed'};
    } finally {
      watcher.cancel();
      chain.close();
      await this.browser.send('Browser.setDownloadBehavior',{behavior:'default'}).catch(()=>{});
    }
  }
  async close(keepTab=false) {
    if (!keepTab && this.target) await json(this.info.http+'/json/close/'+encodeURIComponent(this.target)).catch(()=>{});
    this.page?.close();
    this.browser?.close();
  }
}
module.exports={chromeCandidates,findChrome,localState,launch,CDP,CNKIBrowser,isCnki,classify,waitDownload,trackDownloadChain,readDom,evaluate};
