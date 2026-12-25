"""Generate Chapter 9.1.1 (Europe map coloring MaxSMT: max/min red countries) Clafer models."""
from __future__ import annotations

from pathlib import Path

# Exact 45-country Europe adjacency graph from color/map/2_max_red.py & 2_min_red.py
BORDERS: dict[str, list[str]] = {
    "Albania": ["Greece", "Kosovo", "Macedonia", "Montenegro"],
    "Andorra": ["France", "Spain"],
    "Austria": ["CzechRepublic", "Germany", "Hungary", "Italy", "Liechtenstein", "Slovakia", "Slovenia", "Switzerland"],
    "Belarus": ["Latvia", "Lithuania", "Poland", "Ukraine"],
    "Belgium": ["France", "Germany", "Luxembourg", "Netherlands"],
    "BosniaHerzegovina": ["Croatia", "Montenegro", "Serbia"],
    "Bulgaria": ["Greece", "Macedonia", "Romania", "Serbia"],
    "Croatia": ["BosniaHerzegovina", "Hungary", "Montenegro", "Serbia", "Slovenia"],
    "Cyprus": [],
    "CzechRepublic": ["Austria", "Germany", "Poland", "Slovakia"],
    "Denmark": ["Germany"],
    "Estonia": ["Latvia"],
    "Finland": ["Norway", "Sweden"],
    "France": ["Andorra", "Belgium", "Germany", "Italy", "Luxembourg", "Monaco", "Spain", "Switzerland"],
    "Germany": ["Austria", "Belgium", "CzechRepublic", "Denmark", "France", "Luxembourg", "Netherlands", "Poland", "Switzerland"],
    "Greece": ["Albania", "Bulgaria", "Macedonia"],
    "Hungary": ["Austria", "Croatia", "Romania", "Serbia", "Slovakia", "Slovenia", "Ukraine"],
    "Iceland": [],
    "Ireland": ["UnitedKingdom"],
    "Italy": ["Austria", "France", "SanMarino", "Slovenia", "Switzerland", "VaticanCity"],
    "Kosovo": ["Albania", "Macedonia", "Montenegro", "Serbia"],
    "Latvia": ["Belarus", "Estonia", "Lithuania"],
    "Liechtenstein": ["Austria", "Switzerland"],
    "Lithuania": ["Belarus", "Latvia", "Poland"],
    "Luxembourg": ["Belgium", "France", "Germany"],
    "Macedonia": ["Albania", "Bulgaria", "Greece", "Kosovo", "Serbia"],
    "Malta": [],
    "Moldova": ["Romania", "Ukraine"],
    "Monaco": ["France"],
    "Montenegro": ["Albania", "BosniaHerzegovina", "Croatia", "Kosovo", "Serbia"],
    "Netherlands": ["Belgium", "Germany"],
    "Norway": ["Finland", "Sweden"],
    "Poland": ["Belarus", "CzechRepublic", "Germany", "Lithuania", "Slovakia", "Ukraine"],
    "Portugal": ["Spain"],
    "Romania": ["Bulgaria", "Hungary", "Moldova", "Serbia", "Ukraine"],
    "SanMarino": ["Italy"],
    "Serbia": ["BosniaHerzegovina", "Bulgaria", "Croatia", "Hungary", "Kosovo", "Macedonia", "Montenegro", "Romania"],
    "Slovakia": ["Austria", "CzechRepublic", "Hungary", "Poland", "Ukraine"],
    "Slovenia": ["Austria", "Croatia", "Hungary", "Italy"],
    "Spain": ["Andorra", "France", "Portugal"],
    "Sweden": ["Finland", "Norway"],
    "Switzerland": ["Austria", "France", "Germany", "Italy", "Liechtenstein"],
    "Ukraine": ["Belarus", "Hungary", "Moldova", "Poland", "Romania", "Slovakia"],
    "UnitedKingdom": ["Ireland"],
    "VaticanCity": ["Italy"],
}

COUNTRIES = list(BORDERS.keys())


def _undirected_edges() -> list[tuple[str, str]]:
    edges = set()
    for a, nbrs in BORDERS.items():
        for b in nbrs:
            u, v = (a, b) if a < b else (b, a)
            edges.add((u, v))
    return sorted(edges)


def _render_base(comment: str) -> list[str]:
    lines = [
        f"// {comment}",
        "abstract RedMark",
        "Europe",
    ]
    for c in COUNTRIES:
        lines.extend([
            f"    xor {c}",
            "        red : RedMark",
            "        green",
            "        blue",
            "        yellow",
        ])
    for u, v in _undirected_edges():
        lines.append(
            f"    [ !({u}.red && {v}.red) && !({u}.green && {v}.green) && "
            f"!({u}.blue && {v}.blue) && !({u}.yellow && {v}.yellow) ]"
        )
    return lines


def render_max_red() -> str:
    lines = _render_base("SSBE 9.1.1 (color/map/2_max_red.py): 4-color Europe maximizing red countries (opt = 22).")
    lines.append("<< maximize #RedMark >>")
    return "\n".join(lines) + "\n"


def render_min_red() -> str:
    lines = _render_base("SSBE 9.1.1 (color/map/2_min_red.py): 4-color Europe minimizing red countries (opt = 3).")
    lines.append("<< minimize #RedMark >>")
    return "\n".join(lines) + "\n"


def render_decision(op: str, k: int, comment: str) -> str:
    lines = [
        "//# OPTIONS --minint=0 --maxint=45",
        *_render_base(comment),
        f"    [ #RedMark {op} {k} ]",
    ]
    return "\n".join(lines) + "\n"


def generate_all(out_dir: Path | None = None) -> dict[str, str]:
    files = {
        "europe-max-red.cfr": render_max_red(),
        "europe-min-red.cfr": render_min_red(),
        "europe-red-ge22.cfr": render_decision(">=", 22, "SSBE 9.1.1 decision witness: 22 red countries achievable (SAT)."),
        "europe-red-ge23-unsat.cfr": render_decision(">=", 23, "SSBE 9.1.1 decision proof: 23 red countries impossible (UNSAT)."),
        "europe-red-le3.cfr": render_decision("<=", 3, "SSBE 9.1.1 decision witness: 3 red countries achievable (SAT)."),
        "europe-red-le2-unsat.cfr": render_decision("<=", 2, "SSBE 9.1.1 decision proof: <=2 red countries impossible (UNSAT)."),
    }
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, text in files.items():
            (out_dir / name).write_text(text)
    return files


if __name__ == "__main__":
    generate_all(Path(__file__).resolve().parent)
