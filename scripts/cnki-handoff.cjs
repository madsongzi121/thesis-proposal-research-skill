'use strict';
const path=require('node:path');
require(path.join(__dirname,'../.agents/skills/cnki-download-local/scripts/handoff.cjs')).handoff(process.argv.slice(2)).catch(e=>{console.error(e.message);process.exitCode=1;});
