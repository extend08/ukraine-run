const fs=require('fs'),esbuild=require('esbuild');
const read=f=>fs.readFileSync(f,'utf8');
const bundle=esbuild.buildSync({entryPoints:['preview/main.js'],bundle:true,write:false,minify:true,format:'iife',target:'es2022',legalComments:'inline'}).outputFiles[0].text;
const js=read('build/world.js')+'\n'+bundle;
fs.writeFileSync('package/Ukraine-Run.html',read('preview/index.html').replace('/*STYLE*/',()=>read('preview/game.css')).replace('/*GAME*/',()=>js.replaceAll('</script','<\\/script')));
fs.copyFileSync('node_modules/three/LICENSE','package/Three-LICENSE.txt');
