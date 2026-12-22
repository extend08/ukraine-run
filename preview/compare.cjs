/* Offline visual comparison of captures taken at the exact same points on both builds. */
const fs = require('fs');
const yards=process.argv.includes('--yards');
const views=[
  ['Балкони №36',41],['Під’їзд №36',17],['Торець №36',37],['Двір №43',35],
  ['Під’їзди №43',34],['Вздовж №43',36],['Стадіон',38],['До №38',39],['Контейнери',40]
];
async function compare(){
if(yards){
  // Render the old exported geometry with the same renderer and viewpoints.
  // No camera, weather or field-of-view changes between the two sides.
  const {chromium}=require('playwright-core'),{pathToFileURL}=require('url');
  const assert=require('node:assert/strict');
  const read=p=>fs.readFileSync(p,'utf8');
  const old='build/before-36-43/',file=old+'courtyards.html';
  const source=read('build/world.js'),html=read('package/Ukraine-Run.html');
  const places=JSON.parse(source.trim().slice(12,-1)).places;
  assert(html.includes(source));
  fs.writeFileSync(file,html.replace(source,()=>read(old+'world.js')+'\nWORLD.places='+JSON.stringify(places)+';\n'));
  const browser=await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']});
  try{
    const page=await browser.newPage({viewport:{width:1600,height:900}});
    const url=pathToFileURL(file).href;
    await page.goto(url);await page.waitForFunction(()=>!!window.dniproStatus);await page.keyboard.press('h');
    for(const [,pin] of views){
      await page.goto(url+'#'+pin);
      await page.waitForFunction(id=>window.dniproStatus().inspect&&window.dniproStatus().x===WORLD.places[id-1][0],pin);
      await page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done()))));
      await page.screenshot({path:old+'route-'+pin+'.jpg',quality:91});
    }
  }finally{await browser.close()}
}
const data = (yards?views.map(([name,id])=>[name,'route-'+id]):[
  ['Дунайська, 45','start'],
  ['Нікопольська, 36','landmark1'],
  ['Ринок на БАМі','landmark0'],
  ['Школа №42','landmark4'],
  ['14-поверхівка','landmark6'],
  ['За 45-м','landmark8']
]).map(([name,file])=>[name,...[yards?'before-36-43/':'before-authentic/',''].map(prefix=>
  'data:image/jpeg;base64,'+fs.readFileSync('build/'+prefix+file+'.jpg').toString('base64')
)]);
fs.writeFileSync(yards?'package/Yards.html':'Dnipro-Compare.html',String.raw`
<!DOCTYPE html>
<html lang="uk"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Ukraine Run • Як змінився БАМ</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#0e1821;color:#f5f9fc;font:16px 'Segoe UI',Arial,sans-serif}
main{width:min(95vw,1450px);margin:3vh auto}
header,nav{display:flex;gap:9px;align-items:center;flex-wrap:wrap}
header{justify-content:space-between;margin-bottom:16px}
b{font:italic 900 25px Arial}i{color:#ffb938}
button{cursor:pointer;background:#203041;font-weight:600;border:0;color:#e9f1f8;padding:9px 14px;border-radius:5px}
button[aria-pressed="true"]{background:#ffb938;color:#111b25}button:hover{outline:1px solid #ffc045}
figure{position:relative;margin:0;aspect-ratio:${yards?'16 / 9':'5 / 3'};overflow:hidden;border-radius:6px;background:#273846;--cut:41%}
figure img,figure input{position:absolute;width:100%;height:100%;margin:0;inset:0}
#old{clip-path:inset(0 calc(100% - var(--cut)) 0 0)}
input{opacity:0;cursor:ew-resize;z-index:5}
#bar{position:absolute;left:var(--cut);width:2px;top:0;bottom:0;background:white}
#bar:after{content:'↔';position:absolute;top:50%;transform:translate(-50%,-50%);background:#ffb938;color:#171d24;border-radius:50%;font-size:25px;text-align:center;line-height:42px;width:42px}
footer{display:flex;justify-content:space-between;gap:12px;align-items:center;margin-top:10px;font-weight:600}
footer span{color:#aac0cf;font-size:13px;text-align:center}
</style>
<main><header><b>UKRAINE <i>RUN</i></b><nav></nav></header>
<figure><img id="fresh" alt="Оновлена версія"><img id="old" alt="Перша версія"><div id="bar"></div>
<input type="range" min="0" max="100" value="41" aria-label="Порівняти версії"></figure>
<footer>Було<span>Перетягни повзунок, щоб порівняти ${yards?'моделі з одного ракурсу':'кадри гри'}</span>Стало</footer></main>
<script>
const scenes=${JSON.stringify(data)};
const nav=document.querySelector("nav"),input=document.querySelector("input");
function view(i){
 document.querySelector("#old").src=scenes[i][1];
 document.querySelector("#fresh").src=scenes[i][2];
 [...nav.children].forEach((b,n)=>b.setAttribute("aria-pressed",n===i));
}
scenes.forEach(([name],i)=>{const b=document.createElement('button');b.textContent=name;b.onclick=()=>view(i);nav.append(b)});
input.oninput=()=>document.querySelector("figure").style.setProperty("--cut",input.value+"%");view(0);
</script></html>`);
}
compare().catch(e=>{console.error(e);process.exitCode=1});
