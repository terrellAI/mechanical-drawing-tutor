// Use a library module, Uint8Array WASM and the generated rules.py as offline assets.
async function createCompositeSolver(loadMicroPython, wasm, rules) {
  const binary = new DataView(new ArrayBuffer(8));
  function encode(_key,value) {
    if (typeof value === 'string' && value.startsWith('\0')) return '\0'+value;
    if (typeof value !== 'number' || (Number.isSafeInteger(value) && !Object.is(value,-0))) return value;
    if (!Number.isFinite(value)) throw new TypeError('Finite coordinates required');
    binary.setFloat64(0,value,true);
    return '\0'+Array.from(new Uint8Array(binary.buffer),x=>x.toString(16).padStart(2,'0')).join('');
  }
  function decode(_key,value) {
    if (typeof value !== 'string' || !value.startsWith('\0')) return value;
    if (value.startsWith('\0\0')) return value.slice(1);
    for (let i=0;i<8;i++) binary.setUint8(i,parseInt(value.slice(1+2*i,3+2*i),16));
    return binary.getFloat64(0,true);
  }
  // A Blob/data URL is local and works when the course is opened via file://.
  const ownedUrl = wasm instanceof Uint8Array ? URL.createObjectURL(new Blob([wasm],{type:'application/wasm'})) : null;
  let machine;
  try {
    machine = await loadMicroPython({url:ownedUrl || wasm,heapsize:32<<20,pystack:32000});
  } finally {
    if (ownedUrl) URL.revokeObjectURL(ownedUrl);
  }
  machine.runPython(rules);
  const invoke = machine.globals.get('dispatch');
  function run(name,args) {
    return JSON.parse(invoke(name,JSON.stringify(args,encode)),decode);
  }
  return {
    runClassic(seed,bounds) {return run('generate_classic',[seed,bounds])},
    expandChapter(model,geometry,features) {return run('generate_chapter',[model,geometry,features])},
    primitiveView(model,view) {return run('generate_primitive',[model,view])},
    expand(seed,model,section,target) {
      if (!['iso','front','top','left'].includes(target)) throw new RangeError('Unknown composite projection target');
      // Only the verified bounds enter the solver. Dense mesh and STEP are immutable assets.
      const lesson=run('generate',[seed,model.bounds,section,target]);
      lesson.model3d=model;
      return lesson;
    }
  };
}

// The callback runs the shared, offline projection VM.
const ACTION_FIELDS = ['id','stage','kind','targets','sources','title','description','duration_ms','hold_ms','disclosure'];
function restoreRecords(seed) {
  const [mode,data,opts]=seed;
  const [schemas,rows]=data.scene.elements;
  const elements=rows.map(([index,...values])=>{
    const [layout,style,keys]=schemas[index];
    const dynamic=Object.fromEntries(keys.map((k,i)=>[k,values[i]]));
    return Object.fromEntries(layout.map(k=>[k,Object.hasOwn(style,k)?style[k]:dynamic[k]]));
  });
  data.scene.elements=elements;
  const context=mode==='workflow'?data.projection_contract:opts;
  if(context){
    const paths=mode==='workflow'?Object.fromEntries(context.strokes.map(row=>[row.target,row.source_geometry])):context.source_paths;
    const aliases=mode==='workflow'?{front:'front',top:'top',left:'left'}:Object.fromEntries(Object.entries(context.view_aliases).map(([k,v])=>[v,k]));
    for(const e of elements) if(e.points===0) {
      const view=aliases[e.view], [a,b]=context.origins[view], s=context.scale;
      e.points=paths[e.id].points.map(([x,y,z])=>{
        const [u,v]=view==='front'?[x,z]:view==='top'?[x,y]:[-y,z];
        return [a+u*s,b-v*s];
      });
    }
  }
  if(data.timeline?.actions.length && Array.isArray(data.timeline.actions[0])){
    data.timeline.actions=data.timeline.actions.map(row=>{
      const a=Object.fromEntries(ACTION_FIELDS.map((k,i)=>[k,row[i]]));
      for(const key of ['sources','targets'])a[key]=a[key].map(t=>typeof t==='number'?elements[t].id:t);
      return a;
    });
  }
  if(data.steps===0)data.steps=data.timeline.actions.filter(a=>!a.id.startsWith('constraint-')).map(a=>({
    id:'step-'+a.id,title:a.title,description:a.description,stage:a.stage,disclosure:a.disclosure
  }));
  return seed;
}

function openClassic(input,model,run){
  const seed=input[0]==='v1'?restoreRecords(structuredClone(input[1])):input;
  if(seed[0]==='raw')return {...seed[1],model3d:model};
  const data=run(seed,model.bounds);
  data.model3d=model;
  return data;
}

// The assembler includes solver.mjs and the classic course adapter before this entry point.
// Inputs are asset bytes/strings read from the same offline file as the lessons.
async function createLessonRuntime({engineSource,wasm,rules}) {
  const url=URL.createObjectURL(new Blob([engineSource],{type:'text/javascript'}));
  let engine;
  try {engine=await import(url)} finally {URL.revokeObjectURL(url)}
  const solver=await createCompositeSolver(engine.loadMicroPython,wasm,rules);
  return {
    expandComposite(seed,model,section,target) {return solver.expand(seed,model,section,target)},
    expandClassic(seed,model) {return openClassic(seed,model,(plain,bounds)=>solver.runClassic(plain,bounds))},
    expandChapter(model,geometry,features) {return solver.expandChapter(model,geometry,features)},
    primitiveView(model,view) {return solver.primitiveView(model,view)}
  };
}
