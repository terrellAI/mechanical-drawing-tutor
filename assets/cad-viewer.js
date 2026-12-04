/* Offline, dependency-free WebGL BRep display viewer. Exact answers use BRep HLR. */
const CADMath = (() => {
  const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0), cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
  const norm=a=>{const n=Math.hypot(...a);return a.map(x=>x/(n||1));};
  function multiply(a,b){const c=new Array(16).fill(0);for(let j=0;j<4;j++)for(let i=0;i<4;i++)for(let k=0;k<4;k++)c[j*4+i]+=a[k*4+i]*b[j*4+k];return c;}
  function transform(m,p){const q=[...p,1];return [0,1,2,3].map(i=>q.reduce((s,x,j)=>s+m[j*4+i]*x,0));}
  function lookAt(eye,target,up){const z=norm(eye.map((x,i)=>x-target[i])),x=norm(cross(up,z)),y=cross(z,x);return [x[0],y[0],z[0],0,x[1],y[1],z[1],0,x[2],y[2],z[2],0,-dot(x,eye),-dot(y,eye),-dot(z,eye),1];}
  function ortho(l,r,b,t,n,f){return [2/(r-l),0,0,0,0,2/(t-b),0,0,0,0,-2/(f-n),0,-(r+l)/(r-l),-(t+b)/(t-b),-(f+n)/(f-n),1];}
  function perspective(fov,aspect,n,f){const s=1/Math.tan(fov/2);return [s/aspect,0,0,0,0,s,0,0,0,0,-(f+n)/(f-n),-1,0,0,-2*f*n/(f-n),0];}
  const presets={front:[-Math.PI/2,0],rear:[Math.PI/2,0],left:[Math.PI,0],right:[0,0],top:[-Math.PI/2,Math.PI/2],bottom:[-Math.PI/2,-Math.PI/2],iso:[-Math.PI/4,Math.atan(1/Math.sqrt(2))]};
  function matrices(state,bounds,width,height){
    const center=[0,1,2].map(i=>bounds[i]/2+bounds[i+3]/2),radius=Math.hypot(...[0,1,2].map(i=>bounds[i+3]-bounds[i]))/2||1;
    const dir=[Math.cos(state.pitch)*Math.cos(state.yaw),Math.cos(state.pitch)*Math.sin(state.yaw),Math.sin(state.pitch)];
    // Keep the camera frame continuous through either pole. Switching a fixed
    // world-up vector near vertical would cause a sudden roll at arbitrary yaw.
    const right=[-Math.sin(state.yaw),Math.cos(state.yaw),0],vertical=cross(dir,right);
    const target=center.map((x,i)=>x-state.pan[0]*right[i]-state.pan[1]*vertical[i]);
    const aspect=Math.max(.01,width/height),fit=Math.max(1,1/aspect),span=2.5*radius*fit/state.zoom;
    const dist=state.projection==='perspective'?4.2*radius*fit/state.zoom:4.2*radius;
    const eye=target.map((x,i)=>x+dir[i]*dist),view=lookAt(eye,target,vertical);
    const near=Math.max(radius*.002,1e-6),far=Math.max(radius*50,dist+radius*4);
    const projection=state.projection==='perspective'?perspective(Math.PI/5,aspect,near,far):ortho(-span*aspect/2,span*aspect/2,-span/2,span/2,near,far);
    return {view,projection,mvp:multiply(projection,view),radius,span,right,vertical};
  }
  return {dot,cross,norm,multiply,transform,lookAt,ortho,perspective,presets,matrices};
})();
/* A single world-geometry/state contract drives both the exact primitive
 * canvas and the teaching overlay on an unchanged BRep display mesh. */
function createTeachingGeometry(model) {
  const primitives=[...model.points,...model.lines,...model.faces],stages=model.projection_stages??[];
  const historyGuides=new Set([...model.lines,...model.points].filter(p=>
    (p.role==='construction'&&!p.id.startsWith('plane-label-'))||(p.role==='projection'&&'at' in p)));
  let progressByActionId=Object.create(null),highlightIds=new Set(),auxiliary=true;
  const progressOf=primitive=>primitive.action_id===undefined?1:(progressByActionId[primitive.action_id]??0);
  function projectionEvent(){let event=null;(model.projection_events??[]).forEach(e=>{if((progressByActionId[e.action_id]??0)>0)event=e;});return event;}
  function stageIndex(){
    const event=projectionEvent();if(event)return event.stage_index;
    let index=0;stages.forEach((s,i)=>{if(i&&(progressByActionId[s.start_action_id]??0)>0)index=i;});return index;
  }
  const visible=primitive=>{
    if(progressOf(primitive)<=0||(!auxiliary&&primitive.role!=='object'&&!primitive.is_result))return false;
    if(stages.length){
      const index=stageIndex(),active=stages[index].planes;
      const initiallyGiven=!primitive.action_id && (primitive.projection_stage??0)===0
        && (!primitive.plane_name||stages[0].planes.includes(primitive.plane_name));
      if(auxiliary && historyGuides.has(primitive) && (initiallyGiven || (primitive.action_id && progressOf(primitive)===1)))return true;
      if(primitive.plane_name&&!active.includes(primitive.plane_name))return false;
      if(primitive.projection_stage!==undefined&&primitive.projection_stage!==index)return false;
    }
    return true;
  };
  function movedPoint(primitive,point){
    const motion=primitive.motion;if(!motion)return point;
    let t=progressOf(primitive);t=t*t*(3-2*t);
    const angle=motion.start_angle*(1-t),c=Math.cos(angle),s=Math.sin(angle),a=motion.axis,o=motion.origin,d=point.map((v,i)=>v-o[i]);
    const dot=CADMath.dot(d,a),cross=CADMath.cross(a,d);
    return d.map((v,i)=>o[i]+v*c+cross[i]*s+a[i]*dot*(1-c));
  }
  const currentGeometry=primitive=>('at' in primitive?[primitive.at]:primitive.points).map(p=>movedPoint(primitive,p));
  function partialPath(points,progress){
    if(progress>=1)return points;
    let length=0;const lengths=[];
    for(let i=1;i<points.length;i++){const span=Math.hypot(...points[i].map((value,j)=>value-points[i-1][j]));lengths.push(span);length+=span;}
    let remaining=length*progress;const result=[points[0]];
    for(let i=1;i<points.length;i++){
      const span=lengths[i-1];
      if(remaining>=span){result.push(points[i]);remaining-=span;}
      else{const fraction=span?remaining/span:0;result.push(points[i-1].map((value,j)=>value+(points[i][j]-value)*fraction));break;}
    }
    return result;
  }
  function setState(value){
    const progress=value.progressByActionId??{};
    if(!progress||typeof progress!=='object'||Array.isArray(progress)||Object.values(progress).some(p=>!Number.isFinite(p)||p<0||p>1))throw new RangeError('Teaching progress must be between zero and one');
    progressByActionId=Object.assign(Object.create(null),progress);auxiliary=Boolean(value.auxiliary);
    highlightIds=new Set(value.highlightIds??[]);
  }
  function updateCaption(canvas,caption){
    if(!stages.length)return;
    const index=stageIndex(),stage=stages[index],phase=projectionEvent()?.label||(!index?'原投影体系':(progressByActionId[stage.start_action_id]??0)<1?'建立新面':(progressByActionId[stage.end_action_id]??0)>=1?'换面结果':'逐点投射');
    caption.textContent=(index?'第'+index+'次 · ':'')+phase+' · '+stage.planes.join(' / ')+' · 可旋转';
    canvas.dataset.planeChangeStage=stage.id;
  }
  return {primitives,progressOf,visible,movedPoint,currentGeometry,partialPath,setState,updateCaption,
    isHighlighted:id=>highlightIds.has(id),
    getState:()=>({auxiliary,projectionStageIndex:stages.length?stageIndex():null,activeProjectionPlanes:stages.length?[...stages[stageIndex()].planes]:[],
      visiblePrimitiveIds:primitives.filter(visible).map(p=>p.id),primitiveProgress:Object.fromEntries(primitives.map(p=>[p.id,progressOf(p)]))}),
    getPrimitiveGeometry:id=>{const primitive=primitives.find(p=>p.id===id);return primitive?currentGeometry(primitive).map(p=>[...p]):null;}};
}
function createCadViewer(model, refs) {
  if(model.version===2 && model.kind==='primitives')return createPrimitiveCadViewer(model,refs);
  const {host,canvas,tools,expandedBox,viewport,svg,pauseLesson}=refs;
  const byId=id=>document.getElementById(id), clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
  const state={yaw:CADMath.presets.iso[0],pitch:CADMath.presets.iso[1],zoom:1,pan:[0,0],projection:'orthographic',display:'shaded-edges',interaction:'rotate',view:'iso',expanded:false};
  const disableControls=()=>{for(const id of ['cad-preset','cad-projection','cad-display','cad-rotate','cad-pan','cad-fit','cad-reset','cad-expand','cad-minus','cad-plus'])byId(id).disabled=true;};
  const gl=canvas.getContext('webgl',{alpha:true,antialias:true,preserveDrawingBuffer:true});
  if(!gl){disableControls();byId('cad-status').textContent='此浏览器未启用 WebGL；保留右下线框参考，可下载 STEP 在 CAD 中查看。';host.hidden=true;return {available:false,updateLayout(){},getState:()=>({...state,renderer:'unavailable'})};}
  const vertex=`attribute vec3 aPosition;attribute vec3 aNormal;uniform mat4 uView;uniform mat4 uProjection;uniform float uOutline;uniform vec2 uPixel;uniform float uBias;varying vec3 vNormal;varying vec3 vPosition;void main(){vec4 p=uView*vec4(aPosition,1.0);vPosition=p.xyz;vNormal=mat3(uView)*aNormal;gl_Position=uProjection*p;vec2 n=vNormal.xy;float len=length(n);if(len>0.0001)gl_Position.xy+=n/len*uPixel*uOutline*gl_Position.w;gl_Position.z-=uBias*gl_Position.w;}`;
  const fragment=`precision mediump float;varying vec3 vNormal;varying vec3 vPosition;uniform int uKind;void main(){if(uKind==1){gl_FragColor=vec4(0.12,0.15,0.19,1.0);return;}vec3 n=normalize(vNormal);vec3 l=normalize(vec3(-0.45,0.70,1.0));vec3 l2=normalize(vec3(0.7,-0.2,0.6));float d=max(dot(n,l),0.0);float fill=max(dot(n,l2),0.0);vec3 v=normalize(-vPosition);float spec=pow(max(dot(reflect(-l,n),v),0.0),34.0)*0.28;vec3 base=vec3(0.73,0.77,0.82);vec3 col=base*(0.41+0.53*d+0.15*fill)+spec;gl_FragColor=vec4(col,1.0);}`;
  function shader(type,source){const sh=gl.createShader(type);gl.shaderSource(sh,source);gl.compileShader(sh);if(!gl.getShaderParameter(sh,gl.COMPILE_STATUS))throw new Error(gl.getShaderInfoLog(sh));return sh;}
  const program=gl.createProgram();gl.attachShader(program,shader(gl.VERTEX_SHADER,vertex));gl.attachShader(program,shader(gl.FRAGMENT_SHADER,fragment));gl.linkProgram(program);
  if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw new Error(gl.getProgramInfoLog(program));
  gl.useProgram(program);
  const loc={};for(const name of ['uView','uProjection','uOutline','uPixel','uBias','uKind'])loc[name]=gl.getUniformLocation(program,name);
  loc.position=gl.getAttribLocation(program,'aPosition');loc.normal=gl.getAttribLocation(program,'aNormal');
  function buffer(data){const b=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(data),gl.STATIC_DRAW);return b;}
  const positionBuffer=buffer(model.positions),normalBuffer=buffer(model.normals),edgeBuffer=buffer(model.edge_positions);
  const teaching=model.teaching_primitives,teachingState=teaching?createTeachingGeometry(teaching):null;
  const teachingItems=teachingState?.primitives??[],teachingVisible=teachingState?.visible;
  const fitBounds=teaching?model.bounds.map((value,i)=>(i<3?Math.min:Math.max)(value,teaching.bounds[i])):model.bounds;
  const planeLabels=[];
  if(teaching){
    const layer=byId('cad-plane-labels');
    for(const point of teaching.points){
      if(!point.id.startsWith('plane-label-')||!point.label)continue;
      const node=document.createElementNS('http://www.w3.org/2000/svg','text');
      for(const [key,value] of Object.entries({'data-primitive-id':point.id,'font-size':12,'font-weight':600,fill:point.color??'#1678b9',stroke:'#f5f9fd','stroke-width':3,'stroke-linejoin':'round','paint-order':'stroke fill',display:'none'}))node.setAttribute(key,String(value));
      node.textContent=point.label;layer.appendChild(node);planeLabels.push({point,node});
    }
  }
  let overlayProgram=null,overlayLoc=null,overlayBuffer=null;
  if(teaching){
    const overlayVertex=`attribute vec3 aPosition;uniform mat4 uView;uniform mat4 uProjection;uniform float uPointSize;void main(){gl_Position=uProjection*uView*vec4(aPosition,1.0);gl_PointSize=uPointSize;}`;
    const overlayFragment=`precision mediump float;uniform vec4 uColor;uniform float uPointMarker;void main(){if(uPointMarker>0.5&&length(gl_PointCoord-vec2(0.5))>0.5)discard;gl_FragColor=uColor;}`;
    overlayProgram=gl.createProgram();gl.attachShader(overlayProgram,shader(gl.VERTEX_SHADER,overlayVertex));gl.attachShader(overlayProgram,shader(gl.FRAGMENT_SHADER,overlayFragment));gl.linkProgram(overlayProgram);
    if(!gl.getProgramParameter(overlayProgram,gl.LINK_STATUS))throw new Error(gl.getProgramInfoLog(overlayProgram));
    overlayLoc={position:gl.getAttribLocation(overlayProgram,'aPosition')};
    for(const name of ['uView','uProjection','uPointSize','uColor','uPointMarker'])overlayLoc[name]=gl.getUniformLocation(overlayProgram,name);
    overlayBuffer=gl.createBuffer();
  }
  let matrix=null,lastCamera=null,frame=0,gesture=null,contextLost=false;const pointers=new Map();
  function bindPosition(b){gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.enableVertexAttribArray(loc.position);gl.vertexAttribPointer(loc.position,3,gl.FLOAT,false,0,0);}
  // Replace a feature-stage BRep in place. All stages use the original
  // reference bounds so orbit, pan and magnification stay continuous.
  function setStageMesh(next){
    if(teaching || next.version!==1 || next.positions.length!==next.normals.length ||
       next.positions.length%9 || next.edge_positions.length%6)throw new Error('Invalid stage mesh');
    for(const [b,data] of [[positionBuffer,next.positions],[normalBuffer,next.normals],[edgeBuffer,next.edge_positions]]){
      gl.bindBuffer(gl.ARRAY_BUFFER,b);
      gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(data),gl.STATIC_DRAW);
    }
    model=next;
    invalidate();
  }
  function normalsOn(){gl.bindBuffer(gl.ARRAY_BUFFER,normalBuffer);gl.enableVertexAttribArray(loc.normal);gl.vertexAttribPointer(loc.normal,3,gl.FLOAT,false,0,0);}
  function draw(){
    frame=0;if(contextLost)return;const rect=canvas.getBoundingClientRect();if(rect.width<1||rect.height<1)return;
    const ratio=Math.min(window.devicePixelRatio||1,2);canvas.width=Math.max(1,Math.round(rect.width*ratio));canvas.height=Math.max(1,Math.round(rect.height*ratio));
    matrix=CADMath.matrices(state,fitBounds,rect.width,rect.height);
    gl.viewport(0,0,canvas.width,canvas.height);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.useProgram(program);
    gl.uniformMatrix4fv(loc.uView,false,new Float32Array(matrix.view));gl.uniformMatrix4fv(loc.uProjection,false,new Float32Array(matrix.projection));gl.uniform2f(loc.uPixel,2/canvas.width,2/canvas.height);
    gl.enable(gl.DEPTH_TEST);gl.depthFunc(gl.LEQUAL);gl.enable(gl.CULL_FACE);gl.frontFace(gl.CCW);gl.uniform1f(loc.uBias,0);
    bindPosition(positionBuffer);normalsOn();
    if(state.display!=='wireframe'){
      gl.cullFace(gl.FRONT);gl.uniform1i(loc.uKind,1);gl.uniform1f(loc.uOutline,state.display==='shaded-edges'?1.6*ratio:0);gl.drawArrays(gl.TRIANGLES,0,model.positions.length/3);
      gl.cullFace(gl.BACK);gl.uniform1i(loc.uKind,0);gl.uniform1f(loc.uOutline,0);gl.enable(gl.POLYGON_OFFSET_FILL);gl.polygonOffset(1,1);gl.drawArrays(gl.TRIANGLES,0,model.positions.length/3);gl.disable(gl.POLYGON_OFFSET_FILL);
    }
    if(state.display!=='shaded' && model.edge_positions.length){
      if(state.display==='wireframe')gl.disable(gl.DEPTH_TEST);
      gl.disable(gl.CULL_FACE);bindPosition(edgeBuffer);gl.disableVertexAttribArray(loc.normal);gl.vertexAttrib3f(loc.normal,0,0,1);gl.uniform1i(loc.uKind,1);gl.uniform1f(loc.uOutline,0);gl.uniform1f(loc.uBias,.00002);gl.lineWidth(1);gl.drawArrays(gl.LINES,0,model.edge_positions.length/3);
    }
    if(teaching && teachingItems.some(teachingVisible)){
      gl.enable(gl.DEPTH_TEST);gl.depthFunc(gl.LEQUAL);gl.depthMask(true);
      if(state.display==='wireframe'){
        // The mesh wireframe stays unchanged; only the teaching overlay uses
        // this color-free surface pass to retain real solid occlusion.
        gl.useProgram(program);bindPosition(positionBuffer);normalsOn();gl.enable(gl.CULL_FACE);gl.cullFace(gl.BACK);
        gl.uniform1f(loc.uBias,0);gl.uniform1f(loc.uOutline,0);gl.uniform1i(loc.uKind,0);
        gl.colorMask(false,false,false,false);gl.enable(gl.POLYGON_OFFSET_FILL);gl.polygonOffset(1,1);
        gl.drawArrays(gl.TRIANGLES,0,model.positions.length/3);gl.disable(gl.POLYGON_OFFSET_FILL);gl.colorMask(true,true,true,true);
      }
      gl.disable(gl.CULL_FACE);gl.depthMask(false);gl.enable(gl.BLEND);
      // RGB becomes premultiplied in the drawing buffer; alpha must not be
      // squared when the browser composites a plane over the page background.
      gl.blendFuncSeparate(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA,gl.ONE,gl.ONE_MINUS_SRC_ALPHA);gl.useProgram(overlayProgram);
      gl.uniformMatrix4fv(overlayLoc.uView,false,new Float32Array(matrix.view));gl.uniformMatrix4fv(overlayLoc.uProjection,false,new Float32Array(matrix.projection));
      gl.bindBuffer(gl.ARRAY_BUFFER,overlayBuffer);gl.enableVertexAttribArray(overlayLoc.position);gl.vertexAttribPointer(overlayLoc.position,3,gl.FLOAT,false,0,0);
      const setColor=(item,alpha=1)=>{
        const color=item.color??(item.role==='object'?'#243343':item.role==='projection'?'#0071e3':'#1489ad');
        gl.uniform4f(overlayLoc.uColor,parseInt(color.slice(1,3),16)/255,parseInt(color.slice(3,5),16)/255,parseInt(color.slice(5,7),16)/255,alpha);
      };
      const drawVertices=(mode,vertices)=>{gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(vertices),gl.DYNAMIC_DRAW);gl.drawArrays(mode,0,vertices.length/3);};
      // The mesh alone writes the depth buffer. Transparent, double-sided
      // plane patches blend back-to-front without hiding later annotations.
      const faces=teaching.faces.filter(teachingVisible).map(face=>({face,points:teachingState.currentGeometry(face)}));
      const depth=points=>points.reduce((sum,p)=>sum+CADMath.transform(matrix.view,p)[2],0)/points.length;
      faces.sort((a,b)=>depth(a.points)-depth(b.points));
      gl.uniform1f(overlayLoc.uPointMarker,0);gl.uniform1f(overlayLoc.uPointSize,1);
      for(const {face,points} of faces){
        if(state.display!=='wireframe'){
          const triangles=[];for(let i=1;i<points.length-1;i++)triangles.push(...points[0],...points[i],...points[i+1]);
          setColor(face,face.opacity??(face.role==='object'?.38:.13));drawVertices(gl.TRIANGLES,triangles);
        }
        if(state.display!=='shaded'){
          const edges=[];points.forEach((p,i)=>edges.push(...p,...points[(i+1)%points.length]));
          setColor(face,face.role==='object'?.9:.55);gl.lineWidth((teachingState.isHighlighted(face.id)?2.5:1)*ratio);drawVertices(gl.LINES,edges);
        }
      }
      for(const line of teaching.lines){
        if(!teachingVisible(line))continue;
        const points=teachingState.partialPath(teachingState.currentGeometry(line),teachingState.progressOf(line)),vertices=[];
        for(let i=1;i<points.length;i++)vertices.push(...points[i-1],...points[i]);
        setColor(line);gl.uniform1f(overlayLoc.uPointMarker,0);gl.uniform1f(overlayLoc.uPointSize,1);
        gl.lineWidth(((line.width_px??1.5)+(teachingState.isHighlighted(line.id)?1.5:0))*ratio);drawVertices(gl.LINES,vertices);
      }
      for(const point of teaching.points){
        if(!teachingVisible(point))continue;
        setColor(point);gl.uniform1f(overlayLoc.uPointMarker,1);gl.uniform1f(overlayLoc.uPointSize,((point.size_px??8)+(teachingState.isHighlighted(point.id)?4:0))*ratio);
        drawVertices(gl.POINTS,teachingState.currentGeometry(point)[0]);
      }
      gl.depthMask(true);gl.disable(gl.BLEND);
    }
    const axis=byId('cad-axis');
    for(const [i,key] of ['x','y','z'].entries()){
      const dx=matrix.view[i*4],dy=-matrix.view[i*4+1],line=byId('cad-axis-'+key),text=byId('cad-axis-label-'+key);
      line.setAttribute('x2',String(28+dx*21));line.setAttribute('y2',String(30+dy*21));text.setAttribute('x',String(28+dx*28));text.setAttribute('y',String(34+dy*28));
    }
    canvas.dataset.rendered='true';canvas.dataset.triangles=String(model.triangle_count);canvas.dataset.projection=state.projection;
    if(teachingState){
      teachingState.updateCaption(canvas,byId('cad-caption'));
      for(const {point,node} of planeLabels){
        const q=CADMath.transform(matrix.mvp,teachingState.currentGeometry(point)[0]);
        const ndc=q.slice(0,3).map(value=>value/q[3]);
        const shown=teachingVisible(point)&&q[3]>0&&ndc.every(value=>value>=-1&&value<=1);
        node.setAttribute('display',shown?'inline':'none');
        if(shown){node.setAttribute('x',String((ndc[0]+1)*rect.width/2+5));node.setAttribute('y',String((1-ndc[1])*rect.height/2-5));}
      }
    }
  }
  function invalidate(){if(!frame)frame=requestAnimationFrame(draw);}
  function refresh(){
    byId('cad-preset').value=state.view;byId('cad-projection').value=state.projection;byId('cad-display').value=state.display;
    byId('cad-rotate').setAttribute('aria-pressed',String(state.interaction==='rotate'));byId('cad-pan').setAttribute('aria-pressed',String(state.interaction==='pan'));
    byId('cad-expand').textContent=state.expanded?'收回三维':'展开三维';
    invalidate();
  }
  function setView(name){if(!CADMath.presets[name])throw new RangeError('Unknown 3D view');[state.yaw,state.pitch]=CADMath.presets[name];state.view=name;refresh();}
  function setProjection(value){if(!['orthographic','perspective'].includes(value))throw new RangeError('Unknown projection');state.projection=value;refresh();}
  function setDisplay(value){if(!['wireframe','shaded','shaded-edges'].includes(value))throw new RangeError('Unknown display');state.display=value;refresh();}
  function zoomBy(factor){if(!Number.isFinite(factor)||factor<=0)throw new RangeError('Invalid zoom');state.zoom=clamp(state.zoom*factor,.15,12);invalidate();}
  function orbit(dx,dy){state.yaw+=dx;state.pitch=clamp(state.pitch+dy,-Math.PI*.4999,Math.PI*.4999);state.view='custom';refresh();}
  function panBy(dx,dy){state.pan[0]+=dx;state.pan[1]+=dy;invalidate();}
  function fit(){state.zoom=1;state.pan=[0,0];invalidate();}
  function reset(){state.projection='orthographic';state.display='shaded-edges';state.interaction='rotate';fit();setView('iso');}
  function setTeachingState(value){
    teachingState.setState(value);invalidate();
  }
  function updateLayout(camera){
    lastCamera={...camera};if(state.expanded){host.style.cssText='';invalidate();return;}
    const b=refs.isoBounds,box=svg.getBoundingClientRect(),view=viewport.getBoundingClientRect();
    host.style.left=(box.left-view.left+(b[0]-camera.x)/camera.width*box.width)+'px';host.style.top=(box.top-view.top+(b[1]-camera.y)/camera.height*box.height)+'px';
    host.style.width=(b[2]/camera.width*box.width)+'px';host.style.height=(b[3]/camera.height*box.height)+'px';invalidate();
  }
  function setExpanded(value){
    state.expanded=Boolean(value);expandedBox.hidden=!state.expanded;
    (state.expanded?expandedBox:viewport).appendChild(host);viewport.classList.toggle('cad-expanded',state.expanded);
    if(lastCamera)updateLayout(lastCamera);refresh();
  }
  function begin(){const p=[...pointers.values()];gesture=p.length?{points:p.map(q=>({...q})),zoom:state.zoom,pan:[...state.pan],yaw:state.yaw,pitch:state.pitch,units:(matrix?.span||1)/Math.max(1,canvas.getBoundingClientRect().height)}:null;}
  canvas.addEventListener('contextmenu',e=>e.preventDefault());
  canvas.addEventListener('pointerdown',e=>{e.preventDefault();e.stopPropagation();pauseLesson();pointers.set(e.pointerId,{x:e.clientX,y:e.clientY,pan:e.button===1||e.button===2||e.shiftKey||state.interaction==='pan'});try{canvas.setPointerCapture(e.pointerId);}catch(_){}begin();});
  canvas.addEventListener('pointermove',e=>{
    if(!pointers.has(e.pointerId)||!gesture)return;e.preventDefault();e.stopPropagation();const old=pointers.get(e.pointerId);pointers.set(e.pointerId,{...old,x:e.clientX,y:e.clientY});
    const p=[...pointers.values()],g=gesture.points,rect=canvas.getBoundingClientRect(),units=gesture.units;
    if(p.length>=2&&g.length>=2){const distance=Math.hypot(p[1].x-p[0].x,p[1].y-p[0].y),start=Math.max(1,Math.hypot(g[1].x-g[0].x,g[1].y-g[0].y));state.zoom=clamp(gesture.zoom*distance/start,.15,12);state.pan=[gesture.pan[0]+((p[0].x+p[1].x-g[0].x-g[1].x)/2)*units,gesture.pan[1]-((p[0].y+p[1].y-g[0].y-g[1].y)/2)*units];}
    else if(p[0].pan){state.pan=[gesture.pan[0]+(p[0].x-g[0].x)*units,gesture.pan[1]-(p[0].y-g[0].y)*units];}
    else{state.yaw=gesture.yaw-(p[0].x-g[0].x)*.008;state.pitch=clamp(gesture.pitch+(p[0].y-g[0].y)*.008,-Math.PI*.4999,Math.PI*.4999);state.view='custom';}
    refresh();
  });
  function finish(e){pointers.delete(e.pointerId);begin();}
  for(const key of ['pointerup','pointercancel','lostpointercapture'])canvas.addEventListener(key,finish);
  canvas.addEventListener('wheel',e=>{e.preventDefault();e.stopPropagation();pauseLesson();const unit=e.deltaMode===1?16:e.deltaMode===2?canvas.clientHeight:1;zoomBy(Math.exp(clamp(-e.deltaY*unit*.0015,-.7,.7)));},{passive:false});
  canvas.addEventListener('keydown',e=>{if(e.key==='Home'){reset();}else if(e.key==='+'||e.key==='=')zoomBy(1.25);else if(e.key==='-')zoomBy(.8);else if(e.key==='ArrowLeft')orbit(-.1,0);else if(e.key==='ArrowRight')orbit(.1,0);else if(e.key==='ArrowUp')orbit(0,.1);else if(e.key==='ArrowDown')orbit(0,-.1);else return;e.preventDefault();});
  byId('cad-preset').addEventListener('change',e=>setView(e.target.value));byId('cad-projection').addEventListener('change',e=>setProjection(e.target.value));byId('cad-display').addEventListener('change',e=>setDisplay(e.target.value));
  byId('cad-rotate').addEventListener('click',()=>{state.interaction='rotate';refresh();});byId('cad-pan').addEventListener('click',()=>{state.interaction='pan';refresh();});
  byId('cad-fit').addEventListener('click',fit);byId('cad-reset').addEventListener('click',reset);byId('cad-expand').addEventListener('click',()=>setExpanded(!state.expanded));
  byId('cad-plus').addEventListener('click',()=>zoomBy(1.25));byId('cad-minus').addEventListener('click',()=>zoomBy(.8));
  canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();contextLost=true;viewport.classList.remove('has-cad-viewer');host.hidden=true;disableControls();byId('cad-status').textContent='三维渲染暂时中断，已恢复线框参考；仍可下载 STEP，重新打开文件可重试。';});
  viewport.classList.add('has-cad-viewer');host.hidden=false;tools.hidden=false;
  byId('cad-status').textContent=model.source_mode==='proportional'?'比例重建模型 · 非实测尺寸':'同一三维模型 · 单位 mm';
  if(typeof ResizeObserver==='function')new ResizeObserver(invalidate).observe(host);else window.addEventListener('resize',invalidate);
  refresh();
  return {available:true,setStageMesh,setView,setProjection,setDisplay,zoomBy,orbit,panBy,fit,reset,setExpanded,updateLayout,renderNow:draw,
    ...(teaching?{setTeachingState,getPrimitiveGeometry:teachingState.getPrimitiveGeometry}:{}),
    getState:()=>({...state,pan:[...state.pan],renderer:contextLost?'unavailable':'webgl',triangleCount:model.triangle_count,
      ...(teaching?teachingState.getState():{})}),
    projectPoint:p=>{const r=canvas.getBoundingClientRect(),m=CADMath.matrices(state,fitBounds,r.width,r.height);const q=CADMath.transform(m.mvp,p);return [q[0]/q[3],q[1]/q[3],q[2]/q[3]];}};
}

/* Exact teaching primitives use the same 3D camera, with screen-size point
 * markers and double-sided translucent plane patches. No marker is a solid,
 * and this annotation renderer does not replace the BRep visibility solver. */
function createPrimitiveCadViewer(model, refs) {
  const {host,canvas,tools,expandedBox,viewport,svg,pauseLesson}=refs;
  const byId=id=>document.getElementById(id),clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
  const state={yaw:CADMath.presets.iso[0],pitch:CADMath.presets.iso[1],zoom:1,pan:[0,0],projection:'orthographic',display:'shaded-edges',interaction:'rotate',view:'iso',expanded:false};
  const ctx=canvas.getContext('2d'),teachingState=createTeachingGeometry(model);
  const {primitives,visible,progressOf,movedPoint,currentGeometry,partialPath}=teachingState;
  const controls=['cad-preset','cad-projection','cad-display','cad-rotate','cad-pan','cad-fit','cad-reset','cad-expand','cad-minus','cad-plus'];
  if(!ctx){
    controls.forEach(id=>byId(id).disabled=true);host.hidden=true;
    byId('cad-status').textContent='此浏览器未启用画布；保留右下轴测参考和逐笔投影过程。';
    return {available:false,updateLayout(){},getState:()=>({...state,renderer:'unavailable'})};
  }
  let frame=0,matrix=null,lastCamera=null,gesture=null;
  const pointers=new Map();
  const colors={object:'#243343',construction:'#538bb9',projection:'#0879b5'};
  function draw(){
    frame=0;const rect=canvas.getBoundingClientRect();if(rect.width<1||rect.height<1)return;
    const ratio=Math.min(window.devicePixelRatio||1,2);
    canvas.width=Math.max(1,Math.round(rect.width*ratio));canvas.height=Math.max(1,Math.round(rect.height*ratio));
    ctx.setTransform(ratio,0,0,ratio,0,0);ctx.clearRect(0,0,rect.width,rect.height);
    matrix=CADMath.matrices(state,model.bounds,rect.width,rect.height);
    const cameraPoint=p=>CADMath.transform(matrix.view,p).slice(0,3);
    const near=Math.max(matrix.radius*.002,1e-6);
    const screen=p=>{
      const q=CADMath.transform(matrix.projection,p);
      return [(q[0]/q[3]+1)*rect.width/2,(1-q[1]/q[3])*rect.height/2];
    };
    const project=p=>screen(cameraPoint(p));
    const nearIntersection=(a,b)=>{const t=(-near-a[2])/(b[2]-a[2]);return a.map((value,i)=>value+(b[i]-value)*t);};
    function clippedPolygon(points){
      const result=[];
      for(let i=0;i<points.length;i++){
        const a=points[(i+points.length-1)%points.length],b=points[i];
        const aInside=a[2]<=-near,bInside=b[2]<=-near;
        if(aInside!==bInside)result.push(nearIntersection(a,b));
        if(bInside)result.push(b);
      }
      return result;
    }
    function linePath(points){
      ctx.beginPath();
      for(let i=1;i<points.length;i++){
        let a=cameraPoint(points[i-1]),b=cameraPoint(points[i]);
        if(a[2]>-near&&b[2]>-near)continue;
        if(a[2]>-near)a=nearIntersection(a,b);
        else if(b[2]>-near)b=nearIntersection(a,b);
        const from=screen(a),to=screen(b);ctx.moveTo(...from);ctx.lineTo(...to);
      }
    }
    const faces=model.faces.filter(visible).map(face=>({face,points:currentGeometry(face).map(cameraPoint)}));
    // Translucent teaching surfaces are drawn back-to-front. Points, actual
    // lines and projectors remain readable as annotations above those patches.
    faces.sort((a,b)=>a.points.reduce((sum,p)=>sum+p[2],0)/a.points.length-b.points.reduce((sum,p)=>sum+p[2],0)/b.points.length);
    for(const {face,points} of faces){
      const clipped=clippedPolygon(points);if(clipped.length<3)continue;
      ctx.save();ctx.beginPath();clipped.map(screen).forEach((p,i)=>i?ctx.lineTo(...p):ctx.moveTo(...p));ctx.closePath();
      if(state.display!=='wireframe'){
        ctx.globalAlpha=face.opacity??(face.role==='object'?.38:.13);
        ctx.fillStyle=face.color??(face.role==='object'?'#aab7c7':colors[face.role]);ctx.fill();
      }
      if(state.display!=='shaded'){
        ctx.globalAlpha=face.role==='object'?.9:.55;ctx.lineWidth=teachingState.isHighlighted(face.id)?2.5:1;
        ctx.strokeStyle=face.color??colors[face.role];ctx.stroke();
      }
      ctx.restore();
    }
    for(const line of model.lines){
      if(!visible(line))continue;
      const progress=progressOf(line),points=partialPath(currentGeometry(line),progress);
      ctx.save();ctx.strokeStyle=line.color??colors[line.role];ctx.lineWidth=(line.width_px??(line.role==='object'?1.8:1.2))+(teachingState.isHighlighted(line.id)?1.5:0);
      ctx.lineCap='round';ctx.lineJoin='round';ctx.globalAlpha=line.role==='object'?1:.82;
      linePath(points);ctx.stroke();ctx.restore();
      if(progress>0&&progress<1){
        const last=points[points.length-1];
        if(cameraPoint(last)[2]<=-near){const p=project(last);ctx.save();ctx.fillStyle=line.color??colors[line.role];ctx.beginPath();ctx.arc(p[0],p[1],2.6,0,2*Math.PI);ctx.fill();ctx.restore();}
      }
    }
    for(const point of model.points){
      if(!visible(point))continue;
      const inCamera=cameraPoint(movedPoint(point,point.at));if(inCamera[2]>-near)continue;
      const p=screen(inCamera);if(!p.every(Number.isFinite))continue;
      const radius=(point.size_px??7)/2;
      ctx.save();ctx.fillStyle=point.color??colors[point.role];ctx.beginPath();ctx.arc(p[0],p[1],radius,0,Math.PI*2);ctx.fill();
      if(teachingState.isHighlighted(point.id)){ctx.strokeStyle='#0071e3';ctx.lineWidth=2;ctx.beginPath();ctx.arc(p[0],p[1],radius+3,0,Math.PI*2);ctx.stroke();}
      if(point.label){
        ctx.font='600 12px -apple-system,BlinkMacSystemFont,"Segoe UI","Microsoft YaHei",sans-serif';ctx.textBaseline='bottom';
        ctx.lineWidth=3;ctx.strokeStyle='rgba(245,249,253,.95)';ctx.strokeText(point.label,p[0]+radius+3,p[1]-radius-2);ctx.fillText(point.label,p[0]+radius+3,p[1]-radius-2);
      }
      ctx.restore();
    }
    for(const [i,key] of ['x','y','z'].entries()){
      const dx=matrix.view[i*4],dy=-matrix.view[i*4+1],line=byId('cad-axis-'+key),text=byId('cad-axis-label-'+key);
      line.setAttribute('x2',String(28+dx*21));line.setAttribute('y2',String(30+dy*21));text.setAttribute('x',String(28+dx*28));text.setAttribute('y',String(34+dy*28));
    }
    canvas.dataset.rendered='true';canvas.dataset.renderer='canvas3d';canvas.dataset.projection=state.projection;canvas.dataset.primitives=String(primitives.length);
    teachingState.updateCaption(canvas,byId('cad-caption'));
  }
  function invalidate(){if(!frame)frame=requestAnimationFrame(draw);}
  function refresh(){
    byId('cad-preset').value=state.view;byId('cad-projection').value=state.projection;byId('cad-display').value=state.display;
    byId('cad-rotate').setAttribute('aria-pressed',String(state.interaction==='rotate'));byId('cad-pan').setAttribute('aria-pressed',String(state.interaction==='pan'));
    byId('cad-expand').textContent=state.expanded?'收回三维':'展开三维';invalidate();
  }
  function setView(name){if(!CADMath.presets[name])throw new RangeError('Unknown 3D view');[state.yaw,state.pitch]=CADMath.presets[name];state.view=name;refresh();}
  function setProjection(value){if(!['orthographic','perspective'].includes(value))throw new RangeError('Unknown projection');state.projection=value;refresh();}
  function setDisplay(value){if(!['wireframe','shaded','shaded-edges'].includes(value))throw new RangeError('Unknown display');state.display=value;refresh();}
  function zoomBy(factor){if(!Number.isFinite(factor)||factor<=0)throw new RangeError('Invalid zoom');state.zoom=clamp(state.zoom*factor,.15,12);invalidate();}
  function orbit(dx,dy){state.yaw+=dx;state.pitch=clamp(state.pitch+dy,-Math.PI*.4999,Math.PI*.4999);state.view='custom';refresh();}
  function panBy(dx,dy){state.pan[0]+=dx;state.pan[1]+=dy;invalidate();}
  function fit(){state.zoom=1;state.pan=[0,0];invalidate();}
  function reset(){state.projection='orthographic';state.display='shaded-edges';state.interaction='rotate';fit();setView('iso');}
  function setTeachingState(value){
    teachingState.setState(value);invalidate();
  }
  function updateLayout(camera){
    lastCamera={...camera};if(state.expanded){host.style.cssText='';invalidate();return;}
    const b=refs.isoBounds,box=svg.getBoundingClientRect(),view=viewport.getBoundingClientRect();
    host.style.left=(box.left-view.left+(b[0]-camera.x)/camera.width*box.width)+'px';host.style.top=(box.top-view.top+(b[1]-camera.y)/camera.height*box.height)+'px';
    host.style.width=(b[2]/camera.width*box.width)+'px';host.style.height=(b[3]/camera.height*box.height)+'px';invalidate();
  }
  function setExpanded(value){
    state.expanded=Boolean(value);expandedBox.hidden=!state.expanded;(state.expanded?expandedBox:viewport).appendChild(host);viewport.classList.toggle('cad-expanded',state.expanded);
    if(lastCamera)updateLayout(lastCamera);refresh();
  }
  function begin(){const p=[...pointers.values()];gesture=p.length?{points:p.map(q=>({...q})),zoom:state.zoom,pan:[...state.pan],yaw:state.yaw,pitch:state.pitch,units:(matrix?.span||1)/Math.max(1,canvas.getBoundingClientRect().height)}:null;}
  canvas.addEventListener('contextmenu',e=>e.preventDefault());
  canvas.addEventListener('pointerdown',e=>{e.preventDefault();e.stopPropagation();pauseLesson();pointers.set(e.pointerId,{x:e.clientX,y:e.clientY,pan:e.button===1||e.button===2||e.shiftKey||state.interaction==='pan'});try{canvas.setPointerCapture(e.pointerId);}catch(_){}begin();});
  canvas.addEventListener('pointermove',e=>{
    if(!pointers.has(e.pointerId)||!gesture)return;e.preventDefault();e.stopPropagation();const old=pointers.get(e.pointerId);pointers.set(e.pointerId,{...old,x:e.clientX,y:e.clientY});
    const p=[...pointers.values()],g=gesture.points,units=gesture.units;
    if(p.length>=2&&g.length>=2){const distance=Math.hypot(p[1].x-p[0].x,p[1].y-p[0].y),start=Math.max(1,Math.hypot(g[1].x-g[0].x,g[1].y-g[0].y));state.zoom=clamp(gesture.zoom*distance/start,.15,12);state.pan=[gesture.pan[0]+((p[0].x+p[1].x-g[0].x-g[1].x)/2)*units,gesture.pan[1]-((p[0].y+p[1].y-g[0].y-g[1].y)/2)*units];}
    else if(p[0].pan){state.pan=[gesture.pan[0]+(p[0].x-g[0].x)*units,gesture.pan[1]-(p[0].y-g[0].y)*units];}
    else{state.yaw=gesture.yaw-(p[0].x-g[0].x)*.008;state.pitch=clamp(gesture.pitch+(p[0].y-g[0].y)*.008,-Math.PI*.4999,Math.PI*.4999);state.view='custom';}
    refresh();
  });
  function finish(e){pointers.delete(e.pointerId);begin();}
  for(const key of ['pointerup','pointercancel','lostpointercapture'])canvas.addEventListener(key,finish);
  canvas.addEventListener('wheel',e=>{e.preventDefault();e.stopPropagation();pauseLesson();const unit=e.deltaMode===1?16:e.deltaMode===2?canvas.clientHeight:1;zoomBy(Math.exp(clamp(-e.deltaY*unit*.0015,-.7,.7)));},{passive:false});
  canvas.addEventListener('keydown',e=>{if(e.key==='Home')reset();else if(e.key==='+'||e.key==='=')zoomBy(1.25);else if(e.key==='-')zoomBy(.8);else if(e.key==='ArrowLeft')orbit(-.1,0);else if(e.key==='ArrowRight')orbit(.1,0);else if(e.key==='ArrowUp')orbit(0,.1);else if(e.key==='ArrowDown')orbit(0,-.1);else return;e.preventDefault();});
  byId('cad-preset').addEventListener('change',e=>setView(e.target.value));byId('cad-projection').addEventListener('change',e=>setProjection(e.target.value));byId('cad-display').addEventListener('change',e=>setDisplay(e.target.value));
  byId('cad-rotate').addEventListener('click',()=>{state.interaction='rotate';refresh();});byId('cad-pan').addEventListener('click',()=>{state.interaction='pan';refresh();});
  byId('cad-fit').addEventListener('click',fit);byId('cad-reset').addEventListener('click',reset);byId('cad-expand').addEventListener('click',()=>setExpanded(!state.expanded));
  byId('cad-plus').addEventListener('click',()=>zoomBy(1.25));byId('cad-minus').addEventListener('click',()=>zoomBy(.8));
  viewport.classList.add('has-cad-viewer');host.hidden=false;tools.hidden=false;
  byId('cad-status').textContent=model.source_mode==='proportional'?'点线面教学几何 · 同一比例坐标':'点线面教学几何 · 坐标单位 mm';
  if(typeof ResizeObserver==='function')new ResizeObserver(invalidate).observe(host);else window.addEventListener('resize',invalidate);
  refresh();
  return {available:true,setView,setProjection,setDisplay,zoomBy,orbit,panBy,fit,reset,setExpanded,updateLayout,setTeachingState,renderNow:draw,
    getState:()=>({...state,pan:[...state.pan],renderer:'canvas3d',primitiveCount:primitives.length,...teachingState.getState()}),
    getPrimitiveGeometry:teachingState.getPrimitiveGeometry,
    projectPoint:p=>{const r=canvas.getBoundingClientRect(),m=CADMath.matrices(state,model.bounds,r.width,r.height),q=CADMath.transform(m.mvp,p);return [q[0]/q[3],q[1]/q[3],q[2]/q[3]];}};
}
