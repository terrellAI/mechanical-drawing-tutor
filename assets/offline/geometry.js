/* Offline reader for release_geometry.py. Pass uncompressed archive bytes.
   GeometryCodec.open(bytes).mesh(id) returns the three original mesh arrays.
   .step(id) returns the exact original STEP bytes as a Uint8Array. */
"use strict";

const GeometryCodec = (() => {
  const SCALE = 10000000;
  const columns = [
    "bits", "ebits", "eidx", "eref0", "eref1", "eref2",
    "err0", "err1", "err2", "eval0", "eval1", "eval2",
    "idx", "raw", "ref0", "ref1", "ref2", "step", "val0", "val1", "val2",
  ];
  const textDecoder = new TextDecoder("utf-8", {fatal: true});
  const checksumTable = Uint32Array.from({length: 256}, (_, byte) => {
    for (let bit = 0; bit < 8; bit++) {
      byte = (byte >>> 1) ^ ((byte & 1) ? 0xedb88320 : 0);
    }
    return byte;
  });

  function checksum(bytes) {
    let crc = 0xffffffff;
    for (const byte of bytes) crc = (crc >>> 8) ^ checksumTable[(crc ^ byte) & 255];
    return (crc ^ 0xffffffff) >>> 0;
  }

  function blocks(bytes) {
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    const parts = [];
    let offset = 0;
    while (offset < bytes.length) {
      if (offset + 4 > bytes.length) throw Error("Truncated geometry block length");
      const size = view.getUint32(offset, true);
      offset += 4;
      if (size > bytes.length - offset) throw Error("Truncated geometry block data");
      parts.push(bytes.subarray(offset, offset + size));
      offset += size;
    }
    return parts;
  }

  function integers(bytes, {delta = false, signed = false} = {}) {
    const values = [];
    let value = 0, multiplier = 1, previous = 0;
    for (const byte of bytes) {
      value += (byte % 128) * multiplier;
      if (!Number.isSafeInteger(value) || multiplier > 2**49) throw Error("Oversized geometry integer");
      if (byte >= 128) {
        multiplier *= 128;
        continue;
      }
      if (signed || delta) value = value % 2 === 0 ? value / 2 : -(value + 1) / 2;
      if (delta) {
        value += previous;
        previous = value;
      }
      if (!Number.isSafeInteger(value)) throw Error("Coordinate delta exceeds browser precision");
      values.push(value);
      value = 0;
      multiplier = 1;
    }
    if (multiplier !== 1) throw Error("Truncated geometry integer");
    return values;
  }

  function integerSquareRoot(n) {
    if (n < 2n) return n;
    let root = 1n << BigInt(Math.ceil(n.toString(2).length / 2));
    while (true) {
      const next = (root + n / root) / 2n;
      if (next >= root) return root;
      root = next;
    }
  }

  function predictedNormals(vertices, indices) {
    const points = vertices.map(row => row.map(value => BigInt(value)));
    const sums = vertices.map(() => [0n, 0n, 0n]);
    for (let offset = 0; offset < indices.length; offset += 3) {
      const triangle = indices.slice(offset, offset + 3);
      const [a, b, c] = triangle.map(i => points[i]);
      const u = b.map((v, axis) => v-a[axis]);
      const v = c.map((v, axis) => v-a[axis]);
      const cross = [u[1]*v[2] - u[2]*v[1], u[2]*v[0] - u[0]*v[2], u[0]*v[1] - u[1]*v[0]];
      for (const i of triangle) {
        for (let axis = 0; axis < 3; axis++) sums[i][axis] += cross[axis];
      }
    }
    return sums.map(normal => {
      const normSquared = normal.reduce((sum, x) => sum + x*x, 0n);
      if (!normSquared) return [0, 0, SCALE];
      return normal.map(component => {
        const magnitude = (component < 0n ? -component : component) * BigInt(SCALE);
        let nearest = integerSquareRoot(magnitude*magnitude / normSquared);
        if ((2n*nearest + 1n)**2n * normSquared < 4n*magnitude*magnitude) nearest++;
        return Number(component < 0n ? -nearest : nearest);
      });
    });
  }

  function rawMesh(bytes) {
    const obj = JSON.parse(textDecoder.decode(bytes));
    for (const field of ["positions", "normals", "edge_positions"]) {
      if (!Array.isArray(obj[field]) || !obj[field].every(Number.isFinite)) {
        throw Error("Mesh " + field + " must be an array of finite numbers");
      }
    }
    if (obj.positions.length % 9 || obj.positions.length !== obj.normals.length || obj.edge_positions.length % 6) {
      throw Error("Invalid raw mesh triangle, normal, or segment count");
    }
    return {positions: obj.positions, normals: obj.normals, edge_positions: obj.edge_positions};
  }

  function decodeMesh(streams, id) {
    if (streams.raw[id].length) return rawMesh(streams.raw[id]);
    const column = (key, options) => integers(streams[key][id], options);
    function geometry(prefix, stride) {
      const axes = [0, 1, 2].map(axis => {
        const table = column(prefix + "val" + axis, {delta: true});
        return column(prefix + "ref" + axis, {delta: true}).map(i => {
          if (i < 0 || i >= table.length) throw Error("Invalid coordinate table reference");
          return table[i];
        });
      });
      if (axes.some(axis => axis.length !== axes[0].length)) throw Error("Coordinate axis lengths differ");
      const vertices = axes[0].map((x, i) => [x, axes[1][i], axes[2][i]]);
      const indices = column(prefix + "idx", {delta: true});
      const signs = column(prefix + "bits");
      if (indices.length % stride || signs.length !== vertices.length) throw Error("Invalid mesh topology or sign count");
      if (indices.some(i => i < 0 || i >= vertices.length)) throw Error("Invalid mesh vertex index");
      return {vertices, indices, signs};
    }

    function expand(vertices, indices, signs, offset = 0) {
      const values = [];
      for (const i of indices) {
        for (let axis = 0; axis < 3; axis++) {
          const value = vertices[i][axis];
          const negativeZero = value === 0 && (signs[i] & (1 << (axis + offset)));
          values.push(negativeZero ? -0 : value / SCALE);
        }
      }
      return values;
    }

    const {vertices, indices, signs} = geometry("", 3);
    const normals = predictedNormals(vertices, indices);
    for (let axis = 0; axis < 3; axis++) {
      const errors = column("err" + axis, {signed: true});
      if (errors.length !== normals.length) throw Error("Normal residual count differs from the vertex count");
      errors.forEach((error, i) => { normals[i][axis] += error; });
    }
    const edges = geometry("e", 2);
    return {
      positions: expand(vertices, indices, signs),
      normals: expand(normals, indices, signs, 3),
      edge_positions: expand(edges.vertices, edges.indices, edges.signs),
    };
  }

  function binaryString(bytes) {
    return Array.from(bytes, byte => String.fromCharCode(byte)).join("");
  }

  function decodeStep(record) {
    if (record[0] === 0) return Uint8Array.from(record.subarray(1));
    if (record[0] !== 1) throw Error("Unknown STEP record encoding");
    const fields = blocks(record.subarray(1));
    if (fields.length !== 5) throw Error("Invalid STEP record field count");
    const [prefix, suffix, vocabulary, codes, offsets] = fields;
    const templates = blocks(vocabulary).map(bytes => binaryString(bytes).split("\x00"));
    const references = integers(offsets, {signed: true});
    const parts = [binaryString(prefix)];
    let ref = 0;
    integers(codes).forEach((code, i) => {
      if (code >= templates.length) throw Error("Invalid STEP template index");
      const index = i + 1;
      const template = templates[code];
      parts.push("#" + index + " = " + template[0]);
      for (let k = 1; k < template.length; k++) {
        if (ref >= references.length || references[ref] + index < 0) throw Error("Invalid STEP reference");
        parts.push("#" + (references[ref++] + index) + template[k]);
      }
    });
    if (ref !== references.length) throw Error("Unused STEP references");
    parts.push(binaryString(suffix));
    return Uint8Array.from(parts.join(""), character => character.charCodeAt(0));
  }

  function open(input) {
    let bytes;
    if (input instanceof ArrayBuffer) bytes = new Uint8Array(input);
    else if (ArrayBuffer.isView(input)) bytes = new Uint8Array(input.buffer, input.byteOffset, input.byteLength);
    else throw TypeError("Geometry archive must be bytes");
    if (bytes.length < 8 || binaryString(bytes.subarray(0,4)) !== "MDG1") {
      throw Error("Unsupported or truncated geometry archive");
    }
    const expected = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength).getUint32(4, true);
    const body = bytes.subarray(8);
    if (checksum(body) !== expected) throw Error("Geometry archive checksum mismatch");
    const parts = blocks(body);
    if (parts.length !== columns.length) throw Error("Invalid geometry archive column count");
    const streams = Object.fromEntries(columns.map((name, i) => [name, blocks(parts[i])]));
    const count = streams.idx.length, stepCount = streams.step.length;
    if (columns.some(key => key !== "step" && streams[key].length !== count)) {
      throw Error("Inconsistent geometry archive mesh counts");
    }
    function checkId(id, count, kind) {
      if (!Number.isInteger(id) || id < 0 || id >= count) throw RangeError(kind + " ID " + id + " is out of range");
    }
    return {
      count, stepCount,
      mesh(id) { checkId(id, count, "Mesh"); return decodeMesh(streams, id); },
      step(id) { checkId(id, stepCount, "STEP"); return decodeStep(streams.step[id]); },
    };
  }

  return {open};
})();
if (typeof globalThis !== "undefined") globalThis.GeometryCodec = GeometryCodec;
if (typeof module !== "undefined" && module.exports) module.exports = GeometryCodec;
