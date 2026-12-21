const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1280,height:720},deviceScaleFactor:+process.argv[3]||1});
await p.goto('file://'+__dirname+'/thumb.html');await p.evaluate(()=>document.fonts.ready);await p.waitForTimeout(300);
await p.locator('#c').screenshot({path:process.argv[2]});await b.close();})();
