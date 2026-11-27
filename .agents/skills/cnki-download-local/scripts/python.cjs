'use strict';
const path=require('node:path');
const {execFile}=require('node:child_process');
const {promisify}=require('node:util');
const run=promisify(execFile);
const exec=(p,args,timeout=10000)=>run(p.bin,[...p.prefix,...args],{timeout,maxBuffer:1024*1024,windowsHide:true,encoding:'utf8'});
const envPython=(state)=>({bin:process.platform==='win32' ? path.join(state,'pdf-env','Scripts','python.exe') : path.join(state,'pdf-env','bin','python'),prefix:[]});
const checkVersion='import sys; assert sys.version_info >= (3, 9); print(sys.version.split()[0])';
const checkPDF='import pypdf; print(pypdf.__version__)';
async function python(state, needsPDF=false, baseOnly=false) {
  const fallback=process.env.CNKI_PYTHON ? [{bin:process.env.CNKI_PYTHON,prefix:[]}] :
    [...(process.platform==='win32' ? [{bin:'py',prefix:['-3']}] : []),{bin:'python3',prefix:[]},{bin:'python',prefix:[]}];
  const candidates=[...(baseOnly?[]:[envPython(state)]),...fallback];
  for(const candidate of candidates) {
    try {
      const version=(await exec(candidate,['-c',checkVersion],5000)).stdout.trim();
      let pdf;
      try {pdf=(await exec(candidate,['-c',checkPDF],5000)).stdout.trim();} catch {}
      if(!needsPDF || pdf)return {...candidate,version,pypdf:pdf||null};
    } catch {}
  }
  return null;
}
async function setup(state) {
  const base=await python(state,false,true);
  if(!base)throw new Error('未找到 Python 3.9+；请安装后重新运行 setup-pdf。');
  const target=envPython(state);
  try { await exec(target,['-c',checkVersion]); }
  catch { await exec(base,['-m','venv',path.join(state,'pdf-env')],120000); }
  try { await exec(target,['-m','pip','install','--disable-pip-version-check','--only-binary=:all:','-r',path.join(__dirname,'requirements.txt')],180000); }
  catch(e){throw new Error('PDF 依赖安装失败：'+(e.stderr?.trim()||e.message));}
  const version=(await exec(target,['-c',checkPDF])).stdout.trim();
  return {status:'ready',pypdf:version};
}
function converter(p) {
  return async (raw,pdf)=>{
    const {stdout}=await exec(p,[path.join(__dirname,'convert.py'),raw,pdf],120000);
    return JSON.parse(stdout);
  };
}
module.exports={python,setup,converter};
