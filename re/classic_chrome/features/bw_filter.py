"""B&W filter wheel for the CUSTOM B&W film simulation (FINDINGS §18): data and storage, shared by cc_menu.py
(the two CC PATCH items) and mono_filter.py (the picture side).

Like OM's monochrome colour filters: OFF, 8 colours and an infrared-like mix, each at 3 levels. A filter is a grey mix of MONO's
colour-corrected R, G, B (mono_filter.py: a rank-1 3x3 matrix, every row = the weights). The weights are the
plain grey (Rec.601, what an unfiltered MONO gives in the model) moved towards the filter's hue in the plane of
zero-sum colour directions, so greys stay grey and the hue's own colours come out lighter, the opposite hue darker:

    w = Y + s · (cos h · E1 + sin h · E2),  Y = (0.299, 0.587, 0.114),
    E1 = (2, −1, −1)/√6 (towards red), E2 = (0, 1, −1)/√2 (towards green, away from blue)

Levels s = 0.2 / 0.4 / 0.6; IR (2026-12-04, user: "an IR like filter") uses the same formula at hue 75° with
s = 1.0 / 1.5 / 2.0: sunlit leaves about +1.0 to +1.3 EV and blue sky close to black, at 2.2-3.6x MONO's grain (the
infrared look: foliage white, sky black; visible colour can only approach it, overcast leaves gain about +0.4 EV).
YLW-GREEN and IR come first in the list (the pop-up shows 7 of 10 rows). For comparison, Fuji's own filters in the same model: +Ye ≈ hue 62°, s 0.15; +R ≈ hue
23°, s 0.42 (between ORANGE and RED here); +G ≈ hue 135°, s 0.28.

Storage (two settings of the card's own, handled by stubs on the stock getter and setter; FINDINGS §18):
  setting 0x193 B&W FILTER   bank byte 0x9caf36 + 0x12a·bank, bits 3..0: 0 OFF, 1-9 the filters below
  setting 0x192 FILTER LEVEL bank byte 0x9caf38 + 0x12a·bank, bits 6..5: 0 WEAK, 1 MEDIUM, 2 STRONG
Both fields are free in the settings bank (no getter case reads them; the only other writers are the setter's
shadow updates of their neighbours, which touch their own bits) and travel with the bank's whole-bank copies.
Neither setting number has a node, a conversion table, a storage field or a case in the menu dispatchers; both
appear in the firmware only as UI-state codes (0x9cf084) and struct offsets.
"""
import math, struct

S_COLOUR, S_LEVEL = 0x193, 0x192
BANK = 0x9caf04
SHADOW = 0x9c96d8                                    # the setter keeps each field's previous value here (bank 0)
BANK_STRIDE = 0x12a
FIELDS = {S_COLOUR: (0x32, 0, 4), S_LEVEL: (0x34, 5, 2)}   # setting → (byte offset in the bank, lsb, width)

LEVELS = [('WEAK', 0.2), ('MEDIUM', 0.4), ('STRONG', 0.6)]
IR_LEVELS = (1.0, 1.5, 2.0)
# (name, hue in degrees from red, strength per level); the stored value is the position in this list
COLOURS = [('OFF', None, None), ('YLW-GREEN', 90, None), ('IR', 75, IR_LEVELS), ('YELLOW', 60, None), ('ORANGE', 30, None),
           ('RED', 0, None), ('MAGENTA', 300, None), ('BLUE', 240, None), ('CYAN', 180, None), ('GREEN', 120, None)]
VALUES = {S_COLOUR: len(COLOURS), S_LEVEL: len(LEVELS)}
TITLES = {S_COLOUR: 'B&W FILTER', S_LEVEL: 'FILTER LEVEL'}
LABELS = {S_COLOUR: [c[0] for c in COLOURS], S_LEVEL: [l for l, _ in LEVELS]}

Y = (0.299, 0.587, 0.114)
E1 = tuple(x / math.sqrt(6) for x in (2, -1, -1))
E2 = tuple(x / math.sqrt(2) for x in (0, 1, -1))
ONE = 0x400


def weights(hue, s):
    h = math.radians(hue)
    return tuple(y + s * (math.cos(h) * a + math.sin(h) * b) for y, a, b in zip(Y, E1, E2))


def weights_int(w):
    """1.0 = 0x400, rounded so the three sum to exactly 1.0 (greys stay grey)."""
    v = [round(x * ONE) for x in w]
    v[1] += ONE - sum(v)
    assert sum(v) == ONE and all(-0xfff <= x <= 0xfff for x in v), v
    return v


def strengths(colour):
    """The three level strengths of a filter (its own for IR, else LEVELS)."""
    return COLOURS[colour][2] or tuple(s for _, s in LEVELS)


def table():
    """Weights of filters 1.. × levels 0-2, in that order: 3 int16 each (the picture stub reads entry (c-1)·3 + l)."""
    return [weights_int(weights(COLOURS[c][1], s)) for c in range(1, len(COLOURS)) for s in strengths(c)]


def table_bytes():
    """The same as stored for the stub: per entry the 3 weights as u16 in 13-bit two's complement (preset format)."""
    return b''.join(struct.pack('<3H', *(x & 0x1fff for x in w)) for w in table())


def conv_table(setting):
    """Conversion-table rows {stored, -, internal} for the setting: row k ↔ value k."""
    END = 0x7ffffffe
    return b''.join(struct.pack('<3I', k, END, k) for k in range(VALUES[setting])) + struct.pack('<3I', 0xffff, 0xffff, 0xffff)


def field_addr(setting, bank=0):
    off, _, _ = FIELDS[setting]
    return BANK + off + BANK_STRIDE * bank
