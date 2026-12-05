/* Open the original teaching interface from the self-contained local release. */
(async function openCourse() {
  const pageKey = document.currentScript.dataset.page;
  const status = document.getElementById('loading');
  const utf8 = new TextDecoder('utf-8', {fatal:true});
  const binary = s => Uint8Array.from(atob(s), c=>c.charCodeAt(0));
  async function unpack(s) {
    const input = new Blob([binary(s)]).stream();
    const output = new globalThis['xz-decompress'].XzReadableStream(input);
    return new Uint8Array(await new Response(output).arrayBuffer());
  }
  function base64(bytes) {
    const parts=[];
    for(let i=0;i<bytes.length;i+=16384) parts.push(String.fromCharCode(...bytes.subarray(i,i+16384)));
    return btoa(parts.join(''));
  }
  function safe(obj) {
    return JSON.stringify(obj).replace(/[<>&\u2028\u2029]/g,c=>'\\u'+c.charCodeAt(0).toString(16).padStart(4,'0'));
  }
  try {
    const [dataBytes, geoBytes, wasm, engineBytes] = await Promise.all([
      unpack(DrawingRelease.data),unpack(DrawingRelease.geometry),unpack(DrawingEngine.wasm),unpack(DrawingEngine.source)
    ]);
    const payload=CatalogCodec.decode(dataBytes), c=payload.catalog;
    const geo=GeometryCodec.open(geoBytes);
    const page=c.pages[pageKey];
    const opts={engineSource:utf8.decode(engineBytes),wasm,rules:payload.rules};
    let solver;
    if(page[0]==='chapter' && !c.chapters[page[2]].cases?.some(row=>row.original)) { solver=null; }
    else if(page[0]==='course' && typeof Worker==='function') {
      // Construct before activating the original course CSP. Dissection runs off the UI thread.
      try { solver=await createLessonWorker({...opts,solverSource:payload.module}); }
      catch (_) { solver=await createLessonRuntime(opts); }
    } else { solver=await createLessonRuntime(opts); }
    const meshes=new Map(), modelCache=new Map(), docCache=new Map();
    function model(id) {
      if (modelCache.has(id)) return modelCache.get(id);
      const m=structuredClone(c.models[id]);
      if (m.positions?.[0]==='@mesh') {
        const key=m.positions[1];
        if (!meshes.has(key)) meshes.set(key,geo.mesh(key));
        Object.assign(m,meshes.get(key));
      }
      if (m.step_attachment?.base64?.[0]==='@step') {
        m.step_attachment.base64=base64(geo.step(m.step_attachment.base64[1]));
      }
      modelCache.set(id,m);
      return m;
    }
    function render(id) {
      if (docCache.has(id)) return docCache.get(id);
      const [t,mid,,rec]=c.lessons[id];
      const m=model(mid);
      let lesson;
      if(rec[0]==='composite') lesson=solver.expandComposite(c.seeds[rec[1]],m,rec[2],rec[3]);
      else if(rec[0]==='classic') lesson=solver.expandClassic(rec[1],m);
      else lesson={...rec[1],model3d:m};
      function finish(data) {
        const html=c.shells[t][0]+safe(data)+c.shells[t][1];
        docCache.set(id,html);
        if(docCache.size>5) docCache.delete(docCache.keys().next().value);
        return html;
      }
      return typeof lesson?.then==='function'?lesson.then(finish):finish(lesson);
    }
    function lazy(obj,key,make) {
      Object.defineProperty(obj,key,{configurable:true,enumerable:true,get(){
        const value=make();
        Object.defineProperty(obj,key,{value,enumerable:true,configurable:true,writable:true});
        return value;
      }});
    }
    function chapter(i) {
      const item=c.chapters[i];
      for(const stage of item.stages||[]) {
        if(stage.mesh?.[0]==='@model') {const id=stage.mesh[1];lazy(stage,'mesh',()=>model(id));}
      }
      return item;
    }
    // The classical page requests only the selected document. An embedded original in
    // a chapter is synchronous because it uses the chapter's local in-process solver.
    globalThis.OfflineDrawing={render,chapter:page[0]==='chapter'?chapter(page[2]):null};
    let html;
    if(page[0]==='lesson') html=await render(page[1]);
    else if(page[0]==='course') {
      html=page[1].replace('async function decodeCaseDocument(item) {',
        'async function decodeCaseDocument(item) { if(item.document.startsWith("@offline("))return OfflineDrawing.render(Number(item.document.slice(9).split(",")[0]));');
    } else {
      html=page[1].replace('const data=JSON.parse(unpack(JSON.parse(el("chapter-data").textContent).payload));',
        'const data=OfflineDrawing.chapter;').replace('f.srcdoc=unpack(r.original);',
        'f.srcdoc=r.original.startsWith("@offline(")?OfflineDrawing.render(Number(r.original.slice(9).split(",")[0])):unpack(r.original);');
    }
    function exportStandalone() {
      const names=['xz.js','catalog.js','geometry.js','engine.js','rule-runtime.js','rule-worker.js','data.js','open-course.js'];
      const inline=names.map(name=>{
        let source;
        if(name==='data.js') source='globalThis.DrawingRelease='+JSON.stringify(DrawingRelease)+';';
        else if(name==='engine.js') source='globalThis.DrawingEngine='+JSON.stringify(DrawingEngine)+';';
        else source=payload.standalone[name];
        const entry=name==='open-course.js'?' data-page="'+pageKey+'"':'';
        return '<script'+entry+'>'+source.replace(/<\/script/gi,'<\\/script')+'<\/script>';
      }).join('');
      const file='<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>机械制图学习助手</title><p id="loading" role="status">正在打开本地课件…</p>'+inline+'</html>';
      const blob=new Blob([file],{type:'text/html;charset=utf-8'});
      if(blob.size>=10000000) throw new Error('单文件课件超过发布预算');
      const url=URL.createObjectURL(blob), link=document.createElement('a');
      link.href=url;link.download=pageKey.split('/').pop();link.click();
      setTimeout(()=>URL.revokeObjectURL(url),10000);
    }
    document.open();
    document.write(html);
    document.close();
    const footer=document.createElement('footer');
    const download=document.createElement('button');
    download.type='button';download.textContent='导出独立 HTML';download.id='export-offline-page';
    download.onclick=exportStandalone;
    footer.append(download);document.body.append(footer);
  } catch(error) {
    if(status) status.textContent='课件无法打开。'+String(error.message||error);
    console.error(error);
  }
})();
