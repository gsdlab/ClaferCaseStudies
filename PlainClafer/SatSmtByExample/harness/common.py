"""Common paths, validation helpers, and JSON element helpers."""
from pathlib import Path

STUDY_ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def named(elements, message='Repeated declaration'):
    result = {element['ident']: element for element in elements}
    require(len(result) == len(elements), message)
    return result


def bv_val(elems, name, width=None):
    """Extract an unsigned integer from a Clafer JSON bitvector element."""
    require(name in elems, f'Missing bitvector element {name}')
    node = elems[name]
    require(not node.get('elements'), f'Bitvector element {name} has unexpected children')
    val = node.get('value')
    require(isinstance(val, dict) and val.get('type') == 'bv', f'Expected bv value for {name}, got {val!r}')
    w = val.get('width')
    require(type(w) is int and w >= 1, f'Invalid bitvector width for {name}: {w!r}')
    if width is not None:
        require(w == width, f'Expected bv{width} for {name}, got bv{w}')
    raw = val.get('unsigned')
    require(isinstance(raw, str) and raw.isdigit(), f'Invalid unsigned value for {name}: {raw!r}')
    n = int(raw)
    require(0 <= n < (1 << w), f'Bitvector value out of range for bv{w}: {n}')
    return n
