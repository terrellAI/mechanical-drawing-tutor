"""Reversible coding of paths in an ordered JSON course catalog.

The result is a binary container suitable for outer XZ or Deflate compression.
Only finite coordinate matrices are transformed. Other JSON stays in the
skeleton. Integer types, float bits, dictionary order, and signed zero survive.
"""
import json
import math
import struct

_WORD = struct.Struct("<I")
_DOUBLE = struct.Struct(">d")
_BITS = struct.Struct(">Q")
_MAGIC = b"MDC1"


def _dump(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def _block(data):
    return _WORD.pack(len(data)) + data


def _blocks(data):
    cursor = 0
    while cursor < len(data):
        if len(data) - cursor < 4:
            raise ValueError("Truncated catalog block header")
        length = _WORD.unpack_from(data, cursor)[0]
        cursor += 4
        if length > len(data) - cursor:
            raise ValueError("Truncated catalog block")
        yield data[cursor:cursor + length]
        cursor += length


def _unsigned(values):
    result = bytearray()
    for value in values:
        while value >= 128:
            result.append((value & 127) | 128)
            value >>= 7
        result.append(value)
    return result


def _numbers(data):
    value = shift = 0
    for byte in data:
        value |= (byte & 127) << shift
        if byte & 128:
            shift += 7
            if shift > 49:
                raise ValueError("Oversized catalog integer")
        else:
            yield value
            value = shift = 0
    if shift:
        raise ValueError("Truncated catalog integer")


def _bits(value):
    return _BITS.unpack(_DOUBLE.pack(value))[0]


def _float(bits):
    return _DOUBLE.unpack(_BITS.pack(bits))[0]


def _path(value):
    if not value or not isinstance(value[0], list) or not 1 <= len(value[0]) <= 5:
        return False
    width = len(value[0])
    return all(isinstance(row, list) and len(row) == width and
               all(type(x) in (float, int) and abs(x) <= 2**50 for x in row)
               for row in value)


def _predict(mode, values, i, previous=None, anchor=None):
    """Each expression deliberately has the same operation order in JavaScript."""
    n = len(values)
    if mode == 0:
        return None
    if mode == 1:
        return values[0] if i else None
    if mode == 2:
        return 2*values[i-1] - values[i-2] if i >= 2 else None
    if mode in (3, 4, 5):
        if i == 0 or i+1 == n:
            return None
        start, stop = values[0], values[-1]
        t = i/(n-1)
        if mode == 3:
            return start + (stop-start)*t
        if mode == 4:
            return start + (stop-start)/(n-1)*i
        return start*(1-t) + stop*t
    if mode == 6:
        return 3*(values[i-1]-values[i-2]) + values[i-3] if i >= 3 else None
    if mode in (7, 8):
        if i < 4:
            return None
        d0, d1, d2 = (values[k+1]-values[k] for k in range(3))
        coefficient = (d2+d0)/d1 if mode == 7 and d1 else 2.0 if mode == 8 else 0.0
        return values[i-1] + coefficient*(values[i-1]-values[i-2]) - (values[i-2]-values[i-3])
    if mode == 9:
        return values[i-1] if i else None
    if mode in (10, 11):
        if i in (0, anchor):
            return None
        fraction = (previous[i]-previous[0])/(previous[anchor]-previous[0])
        return values[0] + (values[anchor]-values[0])*fraction
    raise ValueError("Unsupported catalog curve predictor")


def _anchor(values):
    return max(range(len(values)), key=lambda i: abs(values[i]-values[0]))


def _shape(values):
    """Group candidate affine copies without changing their original precision."""
    n = len(values)
    if n < 4:
        return None
    j = _anchor(values)
    span = values[j]-values[0]
    if not span:
        return None
    probes = (1, n//4, n//2, 3*n//4, n-2)
    return (n, j, *(round((values[i]-values[0])/span*100_000) for i in probes))


def _estimate(mode, values, bits, previous=None, anchor=None):
    errors = []
    cost = 0.0
    for i, original in enumerate(bits):
        guess = _predict(mode, values, i, previous, anchor)
        residual = None
        if guess is not None and math.isfinite(guess):
            diff = original - _bits(guess)
            unsigned = 2*diff if diff >= 0 else -2*diff-1
            if unsigned < 2**21:
                residual = unsigned
        errors.append(residual)
        if residual is None:
            cost += 4.7
        elif residual == 0:
            cost += .14
        elif residual < 128:
            cost += .47
        elif residual < 16384:
            cost += 1.7
        else:
            cost += 2.8
    return cost, errors


def _encode_axes(axes):
    modes, residuals, literal_refs, affine_refs = bytearray(), [], [], []
    literals, similar = {}, {}
    for i, values in enumerate(axes):
        bits = [_bits(x) for x in values]
        local_modes = range(10) if len(values) >= 4 else (0, 1, 2, 9)
        best_cost = math.inf
        for mode in local_modes:
            cost, errors = _estimate(mode, values, bits)
            if cost < best_cost:
                best_cost, best_mode, best_errors = cost, mode, errors
        shape = _shape(values)
        chosen = None
        if shape:
            for previous_id, reverse in similar.get(shape, ()):
                prior = axes[previous_id][::-1] if reverse else axes[previous_id]
                mode = 10 + int(reverse)
                cost, errors = _estimate(mode, values, bits, prior, shape[1])
                if cost + 2.5 < best_cost:
                    best_cost, best_mode, best_errors = cost + 2.5, mode, errors
                    chosen = previous_id
        if chosen is not None:
            affine_refs.append(chosen)
        for reverse in (False, True):
            shape_key = _shape(values[::-1] if reverse else values)
            if shape_key:
                choices = similar.setdefault(shape_key, [])
                if len(choices) >= 3:
                    choices.pop(1)
                choices.append((i, reverse))
        modes.append(best_mode)
        for bits_value, error in zip(bits, best_errors):
            if error is None:
                residuals.append(0)
                literal_refs.append(literals.setdefault(bits_value, len(literals)))
            else:
                residuals.append(error+1)
    return (_unsigned(map(len, axes)), modes, _unsigned(residuals),
            _unsigned(literal_refs), _unsigned(affine_refs),
            b"".join(_BITS.pack(bits) for bits in literals))


def encode_catalog(catalog):
    """Serialize an ordered JSON catalog to a portable binary representation."""
    raw = _dump(catalog)
    marker = "~m"
    while _dump(marker) in raw:
        marker += "~"
    paths, path_ids = [], {}
    def replace(value):
        if isinstance(value, list):
            if _path(value):
                signature = _dump(value)
                if signature not in path_ids:
                    path_ids[signature] = len(paths)
                    paths.append(value)
                return [marker, path_ids[signature]]
            return [replace(item) for item in value]
        if isinstance(value, dict):
            return {key: replace(item) for key, item in value.items()}
        return value

    skeleton = _dump(replace(catalog))
    widths, integer_flags, axis_refs = bytearray(), bytearray(), []
    axes, axis_ids = [], {}
    for path in paths:
        widths.append(len(path[0]))
        mask = bit = 0
        for col in zip(*path):
            key = tuple(_bits(value) for value in col)
            if key not in axis_ids:
                axis_ids[key] = len(axes)
                axes.append(list(map(float, col)))
            axis_refs.append(axis_ids[key])
            for value in col:
                if type(value) is int:
                    mask |= 1 << bit
                bit += 1
                if bit == 8:
                    integer_flags.append(mask)
                    mask = bit = 0
        if bit:
            integer_flags.append(mask)
    fields = (marker.encode(), skeleton, widths, integer_flags, _unsigned(axis_refs), *_encode_axes(axes))
    return _MAGIC + b"".join(_block(field) for field in fields)


def decode_catalog(data):
    """Recover the original ordered Python JSON value and numeric types."""
    if bytes(data[:4]) != _MAGIC:
        raise ValueError("Unsupported catalog archive")
    blocks = list(_blocks(memoryview(data)[4:]))
    if len(blocks) != 11:
        raise ValueError("Invalid catalog field count")
    marker, skeleton, widths, flags, references, lengths, modes, errors, literals, affine, vocabulary = blocks
    marker = bytes(marker).decode()
    if len(vocabulary) % 8:
        raise ValueError("Truncated catalog float table")
    table = [value for value, in _DOUBLE.iter_unpack(vocabulary)]
    lengths = list(_numbers(lengths))
    if len(lengths) != len(modes):
        raise ValueError("Inconsistent catalog axis counts")
    refs, residuals, values, sources = (iter(_numbers(v)) for v in (references, errors, literals, affine))
    axes = []
    try:
        for length, mode in zip(lengths, modes):
            if not length:
                raise ValueError("Invalid empty catalog axis")
            prior = anchor = None
            if mode >= 10:
                prior = axes[next(sources)]
                if mode == 11:
                    prior = prior[::-1]
                if len(prior) != length:
                    raise ValueError("Different lengths in affine coordinate axes")
                anchor = _anchor(prior)
            errs = [next(residuals) for _ in range(length)]
            row = [table[next(values)] if not value else None for value in errs]
            for i, code in enumerate(errs):
                if code:
                    guess = _predict(mode, row, i, prior, anchor)
                    diff = code - 1
                    signed = diff//2 if diff % 2 == 0 else -(diff//2)-1
                    row[i] = _float(_bits(guess)+signed)
            axes.append(row)
        paths = []
        offset = 0
        for width in widths:
            if not 1 <= width <= 5:
                raise ValueError("Invalid catalog path width")
            columns = [axes[next(refs)] for _ in range(width)]
            n = len(columns[0])
            if any(len(column) != n for column in columns):
                raise ValueError("Different lengths in catalog path columns")
            path = []
            for i in range(n):
                point = []
                for j, column in enumerate(columns):
                    bit = j*n + i
                    value = column[i]
                    as_integer = flags[offset+bit//8] & (1 << (bit%8))
                    point.append(int(value) if as_integer else value)
                path.append(point)
            paths.append(path)
            offset += (width*n+7)//8
        if offset != len(flags) or any(next(s, None) is not None for s in (refs, residuals, values, sources)):
            raise ValueError("Unused catalog records")
    except (IndexError, StopIteration, TypeError, struct.error) as exc:
        raise ValueError("Invalid catalog record reference or predictor") from exc

    def restore(value):
        if isinstance(value, list):
            if len(value) == 2 and value[0] == marker:
                return [[*row] for row in paths[value[1]]]
            return [restore(item) for item in value]
        if isinstance(value, dict):
            return {key: restore(item) for key, item in value.items()}
        return value
    return restore(json.loads(bytes(skeleton)))
