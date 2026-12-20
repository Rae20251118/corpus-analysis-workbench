"""Build a small external-data header for the pinned BGE-M3 ONNX only."""
import hashlib
from mmap import mmap, ACCESS_READ
from pathlib import Path

from .vectors import FILES, MAPPED_DIGEST
from google.protobuf.internal.encoder import _VarintBytes as varint
from google.protobuf.internal.decoder import _DecodeVarint as read


def fields(buf, start, stop):
    while start < stop:
        key, i = read(buf, start)
        kind = key & 7
        pos = i
        if kind == 0:
            _, end = read(buf, i)
        elif kind == 2:
            size, pos = read(buf, i)
            end = pos + size
        elif kind in (1,5):
            end = i + {1:8, 5:4}[kind]
        else:
            raise ValueError(kind)
        if end > stop:
            raise ValueError("invalid model")
        yield key >> 3, start, pos, end
        start = end


def field(n, data):
    return varint(n * 8 + 2) + varint(len(data)) + data


def index(buf, start, end, path):
    # ModelProto.graph (7) → GraphProto.initializer (5) → TensorProto.raw_data (9).
    # External entries (13) point into the original file. data_location (14) is EXTERNAL.
    out = bytearray()
    for n, i, pos, stop in fields(buf, start, end):
        if path + (n,) in [(7,), (7,5)]:
            out.extend(field(n, index(buf, pos, stop, path + (n,))))
        elif path + (n,) == (7,5,9) and stop-pos >= 65536:
            for k, v in [('location','model_quantized.onnx'), ('offset',str(pos)), ('length',str(stop-pos))]:
                out.extend(field(13,field(1,k.encode()) + field(2,v.encode())))
            out.extend(varint(14 * 8) + varint(1))
        else:
            out.extend(buf[i:stop])
    return out


def prepare(folder: Path):
    model = folder / "bge-m3"
    with (model / "model_quantized.onnx").open("rb") as inp, mmap(
        inp.fileno(), 0, access=ACCESS_READ
    ) as buf:
        if hashlib.sha256(buf).hexdigest() != FILES["onnx/model_quantized.onnx"]:
            raise ValueError("Unexpected model revision")
        data = index(buf, 0, len(buf), ())
        if hashlib.sha256(data).hexdigest() != MAPPED_DIGEST:
            raise ValueError("Unexpected ONNX graph layout")
        (model / "mapped.onnx").write_bytes(data)
