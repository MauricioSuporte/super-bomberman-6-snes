"""A 5 x 7 capital font (6 pixels a letter) for one-line texts: the character select's hints."""
import numpy as np

_COLS = {                       # five columns, bit 0 = top
    " ": "0000000000", '"': "0007000700", "-": "0808080808", ":": "0036360000", ".": "0060600000", ",": "0050300000", "!": "00005F0000",
    "?": "0201510906", "/": "2010080402", "%": "2313086462", "'": "0005030000", "(": "001C224100", ")": "0041221C00", "+": "08083E0808",
    "0": "3E5149453E", "1": "00427F4000", "2": "4261514946", "3": "2141454B31", "4": "1814127F10", "5": "2745454539", "6": "3C4A494930",
    "7": "0171090503", "8": "3649494936", "9": "064949291E",
    "A": "7E1111117E", "B": "7F49494936", "C": "3E41414122", "D": "7F4141221C", "E": "7F49494941", "F": "7F09090901", "G": "3E4149497A",
    "H": "7F0808087F", "I": "00417F4100", "J": "2040413F01", "K": "7F08142241", "L": "7F40404040", "M": "7F020C027F", "N": "7F0408107F",
    "O": "3E4141413E", "P": "7F09090906", "Q": "3E4151215E", "R": "7F09192946", "S": "4649494931", "T": "01017F0101", "U": "3F4040403F",
    "V": "1F2040201F", "W": "3F4038403F", "X": "6314081463", "Y": "0708700807", "Z": "6151494543",
}


# accents: the letter in 5 rows under its mark (Ç: 6 rows over it)
_ACCENTS = {**{a: (b, 0x08) for a, b in zip("ÁÉÍÓÚ", "AEIOU")}, **{a: (b, 0x0A) for a, b in zip("ÃÕÑ", "AON")}, **{a: (b, 0x04) for a, b in zip("ÂÊÔ", "AEO")}}


def _letter(ch):
    """-> [7 rows of 5 pixels]."""
    base = "C" if ch == "Ç" else _ACCENTS.get(ch, (ch,))[0]
    if base not in _COLS:
        raise ValueError(f"smallfont: no {ch!r}")
    cols = bytes.fromhex(_COLS[base])
    rows = [[bool(c >> y & 1) for c in cols] for y in range(7)]
    bits = lambda v: [bool(v >> x & 1) for x in range(5)]
    if ch == "Ç":
        return [rows[y] for y in (0, 1, 2, 4, 5, 6)] + [bits(0x04)]
    if ch in _ACCENTS:
        return [bits(_ACCENTS[ch][1]), bits(0)] + [rows[y] for y in (0, 1, 3, 5, 6)]
    return rows


def mask(text):
    """-> bool array 7 x 6n of the text."""
    m = np.zeros((7, max(6 * len(text), 1)), bool)
    for i, ch in enumerate(text.upper()):
        for y, row in enumerate(_letter(ch)):
            for x, v in enumerate(row):
                m[y, 6 * i + x] = v
    return m
