// Start one reusable worker with bytes obtained from a local HTML container or archive.
async function createLessonWorker({engineSource, solverSource, wasm, rules}) {
  const script = `let solver;
  async function localModule(text) {
    const url=URL.createObjectURL(new Blob([text],{type:'text/javascript'}));
    try{return await import(url)} finally{URL.revokeObjectURL(url)}
  }
  onmessage=async ({data})=>{
    const {id}=data;
    try {
      if(id===0){
        const api=await localModule(data.solverSource);
        solver=await api.createLessonRuntime({engineSource:data.engineSource,wasm:data.wasm,rules:data.rules});
        postMessage({id});
      }else{
        const value=solver[data.method](...data.args);
        if(data.restoreModel)delete value.model3d;
        postMessage({id,value});
      }
    } catch(e){postMessage({id,error:e.stack || String(e)})}
  };`;
  const url=URL.createObjectURL(new Blob([script],{type:'text/javascript'}));
  let worker;
  try {worker=new Worker(url)} finally {URL.revokeObjectURL(url)}
  const pending=new Map();
  let next=1;
  let closed=false;
  function dispose(reason=new Error('Solver worker closed')) {
    closed=true;
    worker.terminate();
    for(const promise of pending.values())promise.reject(reason);
    pending.clear();
  }
  worker.onerror=event=>dispose(new Error(event.message || 'Composite worker could not start'));
  worker.onmessage=({data})=>{
    const callback=pending.get(data.id);
    if(!callback)return;
    pending.delete(data.id);
    if(data.error)callback.reject(new Error(data.error));
    else callback.resolve(data.value);
  };
  function send(data){
    if(closed)return Promise.reject(new Error('Solver worker closed'));
    return new Promise((resolve,reject)=>{
      pending.set(data.id,{resolve,reject});
      try {worker.postMessage(data)} catch(error){pending.delete(data.id);reject(error)}
    });
  }
  try {await send({id:0,engineSource,solverSource,wasm,rules})}
  catch(error){dispose(error);throw error}
  async function lesson(method,seed,model,...extra) {
    const result=await send({id:next++,method,restoreModel:true,args:[seed,{bounds:model.bounds},...extra]});
    result.model3d=model;
    return result;
  }
  return {
    expandComposite(seed,model,section,target) {return lesson('expandComposite',seed,model,section,target)},
    expandClassic(seed,model) {return lesson('expandClassic',seed,model)},
    expandChapter(model,geometry,features) {return send({id:next++,method:'expandChapter',args:[model,geometry,features]})},
    primitiveView(model,view) {return send({id:next++,method:'primitiveView',args:[model,view]})},
    dispose() {dispose()}
  };
}
