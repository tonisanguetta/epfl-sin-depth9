"""Exhaustively compare the published, topologically ordered LUT netlist to EPFL sin.

Python 3.10+, standard library. A BLIF cover may contain either ON rows or OFF
rows. Unknown directives, undefined wires and unexpected interfaces are errors.
The candidate and reference are evaluated using different bit-plane layouts.
"""
import argparse
import gzip
from collections import Counter
from pathlib import Path

INPUTS = tuple(f"a[{i}]" for i in range(24))
OUTPUTS = tuple(f"sin[{i}]" for i in range(25))
PREFIXES = range(4096)
LOW_MASK = (1 << 4096) - 1
BLOCK_BITS = 16
BLOCK = 1 << BLOCK_BITS
BLOCK_MASK = (1 << BLOCK) - 1


def lines(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="ascii") as stream:
        pending = ""
        for line in stream:
            line = line.partition("#")[0].strip()
            if line.endswith("\\"):
                pending += line[:-1] + " "
            elif line or pending:
                yield (pending + line).split()
                pending = ""
        if pending:
            raise ValueError("Incomplete BLIF continuation")


def nodes(path, outputs=OUTPUTS):
    """Yield named LUTs with their cubes; validate a single combinational model."""
    driver = None
    seen = set()
    model = ended = False
    declarations = {}
    for fields in lines(path):
        head, *args = fields
        if ended:
            raise ValueError("Unexpected data after .end")
        if head.startswith("."):
            if driver is not None:
                yield driver, fan, cover, polarity
                driver = None
            if head == ".model" and not model and len(args) == 1:
                model = True
            elif head in (".inputs", ".outputs") and model and head not in declarations:
                expected = INPUTS if head == ".inputs" else outputs
                if len(args) != len(expected) or set(args) != set(expected):
                    raise ValueError(f"Wrong interface in {path}: {head}")
                declarations[head] = args
                if head == ".inputs":
                    seen.update(args)
            elif head == ".names" and args and model and len(declarations) == 2:
                *fan, driver = args
                if driver in seen or not set(fan).issubset(seen):
                    raise ValueError(f"Duplicate driver or forward/undefined input at {driver}")
                if len(fan) > 6:
                    raise ValueError(f"More than six inputs at {driver}")
                seen.add(driver)
                cover, polarity = [], None
            elif head == ".end" and not args and model:
                ended = True
            else:
                raise ValueError(f"Unsupported or misplaced directive: {head}")
        else:
            if driver is None or len(fields) != (2 if fan else 1):
                raise ValueError("Malformed BLIF cover")
            cube, bit = (head, args[0]) if fan else ("", head)
            if len(cube) != len(fan) or any(c not in "01-" for c in cube):
                raise ValueError(f"Invalid pattern at {driver}")
            if bit not in ("0", "1") or polarity not in (None, bit):
                raise ValueError(f"Invalid or mixed cover at {driver}")
            polarity = bit
            cover.append(tuple((i, c == "1") for i, c in enumerate(cube) if c != "-"))
    if not ended or len(declarations) != 2 or not set(outputs).issubset(seen):
        raise ValueError("Incomplete model")


def input_plane(index, width):
    run = 1 << index
    return ((1 << width) - 1) // ((1 << run) + 1) << run


def dense_cube(inputs, cube, mask):
    value = mask
    for index, positive in cube:
        wire = inputs[index]
        value &= wire if positive else ~wire
    return value


def dense_lut(inputs, cover, polarity, mask):
    value = 0
    for cube in cover:
        value |= dense_cube(inputs, cube, mask)
    return mask ^ value if polarity == "0" else value


def sparse_lut(inputs, cover, polarity):
    # An integer repeats over every prefix. A dict contains only nonzero planes.
    result = {}
    for cube in cover:
        local = [(i, sign) for i, sign in cube if isinstance(inputs[i], int)]
        common = dense_cube(inputs, local, LOW_MASK)
        if not common:
            continue
        varying = [(inputs[i], sign) for i, sign in cube if isinstance(inputs[i], dict)]
        # A positive literal with no entry forces the AND to zero.
        candidates = min((d for d, sign in varying if sign), key=len, default=PREFIXES)
        for prefix in candidates:
            value = common
            for d, sign in varying:
                wire = d.get(prefix, 0)
                value &= wire if sign else ~wire
            if value:
                result[prefix] = result.get(prefix, 0) | value
    if polarity == "0":
        return {p: LOW_MASK ^ result.get(p, 0) for p in PREFIXES
                if result.get(p, 0) != LOW_MASK}
    return result


def candidate_outputs(path, outputs=OUTPUTS):
    wires = {name: input_plane(i, 4096) if i < 12 else
             {p: LOW_MASK for p in PREFIXES if p & (1 << (i - 12))}
             for i, name in enumerate(INPUTS)}
    levels = dict.fromkeys(INPUTS, 0)
    arity = Counter()
    for name, fan, cover, polarity in nodes(path, outputs):
        values = [wires[n] for n in fan]
        if all(isinstance(v, int) for v in values):
            wires[name] = dense_lut(values, cover, polarity, LOW_MASK)
        else:
            wires[name] = sparse_lut(values, cover, polarity)
        levels[name] = 1 + max((levels[n] for n in fan), default=-1)
        arity[len(fan)] += 1
    print("LUTs:", sum(arity.values()), "maximum fan-in:", max(arity),
          "depth:", max(levels[n] for n in outputs), flush=True)
    print("Output depths:", sorted(Counter(levels[n] for n in outputs).items()), flush=True)
    return [wires[n] for n in outputs]


def check(candidate, reference):
    actual = candidate_outputs(candidate)
    # Read the independent reference once. Its small size permits dense evaluation.
    index = {name: i for i, name in enumerate(INPUTS)}
    circuit = []
    for name, fan, cover, polarity in nodes(reference):
        circuit.append(([index[n] for n in fan], cover, polarity))
        index[name] = len(index)
    outputs = [index[n] for n in OUTPUTS]
    low = [input_plane(i, BLOCK) for i in range(BLOCK_BITS)]
    mismatches = 0
    first = None
    for start in range(0, 1 << 24, BLOCK):
        values = low + [BLOCK_MASK if start & (1 << i) else 0 for i in range(BLOCK_BITS, 24)]
        for fan, cover, polarity in circuit:
            values.append(dense_lut([values[i] for i in fan], cover, polarity, BLOCK_MASK))
        for out, node in enumerate(outputs):
            planes = actual[out]
            packed = 0
            for offset in range(BLOCK // 4096):
                plane = planes if isinstance(planes, int) else planes.get(start // 4096 + offset, 0)
                packed |= plane << (4096 * offset)
            diff = packed ^ values[node]
            if diff and first is None:
                first = (start + (diff & -diff).bit_length() - 1, OUTPUTS[out])
            mismatches += diff.bit_count()
    print(f"Inputs: {1 << 24}, outputs: {len(OUTPUTS)}, mismatching bits: {mismatches}")
    if first:
        print("First recorded counterexample (input, output):", first)
    return mismatches


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("reference", type=Path)
    args = parser.parse_args()
    raise SystemExit(1 if check(args.candidate, args.reference) else 0)
