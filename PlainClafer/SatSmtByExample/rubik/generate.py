"""Generate Rubik's Cube 2x2x2 (SSBE 8.5.2, 8.6.1) and 3x3x3 one-face (SSBE 8.7) Clafer models."""
from __future__ import annotations

from pathlib import Path

MOVE_NAMES = [
    "FCW", "FCCW", "UCW", "UCCW", "DCW", "DCCW",
    "RCW", "RCCW", "LCW", "LCCW", "BCW", "BCCW",
    "FH", "UH", "DH", "RH", "LH", "BH",
]

COLOR_MAP = {"W": 0, "G": 1, "B": 2, "O": 3, "R": 4, "Y": 5}

# Exact 2x2x2 facelet index tables from rubik2/failed_SMT/rubik2_z3.py
# Faces: 0=F, 1=U, 2=D, 3=R, 4=L, 5=B; 4 facelets per face.
def _rot2(s, move):
    F, U, D, R, L, B = 0, 1, 2, 3, 4, 5
    if move == "FCW":
        return [[s[F][2], s[F][0], s[F][3], s[F][1]],
                [s[U][0], s[U][1], s[L][3], s[L][1]],
                [s[R][2], s[R][0], s[D][2], s[D][3]],
                [s[U][2], s[R][1], s[U][3], s[R][3]],
                [s[L][0], s[D][0], s[L][2], s[D][1]],
                [s[B][0], s[B][1], s[B][2], s[B][3]]]
    if move == "FH":
        return [[s[F][3], s[F][2], s[F][1], s[F][0]],
                [s[U][0], s[U][1], s[D][1], s[D][0]],
                [s[U][3], s[U][2], s[D][2], s[D][3]],
                [s[L][3], s[R][1], s[L][1], s[R][3]],
                [s[L][0], s[R][2], s[L][2], s[R][0]],
                [s[B][0], s[B][1], s[B][2], s[B][3]]]
    if move == "FCCW":
        return [[s[F][1], s[F][3], s[F][0], s[F][2]],
                [s[U][0], s[U][1], s[R][0], s[R][2]],
                [s[L][1], s[L][3], s[D][2], s[D][3]],
                [s[D][1], s[R][1], s[D][0], s[R][3]],
                [s[L][0], s[U][3], s[L][2], s[U][2]],
                [s[B][0], s[B][1], s[B][2], s[B][3]]]
    if move == "UCW":
        return [[s[R][0], s[R][1], s[F][2], s[F][3]],
                [s[U][2], s[U][0], s[U][3], s[U][1]],
                [s[D][0], s[D][1], s[D][2], s[D][3]],
                [s[B][0], s[B][1], s[R][2], s[R][3]],
                [s[F][0], s[F][1], s[L][2], s[L][3]],
                [s[L][0], s[L][1], s[B][2], s[B][3]]]
    if move == "UH":
        return [[s[B][0], s[B][1], s[F][2], s[F][3]],
                [s[U][3], s[U][2], s[U][1], s[U][0]],
                [s[D][0], s[D][1], s[D][2], s[D][3]],
                [s[L][0], s[L][1], s[R][2], s[R][3]],
                [s[R][0], s[R][1], s[L][2], s[L][3]],
                [s[F][0], s[F][1], s[B][2], s[B][3]]]
    if move == "UCCW":
        return [[s[L][0], s[L][1], s[F][2], s[F][3]],
                [s[U][1], s[U][3], s[U][0], s[U][2]],
                [s[D][0], s[D][1], s[D][2], s[D][3]],
                [s[F][0], s[F][1], s[R][2], s[R][3]],
                [s[B][0], s[B][1], s[L][2], s[L][3]],
                [s[R][0], s[R][1], s[B][2], s[B][3]]]
    if move == "DCW":
        return [[s[F][0], s[F][1], s[L][2], s[L][3]],
                [s[U][0], s[U][1], s[U][2], s[U][3]],
                [s[D][2], s[D][0], s[D][3], s[D][1]],
                [s[R][0], s[R][1], s[F][2], s[F][3]],
                [s[L][0], s[L][1], s[B][2], s[B][3]],
                [s[B][0], s[B][1], s[R][2], s[R][3]]]
    if move == "DH":
        return [[s[F][0], s[F][1], s[B][2], s[B][3]],
                [s[U][0], s[U][1], s[U][2], s[U][3]],
                [s[D][3], s[D][2], s[D][1], s[D][0]],
                [s[R][0], s[R][1], s[L][2], s[L][3]],
                [s[L][0], s[L][1], s[R][2], s[R][3]],
                [s[B][0], s[B][1], s[F][2], s[F][3]]]
    if move == "DCCW":
        return [[s[F][0], s[F][1], s[R][2], s[R][3]],
                [s[U][0], s[U][1], s[U][2], s[U][3]],
                [s[D][1], s[D][3], s[D][0], s[D][2]],
                [s[R][0], s[R][1], s[B][2], s[B][3]],
                [s[L][0], s[L][1], s[F][2], s[F][3]],
                [s[B][0], s[B][1], s[L][2], s[L][3]]]
    if move == "RCW":
        return [[s[F][0], s[D][1], s[F][2], s[D][3]],
                [s[U][0], s[F][1], s[U][2], s[F][3]],
                [s[D][0], s[B][2], s[D][2], s[B][0]],
                [s[R][2], s[R][0], s[R][3], s[R][1]],
                [s[L][0], s[L][1], s[L][2], s[L][3]],
                [s[U][3], s[B][1], s[U][1], s[B][3]]]
    if move == "RH":
        return [[s[F][0], s[B][2], s[F][2], s[B][0]],
                [s[U][0], s[D][1], s[U][2], s[D][3]],
                [s[D][0], s[U][1], s[D][2], s[U][3]],
                [s[R][3], s[R][2], s[R][1], s[R][0]],
                [s[L][0], s[L][1], s[L][2], s[L][3]],
                [s[F][3], s[B][1], s[F][1], s[B][3]]]
    if move == "RCCW":
        return [[s[F][0], s[U][1], s[F][2], s[U][3]],
                [s[U][0], s[B][2], s[U][2], s[B][0]],
                [s[D][0], s[F][1], s[D][2], s[F][3]],
                [s[R][1], s[R][3], s[R][0], s[R][2]],
                [s[L][0], s[L][1], s[L][2], s[L][3]],
                [s[D][3], s[B][1], s[D][1], s[B][3]]]
    if move == "LCW":
        return [[s[U][0], s[F][1], s[U][2], s[F][3]],
                [s[B][3], s[U][1], s[B][1], s[U][3]],
                [s[F][0], s[D][1], s[F][2], s[D][3]],
                [s[R][0], s[R][1], s[R][2], s[R][3]],
                [s[L][2], s[L][0], s[L][3], s[L][1]],
                [s[B][0], s[D][2], s[B][2], s[D][0]]]
    if move == "LH":
        return [[s[B][3], s[F][1], s[B][1], s[F][3]],
                [s[D][0], s[U][1], s[D][2], s[U][3]],
                [s[U][0], s[D][1], s[U][2], s[D][3]],
                [s[R][0], s[R][1], s[R][2], s[R][3]],
                [s[L][3], s[L][2], s[L][1], s[L][0]],
                [s[B][0], s[F][2], s[B][2], s[F][0]]]
    if move == "LCCW":
        return [[s[D][0], s[F][1], s[D][2], s[F][3]],
                [s[F][0], s[U][1], s[F][2], s[U][3]],
                [s[B][3], s[D][1], s[B][1], s[D][3]],
                [s[R][0], s[R][1], s[R][2], s[R][3]],
                [s[L][1], s[L][3], s[L][0], s[L][2]],
                [s[B][0], s[U][2], s[B][2], s[U][0]]]
    if move == "BCW":
        return [[s[F][0], s[F][1], s[F][2], s[F][3]],
                [s[R][1], s[R][3], s[U][2], s[U][3]],
                [s[D][0], s[D][1], s[L][0], s[L][2]],
                [s[R][0], s[D][3], s[R][2], s[D][2]],
                [s[U][1], s[L][1], s[U][0], s[L][3]],
                [s[B][2], s[B][0], s[B][3], s[B][1]]]
    if move == "BH":
        return [[s[F][0], s[F][1], s[F][2], s[F][3]],
                [s[D][3], s[D][2], s[U][2], s[U][3]],
                [s[D][0], s[D][1], s[U][1], s[U][0]],
                [s[R][0], s[L][2], s[R][2], s[L][0]],
                [s[R][3], s[L][1], s[R][1], s[L][3]],
                [s[B][3], s[B][2], s[B][1], s[B][0]]]
    if move == "BCCW":
        return [[s[F][0], s[F][1], s[F][2], s[F][3]],
                [s[L][2], s[L][0], s[U][2], s[U][3]],
                [s[D][0], s[D][1], s[R][3], s[R][1]],
                [s[R][0], s[U][0], s[R][2], s[U][1]],
                [s[D][2], s[L][1], s[D][3], s[L][3]],
                [s[B][1], s[B][3], s[B][0], s[B][2]]]
    raise ValueError(move)


# Exact 3x3x3 facelet index tables from rubik3/one_face_SMT/rubik3_z3.py
def _rot3(s, move):
    if move == "FCW":
        return [[s[0][6], s[0][3], s[0][0], s[0][7], s[0][4], s[0][1], s[0][8], s[0][5], s[0][2]],
                [s[1][0], s[1][1], s[1][2], s[1][3], s[1][4], s[1][5], s[4][8], s[4][5], s[4][2]],
                [s[3][6], s[3][3], s[3][0], s[2][3], s[2][4], s[2][5], s[2][6], s[2][7], s[2][8]],
                [s[1][6], s[3][1], s[3][2], s[1][7], s[3][4], s[3][5], s[1][8], s[3][7], s[3][8]],
                [s[4][0], s[4][1], s[2][0], s[4][3], s[4][4], s[2][1], s[4][6], s[4][7], s[2][2]],
                list(s[5])]
    if move == "FH":
        return [[s[0][8], s[0][7], s[0][6], s[0][5], s[0][4], s[0][3], s[0][2], s[0][1], s[0][0]],
                [s[1][0], s[1][1], s[1][2], s[1][3], s[1][4], s[1][5], s[2][2], s[2][1], s[2][0]],
                [s[1][8], s[1][7], s[1][6], s[2][3], s[2][4], s[2][5], s[2][6], s[2][7], s[2][8]],
                [s[4][8], s[3][1], s[3][2], s[4][5], s[3][4], s[3][5], s[4][2], s[3][7], s[3][8]],
                [s[4][0], s[4][1], s[3][6], s[4][3], s[4][4], s[3][3], s[4][6], s[4][7], s[3][0]],
                list(s[5])]
    if move == "FCCW":
        return [[s[0][2], s[0][5], s[0][8], s[0][1], s[0][4], s[0][7], s[0][0], s[0][3], s[0][6]],
                [s[1][0], s[1][1], s[1][2], s[1][3], s[1][4], s[1][5], s[3][0], s[3][3], s[3][6]],
                [s[4][2], s[4][5], s[4][8], s[2][3], s[2][4], s[2][5], s[2][6], s[2][7], s[2][8]],
                [s[2][2], s[3][1], s[3][2], s[2][1], s[3][4], s[3][5], s[2][0], s[3][7], s[3][8]],
                [s[4][0], s[4][1], s[1][8], s[4][3], s[4][4], s[1][7], s[4][6], s[4][7], s[1][6]],
                list(s[5])]
    if move == "UCW":
        return [[s[3][0], s[3][1], s[3][2], s[0][3], s[0][4], s[0][5], s[0][6], s[0][7], s[0][8]],
                [s[1][6], s[1][3], s[1][0], s[1][7], s[1][4], s[1][1], s[1][8], s[1][5], s[1][2]],
                list(s[2]),
                [s[5][0], s[5][1], s[5][2], s[3][3], s[3][4], s[3][5], s[3][6], s[3][7], s[3][8]],
                [s[0][0], s[0][1], s[0][2], s[4][3], s[4][4], s[4][5], s[4][6], s[4][7], s[4][8]],
                [s[4][0], s[4][1], s[4][2], s[5][3], s[5][4], s[5][5], s[5][6], s[5][7], s[5][8]]]
    if move == "UH":
        return [[s[5][0], s[5][1], s[5][2], s[0][3], s[0][4], s[0][5], s[0][6], s[0][7], s[0][8]],
                [s[1][8], s[1][7], s[1][6], s[1][5], s[1][4], s[1][3], s[1][2], s[1][1], s[1][0]],
                list(s[2]),
                [s[4][0], s[4][1], s[4][2], s[3][3], s[3][4], s[3][5], s[3][6], s[3][7], s[3][8]],
                [s[3][0], s[3][1], s[3][2], s[4][3], s[4][4], s[4][5], s[4][6], s[4][7], s[4][8]],
                [s[0][0], s[0][1], s[0][2], s[5][3], s[5][4], s[5][5], s[5][6], s[5][7], s[5][8]]]
    if move == "UCCW":
        return [[s[4][0], s[4][1], s[4][2], s[0][3], s[0][4], s[0][5], s[0][6], s[0][7], s[0][8]],
                [s[1][2], s[1][5], s[1][8], s[1][1], s[1][4], s[1][7], s[1][0], s[1][3], s[1][6]],
                list(s[2]),
                [s[0][0], s[0][1], s[0][2], s[3][3], s[3][4], s[3][5], s[3][6], s[3][7], s[3][8]],
                [s[5][0], s[5][1], s[5][2], s[4][3], s[4][4], s[4][5], s[4][6], s[4][7], s[4][8]],
                [s[3][0], s[3][1], s[3][2], s[5][3], s[5][4], s[5][5], s[5][6], s[5][7], s[5][8]]]
    if move == "DCW":
        return [[s[0][0], s[0][1], s[0][2], s[0][3], s[0][4], s[0][5], s[4][6], s[4][7], s[4][8]],
                list(s[1]),
                [s[2][6], s[2][3], s[2][0], s[2][7], s[2][4], s[2][1], s[2][8], s[2][5], s[2][2]],
                [s[3][0], s[3][1], s[3][2], s[3][3], s[3][4], s[3][5], s[0][6], s[0][7], s[0][8]],
                [s[4][0], s[4][1], s[4][2], s[4][3], s[4][4], s[4][5], s[5][6], s[5][7], s[5][8]],
                [s[5][0], s[5][1], s[5][2], s[5][3], s[5][4], s[5][5], s[3][6], s[3][7], s[3][8]]]
    if move == "DH":
        return [[s[0][0], s[0][1], s[0][2], s[0][3], s[0][4], s[0][5], s[5][6], s[5][7], s[5][8]],
                list(s[1]),
                [s[2][8], s[2][7], s[2][6], s[2][5], s[2][4], s[2][3], s[2][2], s[2][1], s[2][0]],
                [s[3][0], s[3][1], s[3][2], s[3][3], s[3][4], s[3][5], s[4][6], s[4][7], s[4][8]],
                [s[4][0], s[4][1], s[4][2], s[4][3], s[4][4], s[4][5], s[3][6], s[3][7], s[3][8]],
                [s[5][0], s[5][1], s[5][2], s[5][3], s[5][4], s[5][5], s[0][6], s[0][7], s[0][8]]]
    if move == "DCCW":
        return [[s[0][0], s[0][1], s[0][2], s[0][3], s[0][4], s[0][5], s[3][6], s[3][7], s[3][8]],
                list(s[1]),
                [s[2][2], s[2][5], s[2][8], s[2][1], s[2][4], s[2][7], s[2][0], s[2][3], s[2][6]],
                [s[3][0], s[3][1], s[3][2], s[3][3], s[3][4], s[3][5], s[5][6], s[5][7], s[5][8]],
                [s[4][0], s[4][1], s[4][2], s[4][3], s[4][4], s[4][5], s[0][6], s[0][7], s[0][8]],
                [s[5][0], s[5][1], s[5][2], s[5][3], s[5][4], s[5][5], s[4][6], s[4][7], s[4][8]]]
    if move == "RCW":
        return [[s[0][0], s[0][1], s[2][2], s[0][3], s[0][4], s[2][5], s[0][6], s[0][7], s[2][8]],
                [s[1][0], s[1][1], s[0][2], s[1][3], s[1][4], s[0][5], s[1][6], s[1][7], s[0][8]],
                [s[2][0], s[2][1], s[5][6], s[2][3], s[2][4], s[5][3], s[2][6], s[2][7], s[5][0]],
                [s[3][6], s[3][3], s[3][0], s[3][7], s[3][4], s[3][1], s[3][8], s[3][5], s[3][2]],
                list(s[4]),
                [s[1][8], s[5][1], s[5][2], s[1][5], s[5][4], s[5][5], s[1][2], s[5][7], s[5][8]]]
    if move == "RH":
        return [[s[0][0], s[0][1], s[5][6], s[0][3], s[0][4], s[5][3], s[0][6], s[0][7], s[5][0]],
                [s[1][0], s[1][1], s[2][2], s[1][3], s[1][4], s[2][5], s[1][6], s[1][7], s[2][8]],
                [s[2][0], s[2][1], s[1][2], s[2][3], s[2][4], s[1][5], s[2][6], s[2][7], s[1][8]],
                [s[3][8], s[3][7], s[3][6], s[3][5], s[3][4], s[3][3], s[3][2], s[3][1], s[3][0]],
                list(s[4]),
                [s[0][8], s[5][1], s[5][2], s[0][5], s[5][4], s[5][5], s[0][2], s[5][7], s[5][8]]]
    if move == "RCCW":
        return [[s[0][0], s[0][1], s[1][2], s[0][3], s[0][4], s[1][5], s[0][6], s[0][7], s[1][8]],
                [s[1][0], s[1][1], s[5][6], s[1][3], s[1][4], s[5][3], s[1][6], s[1][7], s[5][0]],
                [s[2][0], s[2][1], s[0][2], s[2][3], s[2][4], s[0][5], s[2][6], s[2][7], s[0][8]],
                [s[3][2], s[3][5], s[3][8], s[3][1], s[3][4], s[3][7], s[3][0], s[3][3], s[3][6]],
                list(s[4]),
                [s[2][8], s[5][1], s[5][2], s[2][5], s[5][4], s[5][5], s[2][2], s[5][7], s[5][8]]]
    if move == "LCW":
        return [[s[1][0], s[0][1], s[0][2], s[1][3], s[0][4], s[0][5], s[1][6], s[0][7], s[0][8]],
                [s[5][8], s[1][1], s[1][2], s[5][5], s[1][4], s[1][5], s[5][2], s[1][7], s[1][8]],
                [s[0][0], s[2][1], s[2][2], s[0][3], s[2][4], s[2][5], s[0][6], s[2][7], s[2][8]],
                list(s[3]),
                [s[4][6], s[4][3], s[4][0], s[4][7], s[4][4], s[4][1], s[4][8], s[4][5], s[4][2]],
                [s[5][0], s[5][1], s[2][6], s[5][3], s[5][4], s[2][3], s[5][6], s[5][7], s[2][0]]]
    if move == "LH":
        return [[s[5][8], s[0][1], s[0][2], s[5][5], s[0][4], s[0][5], s[5][2], s[0][7], s[0][8]],
                [s[2][0], s[1][1], s[1][2], s[2][3], s[1][4], s[1][5], s[2][6], s[1][7], s[1][8]],
                [s[1][0], s[2][1], s[2][2], s[1][3], s[2][4], s[2][5], s[1][6], s[2][7], s[2][8]],
                list(s[3]),
                [s[4][8], s[4][7], s[4][6], s[4][5], s[4][4], s[4][3], s[4][2], s[4][1], s[4][0]],
                [s[5][0], s[5][1], s[0][6], s[5][3], s[5][4], s[0][3], s[5][6], s[5][7], s[0][0]]]
    if move == "LCCW":
        return [[s[2][0], s[0][1], s[0][2], s[2][3], s[0][4], s[0][5], s[2][6], s[0][7], s[0][8]],
                [s[0][0], s[1][1], s[1][2], s[0][3], s[1][4], s[1][5], s[0][6], s[1][7], s[1][8]],
                [s[5][8], s[2][1], s[2][2], s[5][5], s[2][4], s[2][5], s[5][2], s[2][7], s[2][8]],
                list(s[3]),
                [s[4][2], s[4][5], s[4][8], s[4][1], s[4][4], s[4][7], s[4][0], s[4][3], s[4][6]],
                [s[5][0], s[5][1], s[1][6], s[5][3], s[5][4], s[1][3], s[5][6], s[5][7], s[1][0]]]
    if move == "BCW":
        return [list(s[0]),
                [s[3][2], s[3][5], s[3][8], s[1][3], s[1][4], s[1][5], s[1][6], s[1][7], s[1][8]],
                [s[2][0], s[2][1], s[2][2], s[2][3], s[2][4], s[2][5], s[4][0], s[4][3], s[4][6]],
                [s[3][0], s[3][1], s[2][8], s[3][3], s[3][4], s[2][7], s[3][6], s[3][7], s[2][6]],
                [s[1][2], s[4][1], s[4][2], s[1][1], s[4][4], s[4][5], s[1][0], s[4][7], s[4][8]],
                [s[5][6], s[5][3], s[5][0], s[5][7], s[5][4], s[5][1], s[5][8], s[5][5], s[5][2]]]
    if move == "BH":
        return [list(s[0]),
                [s[2][8], s[2][7], s[2][6], s[1][3], s[1][4], s[1][5], s[1][6], s[1][7], s[1][8]],
                [s[2][0], s[2][1], s[2][2], s[2][3], s[2][4], s[2][5], s[1][2], s[1][1], s[1][0]],
                [s[3][0], s[3][1], s[4][6], s[3][3], s[3][4], s[4][3], s[3][6], s[3][7], s[4][0]],
                [s[3][8], s[4][1], s[4][2], s[3][5], s[4][4], s[4][5], s[3][2], s[4][7], s[4][8]],
                [s[5][8], s[5][7], s[5][6], s[5][5], s[5][4], s[5][3], s[5][2], s[5][1], s[5][0]]]
    if move == "BCCW":
        return [list(s[0]),
                [s[4][6], s[4][3], s[4][0], s[1][3], s[1][4], s[1][5], s[1][6], s[1][7], s[1][8]],
                [s[2][0], s[2][1], s[2][2], s[2][3], s[2][4], s[2][5], s[3][8], s[3][5], s[3][2]],
                [s[3][0], s[3][1], s[1][0], s[3][3], s[3][4], s[1][1], s[3][6], s[3][7], s[1][2]],
                [s[2][6], s[4][1], s[4][2], s[2][7], s[4][4], s[4][5], s[2][8], s[4][7], s[4][8]],
                [s[5][2], s[5][5], s[5][8], s[5][1], s[5][4], s[5][7], s[5][0], s[5][3], s[5][6]]]
    raise ValueError(move)


def apply_moves_2(state, moves):
    cur = [list(row) for row in state]
    for mv in moves:
        cur = _rot2(cur, mv)
    return cur


def apply_moves_3(state, moves):
    cur = [list(row) for row in state]
    for mv in moves:
        cur = _rot3(cur, mv)
    return cur


SOLVED_2 = [[f] * 4 for f in range(6)]
RDUR_INIT = [[COLOR_MAP[ch] for ch in s] for s in ("RYOG", "YRGO", "WRBO", "GYWB", "BYWG", "BOWR")]
ONE_TURN_INIT = apply_moves_2(SOLVED_2, ["RCCW"])  # Solved in 1 move by RCW

BOOK_3_INIT = [
    [ch == "W" for ch in s]
    for s in ("....W..W.", "...W...W.", ".......W.", "..W...W..", "......W..", "..W......")
]
SOLVED_3_ONEFACE = [[f == 0] * 9 for f in range(6)]
TWO_STEP_3_INIT = apply_moves_3(SOLVED_3_ONEFACE, ["RCCW", "UCCW"])  # Solved in 2 moves by UCW, RCW


def _perm_table(rot_fn, facelets: int) -> dict[str, list[list[tuple[int, int]]]]:
    ident = [[(f, i) for i in range(facelets)] for f in range(6)]
    return {mv: rot_fn(ident, mv) for mv in MOVE_NAMES}


PERM2 = _perm_table(_rot2, 4)
PERM3 = _perm_table(_rot3, 9)


def render_pocket_int(init_state: list[list[int]], turns: int, comment: str) -> str:
    lines = [
        "//# OPTIONS --minint=0 --maxint=6",
        f"// {comment}",
        "PocketCube",
    ]
    for t in range(turns):
        lines.append(f"    xor m{t}")
        for mv in MOVE_NAMES:
            lines.append(f"        {mv}")
    # Only need intermediate state variables for t = 1 .. turns-1; t=0 and t=turns are constants!
    for t in range(1, turns):
        for f in range(6):
            for i in range(4):
                lines.append(f"    s_{t}_{f}_{i} -> integer")
                lines.append("        [ this >= 0 && this <= 5 ]")

    def val_at(t: int, f: int, i: int) -> str:
        if t == 0:
            return str(init_state[f][i])
        if t == turns:
            return str(f)
        return f"s_{t}_{f}_{i}"

    for t in range(turns):
        for mv in MOVE_NAMES:
            eqs = []
            for f in range(6):
                for i in range(4):
                    sf, si = PERM2[mv][f][i]
                    lhs = val_at(t + 1, f, i)
                    rhs = val_at(t, sf, si)
                    if lhs != rhs:
                        eqs.append(f"{lhs} = {rhs}")
            if not eqs:
                continue
            lines.append(f"    [ m{t}.{mv} => ({' && '.join(eqs)}) ]")
    return "\n".join(lines) + "\n"


def render_pocket_sat(init_state: list[list[int]], turns: int, comment: str) -> str:
    # Pure Boolean 3-bit facelets mirroring rubik2/SAT/solver.py (zero integers).
    lines = [
        f"// {comment}",
        "PocketSAT",
    ]
    for t in range(turns):
        lines.append(f"    xor m{t}")
        for mv in MOVE_NAMES:
            lines.append(f"        {mv}")
    for t in range(1, turns):
        for f in range(6):
            for i in range(4):
                for b in range(3):
                    lines.append(f"    s_{t}_{f}_{i}_b{b} ?")

    def bit_at(t: int, f: int, i: int, b: int) -> str | bool:
        if t == 0:
            return bool((init_state[f][i] >> b) & 1)
        if t == turns:
            return bool((f >> b) & 1)
        return f"s_{t}_{f}_{i}_b{b}"

    for t in range(turns):
        for mv in MOVE_NAMES:
            eqs = []
            impossible = False
            for f in range(6):
                for i in range(4):
                    sf, si = PERM2[mv][f][i]
                    for b in range(3):
                        lhs = bit_at(t + 1, f, i, b)
                        rhs = bit_at(t, sf, si, b)
                        if isinstance(lhs, bool) and isinstance(rhs, bool):
                            if lhs != rhs:
                                impossible = True
                                break
                        elif isinstance(lhs, bool):
                            eqs.append(rhs if lhs else f"!{rhs}")
                        elif isinstance(rhs, bool):
                            eqs.append(lhs if rhs else f"!{lhs}")
                        else:
                            eqs.append(f"({lhs} <=> {rhs})")
                    if impossible:
                        break
                if impossible:
                    break
            if impossible:
                lines.append(f"    [ !m{t}.{mv} ]")
            elif eqs:
                lines.append(f"    [ m{t}.{mv} => ({' && '.join(eqs)}) ]")
    return "\n".join(lines) + "\n"


def render_pocket_temporal(init_state: list[list[int]], turns: int, comment: str) -> str:
    # Temporal Clafer 2x2x2 state machine (3-bit presence facelets + xor move + DONE).
    lines = [
        f"// {comment}",
        "final Cube",
    ]
    for f in range(6):
        for i in range(4):
            for b in range(3):
                lines.append(f"    c_{f}_{i}_b{b} ?")
    lines.append("    xor move")
    for mv in MOVE_NAMES:
        lines.append(f"        {mv}")
    lines.append("        DONE")

    # Initial state anchored at t = 0
    init_lits = []
    for f in range(6):
        for i in range(4):
            for b in range(3):
                name = f"c_{f}_{i}_b{b}"
                init_lits.append(name if ((init_state[f][i] >> b) & 1) else f"!{name}")
    lines.append(f"    [ initially ({' && '.join(init_lits)}) ]")

    # Transition relation for every move
    for mv in MOVE_NAMES:
        eqs = []
        for f in range(6):
            for i in range(4):
                sf, si = PERM2[mv][f][i]
                for b in range(3):
                    eqs.append(f"(c_{sf}_{si}_b{b} <=> X c_{f}_{i}_b{b})")
        lines.append(f"    [ move.{mv} => ({' && '.join(eqs)}) ]")

    # DONE stays DONE and preserves cube state
    hold_eqs = [f"(c_{f}_{i}_b{b} <=> X c_{f}_{i}_b{b})" for f in range(6) for i in range(4) for b in range(3)]
    lines.append(f"    [ move.DONE => (X move.DONE && {' && '.join(hold_eqs)}) ]")

    # Solved goal
    goal_lits = []
    for f in range(6):
        for i in range(4):
            for b in range(3):
                name = f"c_{f}_{i}_b{b}"
                goal_lits.append(name if ((f >> b) & 1) else f"!{name}")
    goal_expr = "(" + " && ".join(goal_lits) + " && move.DONE)"
    # Exact N transitions before DONE & solved
    chain = goal_expr
    for _ in range(turns):
        chain = f"(!move.DONE && X {chain})"
    lines.append(f"    [ initially {chain} ]")
    return "\n".join(lines) + "\n"


def render_cube3_static(init_state: list[list[bool]], steps: int, comment: str) -> str:
    # Mirrors rubik3/one_face_SMT/rubik3_z3.py: 54 Boolean white/non-white facelets.
    lines = [
        f"// {comment}",
        "Cube3OneFace",
    ]
    for t in range(steps):
        lines.append(f"    xor m{t}")
        for mv in MOVE_NAMES:
            lines.append(f"        {mv}")
    for t in range(1, steps):
        for f in range(6):
            for i in range(9):
                lines.append(f"    w_{t}_{f}_{i} ?")
    # At step `steps`, face 0 must be all white; other faces don't need variables at `steps`!
    def cell_at(t: int, f: int, i: int) -> str | bool:
        if t == 0:
            return init_state[f][i]
        if t == steps:
            return True  # only queried for f == 0
        return f"w_{t}_{f}_{i}"

    for t in range(steps):
        target_faces = [0] if t == steps - 1 else list(range(6))
        for mv in MOVE_NAMES:
            eqs = []
            impossible = False
            for f in target_faces:
                for i in range(9):
                    sf, si = PERM3[mv][f][i]
                    lhs = cell_at(t + 1, f, i)
                    rhs = cell_at(t, sf, si)
                    if isinstance(lhs, bool) and isinstance(rhs, bool):
                        if lhs != rhs:
                            impossible = True
                            break
                    elif isinstance(lhs, bool):
                        eqs.append(rhs if lhs else f"!{rhs}")
                    elif isinstance(rhs, bool):
                        eqs.append(lhs if rhs else f"!{lhs}")
                    else:
                        eqs.append(f"({lhs} <=> {rhs})")
                if impossible:
                    break
            if impossible:
                lines.append(f"    [ !m{t}.{mv} ]")
            elif eqs:
                lines.append(f"    [ m{t}.{mv} => ({' && '.join(eqs)}) ]")
    return "\n".join(lines) + "\n"


def render_cube3_temporal(init_state: list[list[bool]], steps: int, comment: str) -> str:
    lines = [
        f"// {comment}",
        "final Cube3",
    ]
    for f in range(6):
        for i in range(9):
            lines.append(f"    w_{f}_{i} ?")
    lines.append("    xor move")
    for mv in MOVE_NAMES:
        lines.append(f"        {mv}")
    lines.append("        DONE")

    init_lits = [f"w_{f}_{i}" if init_state[f][i] else f"!w_{f}_{i}" for f in range(6) for i in range(9)]
    lines.append(f"    [ initially ({' && '.join(init_lits)}) ]")

    for mv in MOVE_NAMES:
        eqs = [f"(w_{PERM3[mv][f][i][0]}_{PERM3[mv][f][i][1]} <=> X w_{f}_{i})" for f in range(6) for i in range(9)]
        lines.append(f"    [ move.{mv} => ({' && '.join(eqs)}) ]")
    hold = [f"(w_{f}_{i} <=> X w_{f}_{i})" for f in range(6) for i in range(9)]
    lines.append(f"    [ move.DONE => (X move.DONE && {' && '.join(hold)}) ]")

    goal = "(" + " && ".join(f"w_0_{i}" for i in range(9)) + " && move.DONE)"
    chain = goal
    for _ in range(steps):
        chain = f"(!move.DONE && X {chain})"
    lines.append(f"    [ initially {chain} ]")
    return "\n".join(lines) + "\n"


def generate_all(out_dir: Path | None = None) -> dict[str, str]:
    files = {
        "pocket-1turn.cfr": render_pocket_int(ONE_TURN_INIT, 1, "SSBE 8.5.2 consistency: 1-turn pocket cube solved by RCW."),
        "pocket-rdur-3.cfr": render_pocket_int(RDUR_INIT, 3, "SSBE 8.5.2 (rubik2_z3.py): 4-turn rdur scramble cannot be solved in 3 turns (UNSAT)."),
        "pocket-rdur-4.cfr": render_pocket_int(RDUR_INIT, 4, "SSBE 8.5.2 (rubik2_z3.py): 4-turn rdur scramble (exact 2 commuting solutions)."),
        "pocket-rdur-sat4.cfr": render_pocket_sat(RDUR_INIT, 4, "SSBE 8.6.1 (rubik2/SAT/solver.py): pure-Boolean 3-bit rdur 4-turn SAT (2 commuting solutions)."),
        "pocket-rdur-temporal.cfr": render_pocket_temporal(RDUR_INIT, 4, "SSBE 8.6.1 temporal Clafer state machine for 2x2x2 rdur (--tl 5)."),
        "cube3-1step-unsat.cfr": render_cube3_static(TWO_STEP_3_INIT, 1, "SSBE 8.7 consistency: 2-step 3x3x3 one-face scramble cannot be solved in 1 step (UNSAT)."),
        "cube3-2step.cfr": render_cube3_static(TWO_STEP_3_INIT, 2, "SSBE 8.7 consistency: 2-step 3x3x3 one-face scramble (UCW, RCW)."),
        "cube3-8step.cfr": render_cube3_static(BOOK_3_INIT, 8, "SSBE 8.7 (rubik3_z3.py): exact book 3x3x3 one-face scramble solved in 8 steps."),
        "cube3-temporal.cfr": render_cube3_temporal(TWO_STEP_3_INIT, 2, "SSBE 8.7 temporal Clafer state machine for 3x3x3 one-face cube (--tl 3)."),
    }
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, text in files.items():
            (out_dir / name).write_text(text)
    return files


if __name__ == "__main__":
    generate_all(Path(__file__).resolve().parent)
