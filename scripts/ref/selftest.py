"""Checks of the reference interpreter's own rules, against values SPEC.md states.

    python3 -I scripts/ref/selftest.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from interp import decode_string, parse_int  # noqa: E402
from prims import trunc_div, trunc_mod  # noqa: E402
from values import NIL, Cons, Record, Stuck, Tuple, Variant, equal, show, show_float  # noqa: E402

CHECKS = [
    ("Int division truncates toward zero", trunc_div(-7, 2), -3),
    ("the remainder takes the sign of the dividend", trunc_mod(-7, 2), -1),
    ("the remainder of a negative divisor", trunc_mod(7, -2), 1),
    ("a Float with an integral value keeps a decimal point", show_float(5.0), "5.0"),
    ("a small Float is positional down to 0.001", show_float(0.001), "0.001"),
    ("a Float below 0.001 has an exponent", show_float(2.5e-4), "2.5e-4"),
    ("a Float below 1e10 is positional", show_float(1234567890.0), "1234567890.0"),
    ("a Float from 1e10 has an exponent", show_float(1e10), "1.0e10"),
    ("a subnormal Float shows as a plain literal", show_float(5e-324), "5.0e-324"),
    ("negative zero keeps its sign", show_float(-0.0), "-0.0"),
    ("a String shows as is at the top level", show("a\nb"), "a\nb"),
    ("a nested String is quoted and escaped", show(Cons("a\"\\\n\t\r", NIL)), '["a\\"\\\\\\n\\t\\r"]'),
    ("record fields show sorted by name", show(Record({"y": 1, "x": "s"})), '{x: "s", y: 1}'),
    ("a constructor shows its fields by position", show(Variant("", "T", "N", [1, Tuple([2, 3])])), "N(1, (2, 3))"),
    ("a nullary constructor shows its name", show(Variant("", "T", "L", [])), "L"),
    ("== compares lists structurally", equal(Cons(1, NIL), Cons(1, NIL)), True),
    ("nan is not equal to itself", equal(float("nan"), float("nan")), False),
    ("escapes in a literal are decoded", decode_string(r"a\n\t\"\\\#{}"), 'a\n\t"\\#{}'),
    ("a 0o literal is octal", parse_int("0o17"), 15),
    ("a 0x literal is hexadecimal", parse_int("0xff"), 255),
]


def main():
    failed = 0
    for name, got, want in CHECKS:
        if got != want:
            failed += 1
            print(f"FAIL {name}: got {got!r}, expected {want!r}")
    try:
        equal(1, "a")
        failed += 1
        print("FAIL == between an Int and a String is stuck")
    except Stuck:
        pass
    print(f"ref selftest: {len(CHECKS) + 1 - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
