"""Reproduce the one-bit negative control and the generator regression test."""
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from verify_sin import INPUTS, OUTPUTS, check

ROOT = Path(__file__).resolve().parent


def negative_reference(path):
    """Flip sin[7] at exactly one input; preserve its original internal fan-out."""
    original = (ROOT / "reference/sin.blif").read_text(encoding="ascii")
    header, logic = original.split(".names", 1)
    logic = logic.rstrip()
    if not logic.endswith(".end"):
        raise ValueError("Expected a complete reference")
    logic = logic[:-4].replace("sin[7]", "original_bit7")
    extra = []
    for group in range(4):
        indices = range(6 * group, 6 * group + 6)
        pins = " ".join(INPUTS[i] for i in indices)
        pattern = "".join(str((0xA35C71 >> i) & 1) for i in indices)
        extra.extend([f".names {pins} match{group}", f"{pattern} 1"])
    extra.extend([".names match0 match1 match2 match3 selected", "1111 1",
                  ".names original_bit7 selected sin[7]", "10 1", "01 1", ".end"])
    path.write_text(header + ".names" + logic + "\n".join(extra) + "\n", encoding="ascii")


def generator_regression(folder):
    import numpy as np

    words = np.zeros((len(OUTPUTS), 1 << 18), dtype=np.uint64)
    one = np.iinfo(np.uint64).max
    lines = [".model edge", ".inputs " + " ".join(INPUTS), ".outputs " + " ".join(OUTPUTS)]
    for index, output in enumerate(OUTPUTS):
        case = index % 5
        if case == 0:
            lines.append(f".names {output}")
        elif case == 1:
            lines.extend([f".names {output}", "1"])
            words[index] = one
        elif case == 2:
            lines.extend([f".names a[23] {output}", "1 1"])
            words[index, 1 << 17:] = one
        elif case == 3:
            lines.extend([f".names a[23] {output}", "0 1"])
            words[index, :1 << 17] = one
        else:
            lines.extend([f".names a[0] {output}", "1 1"])
            words[index] = 0xAAAAAAAAAAAAAAAA
    truth, reference, candidate = (folder / f for f in ("edge.npy", "edge_ref.blif", "edge.blif"))
    np.save(truth, words)
    reference.write_text("\n".join(lines + [".end", ""]), encoding="ascii")
    subprocess.run([sys.executable, str(ROOT / "build9.py"), "9", str(candidate), str(truth)], check=True)
    return check(candidate, reference) == 0


if __name__ == "__main__":
    with TemporaryDirectory() as temp:
        directory = Path(temp)
        negative = directory / "negative.blif"
        negative_reference(negative)
        if check(ROOT / "sin_depth9.blif.gz", negative) != 1:
            raise SystemExit("The negative control should differ at exactly one output bit")
        if not generator_regression(directory):
            raise SystemExit("Generator regression failed")
        print("Both controls passed.")
