/* Build a browsable set of in-game camera views. All photos come from the current local HTML. */
const fs = require('node:fs');
const {pathToFileURL} = require('node:url');
const assert = require('node:assert/strict');
const {chromium} = require('playwright-core');
const shots = [
  [34,'Дунайська, 43 • під’їзди'], [35,'Двір 43-го'], [36,'Вздовж Дунайської, 43'],
  [37,'Торець Нікопольської, 36'], [38,'Дорога вздовж стадіону'], [39,'Між 36-м і 38-м'],
  [40,'Контейнери біля 38-го'], [41,'Балкони 36-го зі стадіону'], [42,'43-й з боку школи №42'],
  [19,'П’ятачок біля АТБ'], [28,'Проїзд уздовж ринку'], [27,'Поворот біля 39-го'],
  [33,'Відкритий гараж №76'], [22,'Невська в бік школи'], [29,'Задні ворота школи №19'],
  [30,'Корпус уздовж Невської'], [31,'Спортмайданчик з Подільської'],
  [32,'Ріг Подільської та Волзької'], [23,'Школа №19 з Волзької'], [18,'Подвір’я школи'],
  [24,'Храм святої Ольги'], [25,'Стоянка на Волзькій'], [26,'Зупинка на БАМі'],
  [21,'14-поверхівка та 45-й'], [20,'Арка на Дунайській, 45'], [9,'Парапет за будинком'],
  [2,'Нікопольська, 36'], [17,'Під’їзди з боку садка'], [16,'Стадіон 42-ї школи'],
  [6,'Садок «Світлячок»'], [1,'Сонях на ринку'],
];
const source = pathToFileURL('package/Ukraine-Run.html').href;
const picture = pin=>'build/route-'+pin+'.jpg';

async function capture(browser) {
  const page = await browser.newPage({viewport:{width:1600,height:900}});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto(source+'#tour');
  await page.waitForFunction(()=>window.dniproStatus?.().tour===0);
  await page.keyboard.press('h');
  for(const [pin] of shots){
    await page.goto(source+'#'+pin);
    await page.waitForFunction(id=>window.dniproStatus().x===WORLD.places[id-1][0]&&
      window.dniproStatus().tour<0&&document.body.classList.contains('clear'),pin);
    await page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done()))));
    await page.screenshot({path:picture(pin),quality:91});
  }
  await page.close();
  assert.deepEqual(errors,[]);
}

(async()=>{
  const browser=await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']});
  try {
    if(!process.argv.includes('--reuse'))await capture(browser);
    const entries = shots.map(([pin,label])=>[pin,label,'data:image/jpeg;base64,'+fs.readFileSync(picture(pin)).toString('base64')]);
    fs.writeFileSync('package/BAM.html',fs.readFileSync('preview/gallery.html','utf8').replace('/*CAPTURES*/',()=>JSON.stringify(entries)));
    const page=await browser.newPage({viewport:{width:1440,height:900}});
    await page.goto(pathToFileURL('package/BAM.html').href);
    await page.locator('nav button').nth(shots.findIndex(([id])=>id===22)).click();
    await page.keyboard.press('ArrowRight');
    assert.equal(await page.locator('#jump').getAttribute('href'),'Ukraine-Run.html#29');
    await page.evaluate(()=>document.querySelector('#view').decode());
    await page.screenshot({path:'build/gallery.jpg',quality:88});
    await page.setViewportSize({width:390,height:820});
    assert(await page.evaluate(()=>document.body.scrollWidth<=innerWidth));
    await page.locator('#play').click();
    await page.waitForFunction(()=>window.dniproStatus?.().tour===0);
    console.log(shots.length,'game views, thumbnail navigation, keyboard and #tour tested');
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
