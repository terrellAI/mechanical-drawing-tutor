"""Lossless offline storage for teaching meshes and original STEP attachments.

GeometryBuilder accepts ordinary model dictionaries. It extracts the three
flat numerical arrays; callers retain all other model fields. IDs follow the
order of first insertion. GeometryArchive reads the uncompressed bytes from
finish(). An enclosing release may compress those bytes with any codec.
"""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
import hashlib
import json
import math
import re
import struct
import zlib

MAGIC = b"MDG1"
WORD = struct.Struct("<I")
SCALE = 10_000_000
MAX_SAFE_INTEGER = 2**53 - 1
MESH_FIELDS = ("positions", "normals", "edge_positions")
COLUMNS = (
    "bits", "ebits", "eidx", "eref0", "eref1", "eref2",
    "err0", "err1", "err2", "eval0", "eval1", "eval2",
    "idx", "raw", "ref0", "ref1", "ref2", "step", "val0", "val1", "val2",
)
DECLARATION = re.compile(rb"^#([0-9]+) = ", re.MULTILINE)
REFERENCE = re.compile(rb"#([0-9]+)")


def _block(data):
    if len(data) > 0xFFFFFFFF:
        raise ValueError("A geometry block exceeds the version 1 size limit")
    return WORD.pack(len(data)) + data


def _blocks(data):
    offset = 0
    while offset < len(data):
        if len(data) - offset < WORD.size:
            raise ValueError("Truncated geometry block length")
        length = WORD.unpack_from(data, offset)[0]
        offset += WORD.size
        if length > len(data) - offset:
            raise ValueError("Truncated geometry block data")
        yield data[offset:offset + length]
        offset += length


def _varints(values, *, signed=False, delta=False):
    packed = bytearray()
    previous = 0
    for value in values:
        if delta:
            difference = value - previous
            previous = value
            value = difference
        if signed or delta:
            value = 2 * value if value >= 0 else -2 * value - 1
        if not 0 <= value <= MAX_SAFE_INTEGER:
            raise ValueError("Geometry integer exceeds the portable encoding range")
        while value >= 128:
            packed.append((value & 127) | 128)
            value >>= 7
        packed.append(value)
    return bytes(packed)


def _integers(packed, *, signed=False, delta=False):
    values = []
    value = shift = previous = 0
    for byte in packed:
        value |= (byte & 127) << shift
        if value > MAX_SAFE_INTEGER or shift > 49:
            raise ValueError("Oversized geometry integer")
        if byte & 128:
            shift += 7
            continue
        if signed or delta:
            value = value // 2 if value % 2 == 0 else -(value // 2) - 1
        if delta:
            value += previous
            previous = value
        values.append(value)
        value = shift = 0
    if shift:
        raise ValueError("Truncated geometry integer")
    return values


def _table(sequence):
    vocabulary = {}
    indices = []
    for value in sequence:
        indices.append(vocabulary.setdefault(value, len(vocabulary)))
    return list(vocabulary), indices


def _validate_mesh(model):
    if not isinstance(model, dict):
        raise TypeError("A mesh must be a dictionary of numerical arrays")
    arrays = {}
    fixed = True
    for field in MESH_FIELDS:
        values = model.get(field)
        if not isinstance(values, (list, tuple)):
            raise ValueError(f"Mesh {field} must be a numerical array")
        arrays[field] = values
        for index, value in enumerate(values):
            if type(value) is int:
                if abs(value) > MAX_SAFE_INTEGER:
                    raise ValueError(f"Mesh {field}[{index}] exceeds browser-safe integer precision")
                fixed = False  # Preserve JSON integers as integers in Python.
            elif type(value) is float and math.isfinite(value):
                # For larger values or additional decimals, store the source JSON.
                # This bound also makes every scaled delta safe in JavaScript.
                if fixed and (abs(value) > 2**48 / SCALE or
                              round(value * SCALE) / SCALE != value):
                    fixed = False
            else:
                raise ValueError(f"Mesh {field}[{index}] must be a finite JSON number")
    if len(arrays["positions"]) % 9:
        raise ValueError("Mesh positions must contain complete triangles")
    if len(arrays["positions"]) != len(arrays["normals"]):
        raise ValueError("Mesh normals must match the positions array length")
    if len(arrays["edge_positions"]) % 6:
        raise ValueError("Mesh edge_positions must contain complete line segments")
    return arrays, fixed


def _predicted_normals(vertices, indices):
    sums = [[0, 0, 0] for _ in vertices]
    for offset in range(0, len(indices), 3):
        triangle = indices[offset:offset + 3]
        a, b, c = (vertices[i] for i in triangle)
        u = [q - p for p, q in zip(a, b)]
        v = [q - p for p, q in zip(a, c)]
        cross = [u[1]*v[2] - u[2]*v[1], u[2]*v[0] - u[0]*v[2], u[0]*v[1] - u[1]*v[0]]
        for index in triangle:
            for axis in range(3):
                sums[index][axis] += cross[axis]
    for normal in sums:
        norm_squared = sum(component**2 for component in normal)
        if not norm_squared:
            normal[:] = [0, 0, SCALE]
            continue
        for axis, component in enumerate(normal):
            # Exact integer rounding of component * SCALE / sqrt(norm_squared).
            # Decoder arithmetic does not depend on platform floating point.
            magnitude = abs(component) * SCALE
            nearest = math.isqrt(magnitude**2 // norm_squared)
            if (2*nearest + 1)**2 * norm_squared < 4*magnitude**2:
                nearest += 1
            normal[axis] = nearest if component >= 0 else -nearest
    return sums


def _vertices(positions, normals=None):
    def records():
        for offset in range(0, len(positions), 3):
            values = list(positions[offset:offset + 3])
            if normals is not None:
                values.extend(normals[offset:offset + 3])
            mask = sum(1 << axis for axis, value in enumerate(values)
                       if value == 0 and math.copysign(1, value) < 0)
            yield tuple(round(value*SCALE) for value in values) + (mask,)
    return _table(records())


def _fixed_mesh(arrays):
    columns = {}
    def store_points(prefix, vertices, indices):
        columns[prefix + "idx"] = _varints(indices, delta=True)
        columns[prefix + "bits"] = _varints(v[-1] for v in vertices)
        for axis in range(3):
            values, references = _table(v[axis] for v in vertices)
            columns[f"{prefix}val{axis}"] = _varints(values, delta=True)
            columns[f"{prefix}ref{axis}"] = _varints(references, delta=True)

    vertices, indices = _vertices(arrays["positions"], arrays["normals"])
    store_points("", vertices, indices)
    predictions = _predicted_normals([v[:3] for v in vertices], indices)
    for axis in range(3):
        residuals = (v[3 + axis] - n[axis] for v, n in zip(vertices, predictions))
        columns[f"err{axis}"] = _varints(residuals, signed=True)
    edge_vertices, edge_indices = _vertices(arrays["edge_positions"])
    store_points("e", edge_vertices, edge_indices)
    return columns


def _encode_step(raw):
    """Dictionary-code consecutive OpenCascade entities; retain all other bytes verbatim."""
    entries = list(DECLARATION.finditer(raw))
    if not entries:
        return b"\x00" + raw
    footer = raw.find(b"ENDSEC;", entries[-1].end())
    if footer < 0:
        return b"\x00" + raw
    templates = {}
    tokens, offsets = [], []
    for index, match in enumerate(entries, 1):
        if match[1] != str(index).encode("ascii"):
            return b"\x00" + raw
        end = entries[index].start() if index < len(entries) else footer
        body = raw[match.end():end]
        if b"\x00" in body:
            return b"\x00" + raw
        for digits in REFERENCE.findall(body):
            if len(digits) > 12 or (len(digits) > 1 and digits[0] == ord("0")):
                return b"\x00" + raw
            offsets.append(int(digits) - index)
        template = REFERENCE.sub(b"\x00", body)
        tokens.append(templates.setdefault(template, len(templates)))
    fields = [raw[:entries[0].start()], raw[footer:], b"".join(_block(t) for t in templates),
              _varints(tokens), _varints(offsets, signed=True)]
    packed = b"\x01" + b"".join(_block(field) for field in fields)
    return packed if len(packed) < len(raw) + 1 else b"\x00" + raw


def _decode_step(packed):
    if packed[:1] == b"\x00":
        return bytes(packed[1:])
    if packed[:1] != b"\x01":
        raise ValueError("Unknown STEP record encoding")
    fields = list(_blocks(packed[1:]))
    if len(fields) != 5:
        raise ValueError("Invalid STEP record field count")
    prefix, suffix, vocabulary, tokens, offsets = fields
    templates = [bytes(block).split(b"\x00") for block in _blocks(vocabulary)]
    references = iter(_integers(offsets, signed=True))
    raw = bytearray(prefix)
    for index, token in enumerate(_integers(tokens), 1):
        if token >= len(templates):
            raise ValueError("Invalid STEP template index")
        parts = templates[token]
        raw.extend(b"#" + str(index).encode("ascii") + b" = " + parts[0])
        for part in parts[1:]:
            offset = next(references, None)
            if offset is None or offset + index < 0:
                raise ValueError("Invalid STEP reference")
            raw.extend(b"#" + str(index+offset).encode("ascii") + part)
    if next(references, None) is not None:
        raise ValueError("Unused STEP references")
    raw.extend(suffix)
    return bytes(raw)


class GeometryBuilder:
    """Collect unique meshes and STEP attachments. finish() is repeatable."""

    def __init__(self):
        self._columns = {key: bytearray() for key in COLUMNS}
        self._meshes = {}
        self._steps = {}

    def add_mesh(self, model):
        arrays, fixed = _validate_mesh(model)
        original = json.dumps(arrays, separators=(",", ":"), allow_nan=False).encode("ascii")
        key = hashlib.sha256(original).digest()
        if key in self._meshes:
            return self._meshes[key]
        payload = _fixed_mesh(arrays) if fixed else {"raw": original}
        records = [(key, _block(payload.get(key, b""))) for key in COLUMNS if key != "step"]
        for column, record in records:
            self._columns[column].extend(record)
        identifier = len(self._meshes)
        self._meshes[key] = identifier
        return identifier

    def add_step(self, data):
        if not isinstance(data, (bytes, bytearray, memoryview)):
            raise TypeError("STEP data must be bytes")
        raw = bytes(data)
        key = hashlib.sha256(raw).digest()
        if key not in self._steps:
            record = _block(_encode_step(raw))
            self._columns["step"].extend(record)
            self._steps[key] = len(self._steps)
        return self._steps[key]

    def finish(self):
        body = b"".join(_block(self._columns[key]) for key in COLUMNS)
        return MAGIC + WORD.pack(zlib.crc32(body)) + body


class GeometryArchive:
    """Read the three mesh arrays or the exact original STEP bytes by stable ID."""

    def __init__(self, data):
        if not isinstance(data, (bytes, bytearray, memoryview)):
            raise TypeError("Geometry archive must be bytes")
        data = memoryview(bytes(data))
        if len(data) < 8 or data[:4] != MAGIC:
            raise ValueError("Unsupported or truncated geometry archive")
        body = data[8:]
        if zlib.crc32(body) != WORD.unpack_from(data, 4)[0]:
            raise ValueError("Geometry archive checksum mismatch")
        streams = list(_blocks(body))
        if len(streams) != len(COLUMNS):
            raise ValueError("Invalid geometry archive column count")
        self._columns = {key: list(_blocks(stream)) for key, stream in zip(COLUMNS, streams)}
        self.mesh_count = len(self._columns["idx"])
        self.step_count = len(self._columns["step"])
        if any(len(rows) != self.mesh_count for key, rows in self._columns.items() if key != "step"):
            raise ValueError("Inconsistent geometry archive mesh counts")

    @staticmethod
    def _check_id(identifier, count, kind):
        if type(identifier) is not int or not 0 <= identifier < count:
            raise IndexError(f"{kind} ID {identifier!r} is out of range")

    def mesh(self, identifier):
        self._check_id(identifier, self.mesh_count, "Mesh")
        def column(key, **kwargs):
            return _integers(self._columns[key][identifier], **kwargs)
        raw = self._columns["raw"][identifier]
        if raw:
            arrays, _ = _validate_mesh(json.loads(bytes(raw)))
            return arrays

        def points(prefix):
            axes = []
            for axis in range(3):
                table = column(f"{prefix}val{axis}", delta=True)
                references = column(f"{prefix}ref{axis}", delta=True)
                if any(not 0 <= i < len(table) for i in references):
                    raise ValueError("Invalid coordinate table reference")
                axes.append([table[i] for i in references])
            if len({len(axis) for axis in axes}) != 1:
                raise ValueError("Coordinate axis lengths differ")
            return list(zip(*axes))

        def geometry(prefix, stride):
            vertices = points(prefix)
            indices = column(prefix+"idx", delta=True)
            signs = column(prefix+"bits")
            if len(indices) % stride or len(signs) != len(vertices):
                raise ValueError("Invalid mesh topology or sign count")
            if any(not 0 <= i < len(vertices) for i in indices):
                raise ValueError("Invalid mesh vertex index")
            return vertices, indices, signs

        def expand(vertices, indices, signs, offset=0):
            values = []
            for index in indices:
                for axis, value in enumerate(vertices[index]):
                    negative_zero = not value and signs[index] & (1 << (axis+offset))
                    values.append(-0.0 if negative_zero else value/SCALE)
            return values

        vertices, indices, signs = geometry("", 3)
        normals = _predicted_normals(vertices, indices)
        for axis in range(3):
            errors = column(f"err{axis}", signed=True)
            if len(errors) != len(normals):
                raise ValueError("Normal residual count differs from the vertex count")
            for normal, error in zip(normals, errors):
                normal[axis] += error
        edges, edge_indices, edge_signs = geometry("e", 2)
        return {"positions": expand(vertices, indices, signs),
                "normals": expand(normals, indices, signs, 3),
                "edge_positions": expand(edges, edge_indices, edge_signs)}

    def step(self, identifier):
        self._check_id(identifier, self.step_count, "STEP")
        return _decode_step(self._columns["step"][identifier])
