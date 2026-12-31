"""Runtime bindings under std/dict, std/set and std/array: hashing, fixnum bit operations,
stencil vectors and persistent arrays.

The hash is seeded by REF_HASH_SEED. Dict iteration order is undefined (docs/std-surface.md), so
difftest.py runs a program under two seeds: when the outputs differ, the program depends on that
order and is not compared.
"""

import os
import struct

from values import (
    UNIT, Function, PArray, Record, StencilVector, Stuck, Tuple, Variant, dict_pairs,
    equal, from_pylist, is_bool, is_float, is_int, is_list, is_std, is_str, kind, to_pylist,
)

FIXNUM_MIN, FIXNUM_MAX = -(1 << 60), (1 << 60) - 1
HASH_MASK = (1 << 60) - 1
M64 = (1 << 64) - 1
SEED = int(os.environ.get("REF_HASH_SEED", "0"))


def mix(h, x):
    h = (h ^ (x & M64)) * 0x100000001B3 & M64
    h ^= h >> 29
    return (h * 0xBF58476D1CE4E5B9 + SEED) & M64


def tody_hash(v):
    if is_bool(v):
        return mix(1, int(v))
    if is_int(v):
        h = 2
        n = v
        while True:
            h = mix(h, n & M64)
            n >>= 64
            if n in (0, -1):
                return mix(h, n)
    if is_float(v):
        x = 0.0 if v == 0.0 else v
        return mix(3, struct.unpack("<Q", struct.pack("<d", x))[0])
    if is_str(v):
        h = 4
        for c in v:
            h = mix(h, ord(c))
        return mix(h, len(v))
    if v is UNIT:
        return 5
    if is_list(v):
        h = 6
        for x in to_pylist(v):
            h = mix(h, tody_hash(x))
        return h
    if type(v) is Tuple:
        h = 7
        for x in v.items:
            h = mix(h, tody_hash(x))
        return h
    if type(v) is Record:
        h = 8
        for name in sorted(v.fields):
            h = mix(mix(h, tody_hash(name)), tody_hash(v.fields[name]))
        return h
    if is_std(v, "dict", "Dict"):
        total = 9
        for k, x in dict_pairs(v):
            total = (total + mix(tody_hash(k), tody_hash(x))) & M64
        return total
    if type(v) is PArray:
        h = 10
        for x in v.items:
            h = mix(h, tody_hash(x))
        return h
    if type(v) is Variant:
        h = mix(11, tody_hash(v.name))
        for x in v.args:
            h = mix(h, tody_hash(x))
        return h
    if isinstance(v, Function):
        return mix(12, id(v))
    raise Stuck(f"hash of {kind(v)}")


def fixnum(name, *vs):
    for v in vs:
        if not is_int(v) or not FIXNUM_MIN <= v <= FIXNUM_MAX:
            raise Stuck(f"{name} expects a fixnum, got {kind(v) if not is_int(v) else v}")


def b_hash(p, v):
    return tody_hash(v) & HASH_MASK


def b_dict_equal(p, a, b):
    return equal(a, b)


def b_popcount32(p, n):
    fixnum("fxpopcount32", n)
    if not 0 <= n < (1 << 32):
        raise Stuck(f"fxpopcount32 of {n}")
    return bin(n).count("1")


def b_fxand(p, a, b):
    fixnum("fxand", a, b)
    return a & b


def b_fxior(p, a, b):
    fixnum("fxior", a, b)
    return a | b


def b_fxsll(p, n, bits):
    fixnum("fxsll", n, bits)
    r = n << bits
    if not 0 <= bits <= 60 or not FIXNUM_MIN <= r <= FIXNUM_MAX:
        raise Stuck(f"fxsll {n} by {bits} overflows a fixnum")
    return r


def b_fxsrl(p, n, bits):
    fixnum("fxsrl", n, bits)
    if n < 0 or not 0 <= bits <= 60:
        raise Stuck(f"fxsrl {n} by {bits}")
    return n >> bits


STENCIL_WIDTH = 58


def stencil_check(mask, name):
    if not is_int(mask) or not 0 <= mask < (1 << STENCIL_WIDTH):
        raise Stuck(f"{name}: mask {mask} out of range")


def b_stencil(p, mask, *vals):
    stencil_check(mask, "stencil-vector")
    if bin(mask).count("1") != len(vals):
        raise Stuck(f"stencil-vector mask {mask:b} with {len(vals)} values")
    return StencilVector(mask, vals)


def need_sv(v, name):
    if type(v) is not StencilVector:
        raise Stuck(f"{name} of {kind(v)}")


def b_stencil_mask(p, sv):
    need_sv(sv, "stencil-vector-mask")
    return sv.mask


def b_stencil_length(p, sv):
    need_sv(sv, "stencil-vector-length")
    return len(sv.items)


def b_stencil_ref(p, sv, i):
    need_sv(sv, "stencil-vector-ref")
    if not is_int(i) or not 0 <= i < len(sv.items):
        raise Stuck(f"stencil-vector-ref index {i} of {len(sv.items)}")
    return sv.items[i]


def b_stencil_update(p, sv, remove, add, *vals):
    need_sv(sv, "stencil-vector-update")
    stencil_check(remove, "stencil-vector-update")
    stencil_check(add, "stencil-vector-update")
    if remove & ~sv.mask:
        raise Stuck(f"stencil-vector-update removes bits {remove:b} not in {sv.mask:b}")
    kept = sv.mask & ~remove
    if add & kept:
        raise Stuck(f"stencil-vector-update adds bits {add:b} already in {kept:b}")
    if bin(add).count("1") != len(vals):
        raise Stuck(f"stencil-vector-update adds {bin(add).count('1')} bits with {len(vals)} values")
    old = iter(sv.items)
    new = iter(vals)
    items = []
    mask = kept | add
    for bit in range(STENCIL_WIDTH):
        b = 1 << bit
        if sv.mask & b:
            item = next(old)
            if kept & b:
                items.append(item)
        if add & b:
            items.append(next(new))
    return StencilVector(mask, items)


def b_build(p, pairs, mk_bitmap, mk_collision):
    size = [0]

    def same_key(entries):
        k = entries[0][1].items[0]
        return all(equal(e[1].items[0], k) for e in entries[1:])

    def collision(entries):
        kept = []
        for e in reversed(entries):
            if not any(equal(kv.items[0], e[1].items[0]) for kv in kept):
                kept.insert(0, e[1])
        size[0] += len(kept)
        return p.apply(mk_collision, [entries[0][0], from_pylist(kept)])

    def node(entries, shift):
        if shift >= 60:
            return collision(entries)
        buckets = [[] for _ in range(32)]
        for e in entries:
            buckets[(e[0] >> shift) & 31].append(e)
        dmask, data, nmask, kids = 0, [], 0, []
        for f in range(32):
            b = buckets[f]
            if not b:
                continue
            if same_key(b):
                size[0] += 1
                dmask |= 1 << f
                data.append(b[-1][1])
            else:
                nmask |= 1 << f
                kids.append(node(b, shift + 5))
        return p.apply(mk_bitmap, [StencilVector(dmask, data), StencilVector(nmask, kids)])

    kvs = to_pylist(pairs)
    for kv in kvs:
        if type(kv) is not Tuple or len(kv.items) != 2:
            raise Stuck(f"dict.from_list of {kind(kv)}")
    root = node([(tody_hash(kv.items[0]) & HASH_MASK, kv) for kv in kvs], 0)
    return Tuple([root, size[0]])


def need_array(v, name):
    if type(v) is not PArray:
        raise Stuck(f"{name} of {kind(v)}")
    return v.items


def array_index(items, i, name, end=False):
    if not is_int(i) or not 0 <= i < len(items) + (1 if end else 0):
        raise Stuck(f"{name} index {i} for length {len(items)}")


def b_array_from_list(p, xs):
    return PArray(to_pylist(xs))


def b_array_to_list(p, v):
    return from_pylist(list(need_array(v, "array.to_list")))


def b_array_length(p, v):
    return len(need_array(v, "array.length"))


def b_array_get(p, v, i):
    items = need_array(v, "array.get")
    array_index(items, i, "tody_array:get")
    return items[i]


def b_array_set(p, v, i, x):
    items = list(need_array(v, "array.set"))
    array_index(items, i, "tody_array:set")
    items[i] = x
    return PArray(items)


def b_array_push(p, v, x):
    return PArray(need_array(v, "array.push") + (x,))


def b_array_generate(p, n, f):
    if not is_int(n):
        raise Stuck(f"array.generate of {kind(n)}")
    return PArray([p.apply(f, [i]) for i in range(max(n, 0))])


def b_array_slice(p, v, a, b):
    items = need_array(v, "array.slice")
    array_index(items, a, "tody_array:slice", end=True)
    array_index(items, b, "tody_array:slice", end=True)
    return PArray(items[a:b] if b > a else ())


def b_array_append(p, a, b):
    return PArray(need_array(a, "array.append") + need_array(b, "array.append"))


def b_array_map(p, v, f):
    return PArray([p.apply(f, [x]) for x in need_array(v, "array.map")])


def b_array_fold(p, v, init, f):
    acc = init
    for x in need_array(v, "array.fold"):
        acc = p.apply(f, [acc, x])
    return acc


def array_out_of_range(p, i, n):
    p.panic("", f"array.set: index {i} out of range for an array of length {n}")


def wrapped_array(v, name):
    if not is_std(v, "array", "Array"):
        raise Stuck(f"{name} of {kind(v)}")
    return need_array(v.args[0], name)


def b_array_set_owned(p, v, i, x):
    items = list(wrapped_array(v, "array.set"))
    if not is_int(i):
        raise Stuck(f"array.set index of {kind(i)}")
    if not 0 <= i < len(items):
        array_out_of_range(p, i, len(items))
    items[i] = x
    return Variant(v.module, v.type, v.name, [PArray(items)])


def b_array_push_owned(p, v, x):
    items = wrapped_array(v, "array.push")
    return Variant(v.module, v.type, v.name, [PArray(items + (x,))])


def b_array_set_out_of_range(p, i, n):
    array_out_of_range(p, i, n)


BINDINGS = {
    "tody_dict:hash": (1, b_hash),
    "tody_dict:equal": (2, b_dict_equal),
    "tody_dict:build": (3, b_build),
    "fxpopcount32": (1, b_popcount32),
    "fxand": (2, b_fxand),
    "fxior": (2, b_fxior),
    "fxsll": (2, b_fxsll),
    "fxsrl": (2, b_fxsrl),
    "stencil-vector": (-1, b_stencil),
    "stencil-vector-mask": (1, b_stencil_mask),
    "stencil-vector-length": (1, b_stencil_length),
    "stencil-vector-ref": (2, b_stencil_ref),
    "stencil-vector-update": (-1, b_stencil_update),
    "tody_array:from_list": (1, b_array_from_list),
    "tody_array:to_list": (1, b_array_to_list),
    "tody_array:length": (1, b_array_length),
    "tody_array:get": (2, b_array_get),
    "tody_array:set": (3, b_array_set),
    "tody_array:push": (2, b_array_push),
    "tody_array:generate": (2, b_array_generate),
    "tody_array:slice": (3, b_array_slice),
    "tody_array:append": (2, b_array_append),
    "tody_array:map": (2, b_array_map),
    "tody_array:fold": (3, b_array_fold),
    "tody_array:set_owned": (3, b_array_set_owned),
    "tody_array:push_owned": (2, b_array_push_owned),
    "tody_array:set_out_of_range": (2, b_array_set_out_of_range),
}
