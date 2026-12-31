"""Generate Clafer models for SSBE §14.4 (GCD and LCM via MaxSMT optimization)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def models() -> dict[str, str]:
    return {
        # §14.4.1 GCD(14, 8) = 2
        "gcd-14-8-base.cfr": (
            "//# OPTIONS --minint=0 --maxint=20\n"
            "// SSBE 14.4.1: common divisors of 14 and 8 (x * g = 14, y * g = 8).\n"
            "Problem\n"
            "  x -> integer\n"
            "  y -> integer\n"
            "  g -> integer\n"
            "  [ g >= 1 && g <= 14 ]\n"
            "  [ x >= 1 && x <= 14 ]\n"
            "  [ y >= 1 && y <= 8 ]\n"
            "  [ x * g = 14 && y * g = 8 ]\n"
        ),
        "gcd-14-8-feasible.cfr": "//# OPTIONS --import=gcd-14-8-base.cfr\n",
        "gcd-14-8-optimize.cfr": (
            "//# OPTIONS --import=gcd-14-8-base.cfr\n"
            "<< maximize Problem.g >>\n"
        ),
        "gcd-14-8-above2-unsat.cfr": (
            "//# OPTIONS --import=gcd-14-8-base.cfr\n"
            "[ Problem.g > 2 ]\n"
        ),
        # §14.4.1 GCD(300, 333, 900) = 3
        "gcd-300-base.cfr": (
            "//# OPTIONS --minint=0 --maxint=1000\n"
            "// SSBE 14.4.1: common divisors of 300, 333, 900.\n"
            "Problem\n"
            "  x -> integer\n"
            "  y -> integer\n"
            "  z -> integer\n"
            "  g -> integer\n"
            "  [ g >= 1 && g <= 300 ]\n"
            "  [ x >= 1 && x <= 300 ]\n"
            "  [ y >= 1 && y <= 333 ]\n"
            "  [ z >= 1 && z <= 900 ]\n"
            "  [ x * g = 300 && y * g = 333 && z * g = 900 ]\n"
        ),
        "gcd-300-feasible.cfr": "//# OPTIONS --import=gcd-300-base.cfr\n",
        "gcd-300-optimize.cfr": (
            "//# OPTIONS --import=gcd-300-base.cfr\n"
            "<< maximize Problem.g >>\n"
        ),
        "gcd-300-above3-unsat.cfr": (
            "//# OPTIONS --import=gcd-300-base.cfr\n"
            "[ Problem.g > 3 ]\n"
        ),
        # §14.4.2 LCM(4, 6) = 12 (book multiplicative form: 4*x = lcm, 6*y = lcm)
        "lcm-4-6-base.cfr": (
            "//# OPTIONS --minint=0 --maxint=60\n"
            "// SSBE 14.4.2: common positive multiples of 4 and 6 (4*x = 6*y = lcm).\n"
            "Problem\n"
            "  x -> integer\n"
            "  y -> integer\n"
            "  lcm -> integer\n"
            "  [ lcm >= 1 && lcm <= 60 ]\n"
            "  [ x >= 1 && x <= 15 ]\n"
            "  [ y >= 1 && y <= 10 ]\n"
            "  [ 4 * x = lcm && 6 * y = lcm ]\n"
        ),
        "lcm-4-6-feasible.cfr": "//# OPTIONS --import=lcm-4-6-base.cfr\n",
        "lcm-4-6-optimize.cfr": (
            "//# OPTIONS --import=lcm-4-6-base.cfr\n"
            "<< minimize Problem.lcm >>\n"
        ),
        "lcm-4-6-below12-unsat.cfr": (
            "//# OPTIONS --import=lcm-4-6-base.cfr\n"
            "[ Problem.lcm < 12 ]\n"
        ),
        # §14.4.2 alternative modulo formulation (lcm % 4 = 0 && lcm % 6 = 0)
        "lcm-4-6-mod-optimize.cfr": (
            "//# OPTIONS --minint=0 --maxint=60\n"
            "// SSBE 14.4.2 alternative: divisibility via modulo.\n"
            "Problem\n"
            "  lcm -> integer\n"
            "  [ lcm >= 1 && lcm <= 60 ]\n"
            "  [ lcm % 4 = 0 && lcm % 6 = 0 ]\n"
            "<< minimize Problem.lcm >>\n"
        ),
    }


def main() -> None:
    generated = models()
    for name, content in generated.items():
        (ROOT / name).write_text(content)
    print(f"Generated {len(generated)} Chapter 14 GCD/LCM Clafer files.")


if __name__ == "__main__":
    main()
