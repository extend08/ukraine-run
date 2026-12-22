// Browser integration for pointer lock, mouse fallback, steering preferences and zoom.
const {chromium}=require('playwright-core'),{pathToFileURL}=require('node:url');
const assert=require('node:assert/strict');
(async()=>{
  const browser=await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']});
  try {
    const page=await browser.newPage({viewport:{width:1440,height:864}});
    const errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    const status=()=>page.evaluate(()=>window.dniproStatus());
    const ready=()=>page.waitForFunction(()=>!!window.dniproStatus);
    const after=fn=>page.waitForFunction(fn,null,{timeout:8000});
    const shot=name=>page.screenshot({path:'build/'+name+'.jpg',quality:92});
    const key=k=>page.keyboard.press(k);
    await page.goto(pathToFileURL('package/Ukraine-Run.html').href);
    await ready();
    const initial=await status();
    assert(Math.abs(initial.camera.eye-initial.yaw)<.0001);
    await page.mouse.move(501,492);await page.mouse.down();
    await page.mouse.move(758,545,{steps:5});await page.mouse.up();
    await after(()=>window.dniproStatus().orbit>.6);
    await page.mouse.wheel(0,200);await after(()=>window.dniproStatus().zoom>1.1);
    await key('x');await after(()=>Math.abs(window.dniproStatus().orbit)<.001);
    await page.mouse.click(690,483);
    await after(()=>!!document.pointerLockElement);
    await page.mouse.move(739,495,{steps:3});
    await after(()=>window.dniproStatus().orbit>.04);
    await key('p');await after(()=>!document.pointerLockElement&&window.dniproStatus().settings);
    await page.locator('#steering').focus();
    await page.keyboard.press('End');
    assert.equal(await page.locator('#steeringVal').innerText(),'160%');
    await page.locator('#auto').uncheck();
    await shot('options');
    await page.locator('#done').click();
    await page.reload();await ready();await key('p');
    assert.equal(await page.locator('#steering').inputValue(),'160');
    assert.equal(await page.locator('#auto').isChecked(),false);
    await page.locator('#defaults').click();await key('Escape');
    await key('c');await key('m');await page.locator('#places button').nth(33).click();
    await page.click('#travel');await after(()=>window.dniproStatus().inspect);
    assert.equal((await status()).mode,1);
    await page.keyboard.down('w');await after(()=>window.dniproStatus().speed>1);
    assert.equal((await status()).mode,1);assert(!(await status()).inspect);
    await page.keyboard.up('w');await key('r');
    const times=await page.evaluate(async()=>{
      const samples=[];
      for(let i=0;i<38;i++)samples.push(await new Promise(resolve=>requestAnimationFrame(resolve)));
      return samples.slice(2).map((t,i)=>t-samples[i+1]).sort((a,b)=>a-b);
    });
    console.log('Idle frame time median (ms)',times[18].toFixed(1),'triangles',initial.camera.triangles);
    assert.deepEqual(errors,[]);console.log('Passed mouse look, cursor capture, X, wheel, settings, persistence and departure in first person.');
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
