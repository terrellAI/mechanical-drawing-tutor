/* Decode release_catalog.py archives. decode() returns normal JavaScript JSON
   values; decodeText() restores canonical Python JSON with its integer types. */
"use strict";
const CatalogCodec = (() => {
  const text = new TextDecoder("utf-8", {fatal: true});
  const bytes = new DataView(new ArrayBuffer(8));
  function bits(value) { bytes.setFloat64(0, value); return bytes.getBigUint64(0); }
  function number(word) { bytes.setBigUint64(0, word); return bytes.getFloat64(0); }
  function blocks(data) {
    const view = new DataView(data.buffer, data.byteOffset, data.byteLength);
    const fields = [];
    for (let i=0; i<data.length;) {
      if (i+4>data.length) throw Error("Truncated catalog block header");
      const size=view.getUint32(i,true);
      i+=4;
      if (size>data.length-i) throw Error("Truncated catalog block");
      fields.push(data.subarray(i,i+size));
      i+=size;
    }
    return fields;
  }
  function stream(data) {
    let at=0;
    return {
      get() {
        let result=0, multiplier=1;
        while (at<data.length && multiplier<=2**49) {
          const octet=data[at++];
          result+=(octet%128)*multiplier;
          if (!Number.isSafeInteger(result)) break;
          if (octet<128) return result;
          multiplier*=128;
        }
        throw Error("Truncated or oversized catalog integer");
      },
      end() { return at===data.length; }
    };
  }
  function anchor(values) {
    let at=0;
    for (let i=1;i<values.length;i++) {
      if (Math.abs(values[i]-values[0])>Math.abs(values[at]-values[0])) at=i;
    }
    return at;
  }
  function predict(mode,v,i,prior,j) {
    const n=v.length;
    switch (mode) {
      case 1: return v[0];
      case 2: return 2*v[i-1]-v[i-2];
      case 3: return v[0]+(v[n-1]-v[0])*(i/(n-1));
      case 4: return v[0]+(v[n-1]-v[0])/(n-1)*i;
      case 5: {const t=i/(n-1);return v[0]*(1-t)+v[n-1]*t;}
      case 6: return 3*(v[i-1]-v[i-2])+v[i-3];
      case 7: case 8: {
        const d0=v[1]-v[0], d1=v[2]-v[1], d2=v[3]-v[2];
        const c=mode===7 && d1 ? (d2+d0)/d1 : mode===8 ? 2 : 0;
        return v[i-1]+c*(v[i-1]-v[i-2])-(v[i-2]-v[i-3]);
      }
      case 9: return v[i-1];
      case 10: case 11: {
        const relative=(prior[i]-prior[0])/(prior[j]-prior[0]);
        return v[0]+(v[j]-v[0])*relative;
      }
      default: throw Error("Invalid catalog curve predictor");
    }
  }
  function pythonFloat(value) {
    if (value===0) return Object.is(value,-0) ? "-0.0" : "0.0";
    const [mantissa, exp="0"]=Math.abs(value).toString().split("e");
    const point=mantissa.indexOf(".");
    const raw=mantissa.replace(".","");
    const first=raw.search(/[1-9]/);
    const digits=raw.slice(first).replace(/0+$/,"");
    const exponent=(point<0 ? mantissa.length : point)-first-1+Number(exp);
    const sign=value<0 ? "-" : "";
    if (exponent < -4 || exponent >= 16) {
      const fraction=digits.length>1 ? "."+digits.slice(1) : "";
      return sign+digits[0]+fraction+"e"+(exponent<0 ? "-" : "+")+String(Math.abs(exponent)).padStart(2,"0");
    }
    if (exponent<0) return sign+"0."+"0".repeat(-exponent-1)+digits;
    if (exponent+1>=digits.length) return sign+digits.padEnd(exponent+1,"0")+".0";
    return sign+digits.slice(0,exponent+1)+"."+digits.slice(exponent+1);
  }
  function unpack(data, asText) {
    if (data instanceof ArrayBuffer) data=new Uint8Array(data);
    if (!ArrayBuffer.isView(data)) throw TypeError("Catalog archive must be bytes");
    data=new Uint8Array(data.buffer,data.byteOffset,data.byteLength);
    if (text.decode(data.subarray(0,4))!=="MDC1") throw Error("Unsupported catalog archive");
    const fields=blocks(data.subarray(4));
    if (fields.length!==11) throw Error("Invalid catalog field count");
    const [mark,source,widths,flags,refs,lens,modes,errors,literals,affine,dictionary]=fields;
    const marker=text.decode(mark), skeleton=text.decode(source);
    if (!/^~m~*$/.test(marker) || dictionary.length%8) throw Error("Invalid catalog marker or float table");
    const table=new DataView(dictionary.buffer,dictionary.byteOffset,dictionary.byteLength);
    const [references,lengths,residuals,values,sources]=[refs,lens,errors,literals,affine].map(stream);
    const axes=[];
    for (const mode of modes) {
      const n=lengths.get();
      if (!n || n>errors.length) throw Error("Invalid catalog axis length");
      let prior, j;
      if (mode>=10) {
        prior=axes[sources.get()];
        if (!prior || prior.length!==n) throw Error("Invalid affine curve reference");
        if (mode===11) prior=prior.slice().reverse();
        j=anchor(prior);
      }
      const corrections=Array.from({length:n},()=>residuals.get());
      const row=corrections.map(code=>code===0 ? table.getFloat64(values.get()*8) : null);
      for (let i=0;i<n;i++) {
        if (corrections[i]) {
          const code=corrections[i]-1;
          const delta=BigInt(code%2===0 ? code/2 : -(code+1)/2);
          row[i]=number(bits(predict(mode,row,i,prior,j))+delta);
        }
      }
      axes.push(row);
    }
    const paths=[];
    let offset=0;
    for (const width of widths) {
      if (!width || width>5) throw Error("Invalid catalog path width");
      const columns=Array.from({length:width},()=>axes[references.get()]);
      if (!columns[0] || columns.some(col=>!col || col.length!==columns[0].length)) throw Error("Invalid catalog path columns");
      const n=columns[0].length;
      const pointRows=Array.from({length:n},(_,i)=>{
        const coords=columns.map((column,k)=>{
          const value=column[i], bit=k*n+i;
          if (!asText) return value;
          const isInt=flags[offset+Math.floor(bit/8)] & (1<<(bit%8));
          return isInt ? String(value) : pythonFloat(value);
        });
        return asText ? "["+coords.join(",")+"]" : coords;
      });
      paths.push(asText ? "["+pointRows.join(",")+"]" : pointRows);
      offset+=Math.ceil(width*n/8);
    }
    if (offset!==flags.length || [lengths,residuals,values,sources,references].some(stream=>!stream.end())) {
      throw Error("Unused catalog records");
    }
    function getPath(index) {
      if (!Number.isInteger(index) || !paths[index]) throw Error("Invalid catalog path reference");
      return paths[index];
    }
    if (asText) {
      const pattern=new RegExp('\\["'+marker+'",(\\d+)\\]','g');
      return skeleton.replace(pattern,(_,id)=>getPath(Number(id)));
    }
    return JSON.parse(skeleton,(_,value)=>{
      if (Array.isArray(value) && value.length===2 && value[0]===marker) {
        return getPath(value[1]).map(point=>point.slice());
      }
      return value;
    });
  }
  return {decode: data=>unpack(data,false), decodeText: data=>unpack(data,true)};
})();
if (typeof globalThis!=="undefined") globalThis.CatalogCodec=CatalogCodec;
if (typeof module!=="undefined" && module.exports) module.exports=CatalogCodec;
