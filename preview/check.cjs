const {chromium}=require('playwright-core'),{pathToFileURL}=require('url'),assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--enable-unsafe-swiftshader']});
 try {
 const page=await browser.newPage({viewport:{width:1440,height:864}});
 let errors=[];
 page.on('pageerror',e=>{console.error(e);errors.push(e.message)});
 page.on('console',m=>{if(m.type()==='error'||m.type()==='warning')console.log(m.type(),m.text().slice(0,430))});
 await page.goto(pathToFileURL('package/Ukraine-Run.html').href);
 await page.waitForFunction(()=>!!window.dniproStatus,null,{timeout:35000});
 const status=()=>page.evaluate(()=>window.dniproStatus());
 const snap=async name=>{await page.waitForTimeout(350);await page.screenshot({path:'build/'+name+'.jpg',quality:92,timeout:45000})};
 const key=code=>page.keyboard.press(code);
 const after=async cond=>page.waitForFunction(cond,null,{timeout:18000});
 await snap('start');console.log('initial fleet size',(await status()).fleet.length);
 if(process.argv.includes('short'))return;
 const focused=process.argv.slice(2).map(Number);
 if(!focused.length){
 await key('g');await after(()=>window.dniproStatus().tour===0);await snap('tour');
 await key('m');await snap('tourmap');await key('Escape');
 await page.keyboard.down('w');await after(()=>window.dniproStatus().tour>0);
 await page.keyboard.up('w');await key('g');await key('r');
 await after(()=>window.dniproStatus().tour<0);
 assert.ok((await status()).fleet.length>=27);
 await key('e');await after(()=>window.dniproStatus().car==='ВАЗ 2105');
 await snap('driving');await page.keyboard.down('w');await after(()=>window.dniproStatus().speed>2);
 await page.keyboard.up('w');await page.keyboard.down('Space');await after(()=>window.dniproStatus().speed<.02);
 await page.keyboard.up('Space');await key('f');await after(()=>!window.dniproStatus().ride);
 await key('f');await after(()=>window.dniproStatus().car==='ВАЗ 2105');await key('r');
 await key('m');await snap('map');await key('Escape');
 await key('j');await after(()=>window.dniproStatus().job===0);
 await key('j');await key('f');await after(()=>!window.dniproStatus().ride);
 await snap('walking');await key('f');assert.ok((await status()).ride);
 await page.keyboard.down('w');await after(()=>window.dniproStatus().speed>3);
 await page.keyboard.down('a');await after(()=>window.dniproStatus().yaw<-.49);await page.keyboard.up('a');
 await page.keyboard.up('w');console.log('moving',(await status()).speed);
 await key('r');await key('c');await snap('first');
 await key('c');await snap('overhead');await key('r');
 }
 const pins=await page.locator('#places button').count();
 for(const id of focused.length?focused:Array.from({length:pins},(_,i)=>i)){
    await key('m');await page.locator('#places button').nth(id).click();await page.click('#travel');
    await after(()=>!window.dniproStatus().map);await snap('landmark'+id);
    const p=await status();assert.equal(p.x,await page.evaluate(i=>WORLD.places[i][0],id));
    console.log('landmark',id,p.x);
    if(id===18){await key('v');await after(()=>window.dniproStatus().rear);await snap('atb-rear');await key('v')}
    if(id===28){
      await key('h');await snap('gateClean');await key('h');
    }
    if(id===19){
      await page.keyboard.down('w');await after(()=>window.dniproStatus().x>1882);
      await page.keyboard.up('w');await key('r');
      console.log('Arch passage clear');
    }
 }
 assert.deepEqual(errors,[]);console.log('Browser smoke test passed.');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
