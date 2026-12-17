const { chromium } = require('playwright');
(async () => { const b = await chromium.launch(); const pg = await b.newPage({viewport:{width:794,height:1123}});
 await pg.goto('file://' + process.argv[2]); await pg.waitForTimeout(800);
 await pg.pdf({path: process.argv[3], format:'A4', printBackground:true, displayHeaderFooter:false, margin:{top:'0',bottom:'0',left:'0',right:'0'}});
 await b.close(); })();
