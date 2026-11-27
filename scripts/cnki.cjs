'use strict';
const path=require('node:path');
require(path.join(__dirname,'../.agents/skills/cnki-download-local/scripts/cli.cjs')).main(process.argv.slice(2));
