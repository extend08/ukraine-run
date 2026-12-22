import * as T from 'three';

// Break up repeating blocks of tarmac and plaster using a second,
// oblique projection of the CC0 surface at another spatial frequency.
export function streetMaterial(map,key,asphalt){
  const material=new T.MeshLambertMaterial({map});
  const layer=key==='dkroad'?'road':key==='dglane'?'lane':key==='dkgrass'?'grass':
    ['dkpave','dkpath','dkcourt','dkfilth','dkraw','dkbase','dkbroken','dkmason','dkcreamtiles',
     'dkyeltile','dkrosepanel','dkpale','dkstucco','dkbalc','dk45brk','dkwornbase'].includes(key)?'masonry':null;
  if(!layer)return material;
  const shader={
    lane:`
      vec2 xy=cityPoint.xz;
      vec3 chip=texture2D(laneAsphalt,xy*.212).rgb;
      float sand=texture2D(map,mat2(.81,.58,-.58,.81)*xy*.053).g;
      float edge=abs(dot(xy-vec2(1746.88,-564.87),vec2(.27126,.96253))-4.);
      float shoulder=smoothstep(2.77,4.1,edge+(sand-.37)*3.);
      float weather=smoothstep(.305,.449,sand);
      diffuseColor.rgb=(diffuseColor.rgb*.58+chip*1.64+vec3(.061,.072,.085))
         *(.73+.31*weather)*(1.-shoulder*.21);`,
    road:`
      vec2 xy=cityPoint.xz;
      vec3 extra=texture2D(map, mat2(.69,.72,-.72,.69)*xy*.108).rgb;
      vec3 grain=texture2D(map,xy*.042).rgb;
      float drift=smoothstep(.06,.15,grain.g);
      float yard=1.-smoothstep(90.,170.,distance(xy,vec2(1815.,-585.)));
      vec3 dry=mix(diffuseColor.rgb,extra,.27+.33*drift);
      diffuseColor.rgb=(dry*(1.29+.32*drift+.40*yard)+vec3(.025,.024,.024)+yard*.035)
                       *vec3(1.,1.007,1.09);`,
    grass:`
      vec2 xy=cityPoint.xz;
      float patchiness=texture2D(map,mat2(.65,.76,-.76,.65)*xy*.056).g;
      float mass=smoothstep(.12,.29,patchiness)*.64+.36;
      vec3 dry=diffuseColor.rgb;
      diffuseColor.rgb=mix(dry,vec3(dry.g*.70,dry.g*1.06,dry.b*.76),mass)
                       *(.81+patchiness*.84);`,
    masonry:`
      vec2 f=vec2(cityPoint.x*.74+cityPoint.z, cityPoint.y);
      float base=1.-smoothstep(.04,1.35,cityPoint.y);
      float damp=texture2D(map,vec2(f.x*.44,f.y*.035)).r;
      diffuseColor.rgb*=.91+.15*damp-base*(.12+.24*damp);`
  }[layer];
  material.customProgramCacheKey=()=>layer;
  material.onBeforeCompile=sh=>{
    const prefix='varying vec3 cityPoint;\n';
    sh.vertexShader=prefix+sh.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\ncityPoint=(modelMatrix*vec4(position,1.)).xyz;');
    if(layer==='lane')sh.uniforms.laneAsphalt={value:asphalt};
    sh.fragmentShader=prefix+(layer==='lane'?'uniform sampler2D laneAsphalt;\n':'')+
      sh.fragmentShader.replace('#include <map_fragment>','#include <map_fragment>\n'+shader);
  };
  return material;
}
