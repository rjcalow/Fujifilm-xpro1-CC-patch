"""A MONOCHROME film simulation with a filter of its own (FINDINGS.md §13, §17, §18). One per card.

Two kinds: fixed weights (`mono=dict(weights=(R, G, B))`, the first build MONO+Or FILTER, §17), or the filter wheel
(`mono=dict(wheel=True)`, CUSTOM B&W, §18): the B&W FILTER / FILTER LEVEL items on the CC PATCH page (bw_filter.py,
cc_menu.py) choose the weights, and FILT copies them into preset 19 in the tuning area in RAM each time the
picture's filter code is set (shooting and RAW conversion alike). B&W FILTER OFF gives filter code 0: plain MONO.

How the stock filters work (blob2): MONO, +R, +Ye, +G (MODE_FSIM 7-10) all select colour mode 2; the filter is a
code in the tuning context (+0xd0), set by FUN_00f38818 from MODE_FSIM 8-10 (table 0xf396f4: +R 2, +Ye 1, +G 3).
Only the 3x3 selection FUN_00f32fcc tells filters apart: for colour mode 2 with a filter it loads a filter matrix
(3x3 presets 11-16) and multiplies it onto MONO's colour matrix (0x974470: filter x colour). The 2x2 chroma
matrices of MONO and of every filter are preset 11, all zero, and tone / detail / chroma gain ignore the filter.
So a new filter is a filter code and one 3x3 matrix:

  blob2   FUN_00f38818 0xf38828 `movhi r3, #0` (MODE_FSIM outside 8-10 → 0) → `bhi FILT`: MODE_FSIM 4 → code 4,
          others 0, back to the `str r3, [r0]`. A branch, not a call: the function is a leaf and keeps lr live.
          FUN_00f32fcc 0xf33074 `ldrh r0, [r3]` (r3 = the selector's address; reached only for colour mode 2 with a
          filter) → `bl SEL`: filter code 4 → selector ID SEL_ID, else the stock load. One selector for sRGB and
          alt: the matrix is rank 1, every row = the weights, so the picture is grey before any later stage.
  tuning  3x3 preset 19 (IDs 0xdc47 ...) := the matrix; byte SEL_ID := 19 (an unused byte of 2x2 preset 13,
          beside Classic Chrome's selectors 0xe409 / 0xe40b)
  0x44    RAW CONVERSION's MONOCHROME (COLOR code 6) sends MODE_FSIM 4: `mov r2, #4` 0x163298c → `#7` (plain MONO:
          colour mode 2, no filter; every MODE_FSIM test in the firmware groups 4 with 7), so 4 can be ours.
MODE_FSIM 4 is already monochrome everywhere else (colour mode 2, EXIF Saturation 0x300, the "is mono" tests in
FUN_0101ba08 / FUN_0101bc3c / FUN_0109664c), so the menus (menus.py) and RAW CONVERSION (rawconv.py: film code →
MODE_FSIM 4) need nothing special.
"""
import struct
from classic_chrome.engine.card import Part
from classic_chrome.features import bw_filter as BW

FSIM2CM = 0xf396b0
FILTER_SITE, FILTER_OLD, FILTER_RET = 0xf38828, 0x83a03000, 0xf38838     # FUN_00f38818: movhi r3,#0; str r3,[r0]
SEL_SITE, SEL_OLD = 0xf33074, 0xe1d300b0                                 # FUN_00f32fcc: ldrh r0, [r3]
RAW_MONO, RAW_MONO_OLD, RAW_MONO_NEW = 0x163298c, 0xe3a02004, 0xe3a02007  # module 0x44: COLOR 6 → MODE_FSIM 4 → 7
STOCK_FILTERS = (0xf396f4, [2, 1, 3])                                    # MODE_FSIM 8, 9, 10 → +R, +Ye, +G codes
CODE = 4                                                                 # the new filter code (stock 0-3)
PRESET = 19                                                              # 3x3 preset (17 / 18: Classic Chrome)
ID_3X3 = 0xdc23 + 0x12 * (PRESET - 17)                                   # 9 u16, row-major
SEL_ID = 0xe40d                                                          # selector byte := PRESET
ONE = 0x400                                                              # 1.0 in the 3x3 presets
DB_RAM = 0x40d3b580                                                      # tuning area in RAM: value(ID) = DB_RAM[ID]


def matrix(weights):
    """Rank-1 filter matrix (9 ints, 1.0 = 0x400): every row = the weights, rounded so each row sums to 1.0."""
    w = [round(x * ONE) for x in weights]
    w[1] += ONE - sum(w)                                  # keep greys grey: put the rounding on G
    assert sum(w) == ONE and all(-0xfff <= x <= 0xfff for x in w), w   # 13-bit signed, as FUN_00f32fcc reads them
    return w * 3


def encode(m):
    """Tuning bytes of a 3x3 preset: u16 per element, negative values in 13-bit two's complement (stock style)."""
    return b''.join(struct.pack('<H', x & 0x1fff) for x in m)


class MonoFilter(Part):
    def __init__(self, sim):
        assert sim.is_mono and sim.mode_fsim == 4 and sim.colour_mode == 2, (sim.key, sim.mode_fsim)
        self.sim, self.wheel = sim, bool(sim.mono.get('wheel'))
        self.m = None if self.wheel else matrix(sim.mono['weights'])

    def check(self, fw):
        fw.expect(FSIM2CM + 4 * (self.sim.mode_fsim - 1), self.sim.colour_mode, 'MODE_FSIM 4 → colour mode 2 (mono)')
        assert fw.words(*STOCK_FILTERS[:1], 3) == STOCK_FILTERS[1], 'stock filter codes'
        fw.expect(FILTER_SITE, FILTER_OLD, 'FUN_00f38818 fallback'); fw.expect(SEL_SITE, SEL_OLD, 'FUN_00f32fcc filter load')
        fw.expect(RAW_MONO, RAW_MONO_OLD, 'module 0x44: RAW CONVERSION MONOCHROME → MODE_FSIM 4')
        for k in range(18): assert fw.tuning[ID_3X3 + k] == fw.flash_tuning[ID_3X3 + k], 'preset 19 differs in flash'
        assert fw.tuning[ID_3X3:ID_3X3 + 18] == encode([ONE, 0, 0, 0, ONE, 0, 0, 0, ONE]), 'preset 19 not identity (unused)'
        assert fw.tuning[SEL_ID] == fw.flash_tuning[SEL_ID] == 0, 'selector byte in use'

    def allocate(self, alloc):
        self.FILT, self.SEL = alloc(0xb0 if self.wheel else 0x10, 4), alloc(0x14, 4)
        if self.wheel: self.TABLE = alloc(len(BW.table_bytes()), 4)

    def write(self, L, asm, bl):
        n = self.sim.mode_fsim
        imm = lambda r, v: f'movw {r}, #{v & 0xffff}\n    movt {r}, #{v >> 16}'
        if not self.wheel:
            filt = asm(f'''
    cmn r1, #{8 - n}
    moveq r3, #{CODE}
    movne r3, #0
    b {FILTER_RET:#x}''', self.FILT)
        else:
            # r0 = the context's filter field (kept), r1 = MODE_FSIM - 8; free: r1, r2, r3, ip (FUN_00f38818 is a
            # leaf that calls nothing after this; its caller treats them as scratch). MODE_FSIM 4: colour 0 (OFF) or
            # out of range → filter 0 (plain MONO); else copy entry (colour - 1)·3 + level (3 × u16) into the three
            # rows of preset 19 (byte stores: the IDs are odd) and answer filter code 4.
            col_off, col_lsb, col_w = BW.FIELDS[BW.S_COLOUR]; lvl_off, lvl_lsb, lvl_w = BW.FIELDS[BW.S_LEVEL]
            filt = asm(f'''
    cmn r1, #{8 - n}
    movne r3, #0
    bne f_done
    {imm('ip', BW.BANK)}
    ldrb r2, [ip, #{col_off}]
    ubfx r2, r2, #{col_lsb}, #{col_w}
    ldrb r1, [ip, #{lvl_off}]
    ubfx r1, r1, #{lvl_lsb}, #{lvl_w}
    mov r3, #0
    cmp r2, #0
    beq f_done
    cmp r2, #{len(BW.COLOURS) - 1}
    bhi f_done
    cmp r1, #{len(BW.LEVELS) - 1}
    movhi r1, #{len(BW.LEVELS) - 1}
    sub r2, r2, #1
    add r2, r2, r2, lsl #1
    add r2, r2, r1
    add r2, r2, r2, lsl #1
    lsl r2, r2, #1
    {imm('ip', self.TABLE)}
    add r2, ip, r2
    {imm('ip', DB_RAM + ID_3X3)}
    mov r3, #3
f_row:
    ldrb r1, [r2, #0]
    strb r1, [ip], #1
    ldrb r1, [r2, #1]
    strb r1, [ip], #1
    ldrb r1, [r2, #2]
    strb r1, [ip], #1
    ldrb r1, [r2, #3]
    strb r1, [ip], #1
    ldrb r1, [r2, #4]
    strb r1, [ip], #1
    ldrb r1, [r2, #5]
    strb r1, [ip], #1
    subs r3, r3, #1
    bne f_row
    mov r3, #{CODE}
f_done:
    b {FILTER_RET:#x}''', self.FILT)
            assert len(filt) <= 0xb0, len(filt)
            tb = BW.table_bytes(); L[self.TABLE:self.TABLE + len(tb)] = tb
        sel = asm(f'''
    ldr r0, [r5, #0xd0]
    cmp r0, #{CODE}
    movweq r0, #{SEL_ID:#x}
    ldrhne r0, [r3]
    bx lr''', self.SEL)
        assert len(filt) <= (0xb0 if self.wheel else 0x10) and len(sel) <= 0x14, (len(filt), len(sel))
        L[self.FILT:self.FILT + len(filt)] = filt; L[self.SEL:self.SEL + len(sel)] = sel

    def blob2_words(self):
        bhi = (self.bl(FILTER_SITE, self.FILT) & 0x00ffffff) | 0x8a000000
        return [(FILTER_SITE, FILTER_OLD, bhi, 0), (SEL_SITE, SEL_OLD, self.bl(SEL_SITE, self.SEL), 0)]

    def module_words(self):
        return {0x44: [(RAW_MONO, RAW_MONO_OLD, RAW_MONO_NEW)]}

    def tuning_bytes(self, fw):
        v2 = fw.flash_tuning
        # wheel: preset 19 stays identity at boot (FILT writes the chosen filter before every use)
        new = encode([ONE, 0, 0, 0, ONE, 0, 0, 0, ONE] if self.wheel else self.m)
        out = {ID_3X3 + k: (v2[ID_3X3 + k], new[k]) for k in range(18) if v2[ID_3X3 + k] != new[k]}
        out[SEL_ID] = (v2[SEL_ID], PRESET)
        return out
