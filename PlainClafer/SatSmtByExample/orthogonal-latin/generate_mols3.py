"""Generate 3-MOLS Clafer models for SSBE 12.2.4 (MOLS3_par.py)."""
from __future__ import annotations

from pathlib import Path

# Published witnesses from upstream latin/MOLS_naive/3-MOLS7.txt and 3-MOLS8.txt
BOOK_3MOLS7 = (
    "0123456134506224506133506124406123556123406234501",
    "0641523120364523641503415206452036150364126152034",
    "0356241156240320135643624015413562052401366401352",
)

BOOK_3MOLS8 = (
    "0123456710765432270436513561207446507123534702166432170572156340",
    "0762135412507643213704653416570243256071560341276574321070412536",
    "0517643213042567245310763172465042613705502673416745012376305214",
)


def render_mols3(n: int, fixed: tuple[str, str, str] | None = None, comment: str = "") -> str:
    # Pair encoding a*n + b in [0, n^2 - 1] matches orthogonal-latin/arithmetic-*.cfr style.
    max_val = n * n
    lines = [
        f"//# OPTIONS --minint=0 --maxint={max_val}",
        f"// {comment}",
        "MOLS3",
        f"    a[{n}][{n}] -> integer",
        f"        [ this >= 0 && this <= {n - 1} ]",
        f"    b[{n}][{n}] -> integer",
        f"        [ this >= 0 && this <= {n - 1} ]",
        f"    c[{n}][{n}] -> integer",
        f"        [ this >= 0 && this <= {n - 1} ]",
        f"    ab[{n}][{n}] -> integer",
        f"    ac[{n}][{n}] -> integer",
        f"    bc[{n}][{n}] -> integer",
        f"    for r in 0..{n - 1}",
        f"        for col in 0..{n - 1}",
        f"            [ ab[r][col] = a[r][col] * {n} + b[r][col] ]",
        f"            [ ac[r][col] = a[r][col] * {n} + c[r][col] ]",
        f"            [ bc[r][col] = b[r][col] * {n} + c[r][col] ]",
        f"    for i in 0..{n - 1}",
        f"        [ #a[i][*].dref = {n} && #a[*][i].dref = {n} ]",
        f"        [ #b[i][*].dref = {n} && #b[*][i].dref = {n} ]",
        f"        [ #c[i][*].dref = {n} && #c[*][i].dref = {n} ]",
        f"    [ #ab[*][*].dref = {n * n} && #ac[*][*].dref = {n * n} && #bc[*][*].dref = {n * n} ]",
        f"    for i in 0..{n - 1}",
        "        [ a[0][i] = i && a[i][0] = i && b[i][0] = i && c[i][0] = i ]",
    ]
    if fixed is not None:
        for sq, s in zip(("a", "b", "c"), fixed):
            assert len(s) == n * n
            for r in range(n):
                for c in range(n):
                    lines.append(f"    [ {sq}[{r}][{c}] = {int(s[r * n + c])} ]")

    return "\n".join(lines) + "\n"


def generate_all(out_dir: Path | None = None) -> dict[str, str]:
    files = {
        "mols3-3-unsat.cfr": render_mols3(
            3, None, "SSBE 12.2.4: 3-MOLS(3) is UNSAT (at most n-1 = 2 MOLS exist for order 3)."
        ),
        "mols3-4.cfr": render_mols3(
            4, None, "SSBE 12.2.4 (MOLS3_par.py --size 4 --normalize): exact 2 normalized 3-MOLS(4) triples."
        ),
        "mols3-5.cfr": render_mols3(
            5, None, "SSBE 12.2.4 (MOLS3_par.py --size 5 --normalize): normalized 3-MOLS(5) synthesis."
        ),
        "mols3-7-book.cfr": render_mols3(
            7, BOOK_3MOLS7, "SSBE 12.2.4 (3-MOLS7.txt): verification of published order-7 3-MOLS witness."
        ),
        "mols3-8-book.cfr": render_mols3(
            8, BOOK_3MOLS8, "SSBE 12.2.4 (3-MOLS8.txt): verification of published order-8 3-MOLS witness."
        ),
    }
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, text in files.items():
            (out_dir / name).write_text(text)
    return files


if __name__ == "__main__":
    generate_all(Path(__file__).resolve().parent)
