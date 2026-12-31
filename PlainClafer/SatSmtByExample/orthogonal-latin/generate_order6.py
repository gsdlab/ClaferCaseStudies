"""Generate normalized 2-MOLS(6) (Euler's thirty-six officers, SSBE 12.2.3) Clafer models."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _load_mols_gen():
    spec = importlib.util.spec_from_file_location("_orthogonal_latin_generate", ROOT / "generate.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


mols_gen = _load_mols_gen()


def consistency_model() -> str:
    # A satisfiable normalized single order-6 Latin square + independent normalized mate
    # (dropping only the orthogonality constraint #PairCode.dref = 36) to confirm the
    # base declarations and normalization have no accidental contradiction.
    base = mols_gen.arithmetic(6)
    base_no_ortho = base.replace("[ #PairCode.dref = 36 ]\n", "// Orthogonality omitted for consistency check.\n")
    return base_no_ortho + mols_gen.normalization(6, "arithmetic")


def generated() -> dict[str, str]:
    return {
        "arithmetic-6.cfr": mols_gen.arithmetic(6),
        "arithmetic-6-normalized.cfr": "//# OPTIONS --import=arithmetic-6.cfr\n" + mols_gen.normalization(6, "arithmetic"),
        "arithmetic-6-consistency.cfr": consistency_model(),
    }


if __name__ == "__main__":
    for name, text in generated().items():
        (ROOT / name).write_text(text)
    print(f"Generated {len(generated())} order-6 MOLS files in {ROOT}")
