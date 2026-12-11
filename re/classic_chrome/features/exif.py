"""EXIF FilmMode for the line-up's looks, and RAW CONVERSION opening on the picture's own entry (FINDINGS §12.3 c).

The shooting side writes EXIF FilmMode (tag 0x1401) from a u16 table in blob2, one entry per MODE_FSIM
(0x1097f6e: 0 PROVIA 0x000, 1 ASTIA 0x120, 3 Velvia 0x200, 11 / 12 PRO Neg. 0x500 / 0x501; the spare MODE_FSIMs 2
and 6 write 0x000, so every new look was labelled PROVIA; 0xffff = monochrome / sepia, labelled through Saturation).
Changed: each look's entry := its FilmSim.exif. Camera-proven live 2026-11-17 for Classic Chrome (DSCF2785).

The playback side turns FilmMode back into a film code (the RAW CONVERSION starting entry) in two parsers of module
0x44, FUN_01602a44 and FUN_01602d98 (the playback one). Both end unknown codes in `mvn r3, #0` (film code -1 →
PROVIA). That instruction → `b` stub: the line-up's codes → their RAW CONVERSION film code, else the stock -1. Only
with RAW CONVERSION rows (rawconv.py gives each entry its code); without them the parsers stay stock.
A recipe has its base's MODE_FSIM, so it carries the base's FilmMode and RAW CONVERSION opens on the base's row.
"""
import struct
from classic_chrome.engine.card import Part

TABLE = 0x1097f6e                                    # blob2: u16 EXIF FilmMode per MODE_FSIM 0-12
STOCK = [0x000, 0x120, 0x000, 0x200, 0xffff, 0xffff, 0x000, 0xffff, 0xffff, 0xffff, 0xffff, 0x500, 0x501]
FALLBACK = 0xe3e03000                                # mvn r3, #0
# parser: (fallback site, the store after it, its stock word, where a known code continues, output base register)
PARSERS = ((0x1602c34, 0x1602c38, 0xe58430c8, 0x1602cf8, 'r4'),     # FUN_01602a44: str r3, [r4, #0xc8]
           (0x1603030, 0x1603034, 0xe58530c8, 0x1603038, 'r5'))     # FUN_01602d98: str r3, [r5, #0xc8]


class ExifFilmMode(Part):
    def __init__(self, sims, rawconv):
        self.looks = [s for s in sims if s.exif is not None]
        assert self.looks and all(not s.is_recipe and not s.is_mono for s in self.looks)
        self.rawconv = rawconv
        if rawconv: assert all(s.rawconv_code is not None for s in self.looks)

    def check(self, fw):
        assert [(fw.word((TABLE + 2 * i) & ~3) >> (16 * (((TABLE + 2 * i) >> 1) & 1))) & 0xffff for i in range(13)] \
            == STOCK, 'EXIF FilmMode table 0x1097f6e'
        for s in self.looks:
            assert STOCK[s.mode_fsim] == 0x000, f'{s.key}: MODE_FSIM {s.mode_fsim} is not a spare colour slot'
            assert s.exif not in STOCK, f'{s.key}: FilmMode {s.exif:#x} is already a stock X-Pro1 code'
        if self.rawconv:
            for site, after, word, _, _ in PARSERS:
                fw.expect(site, FALLBACK, 'module 0x44 FilmMode parser fallback')
                fw.expect(after, word, 'module 0x44 FilmMode parser store')
        self.words = {}                                # word address → (stock, new)
        for s in self.looks:
            a = TABLE + 2 * s.mode_fsim; w = a & ~3; sh = 16 * ((a >> 1) & 1)
            old = self.words.get(w, (fw.word(w),) * 2)
            self.words[w] = (old[0], (old[1] & ~(0xffff << sh)) | (s.exif << sh))

    def allocate(self, alloc):
        if self.rawconv:
            self.a = [alloc(0x10 * len(self.looks) + 0x8, 4) for _ in PARSERS]

    def write(self, L, asm, bl):
        if not self.rawconv: return
        for at, (site, after, _, done, reg) in zip(self.a, PARSERS):
            src = '\n    '.join([f'cmp r3, #{s.exif:#x}\n    moveq r3, #{s.rawconv_code}\n    streq r3, [{reg}, #0xc8]'
                                 f'\n    beq {done:#x}' for s in self.looks] + ['mvn r3, #0', f'b {after:#x}'])
            code = asm(src, at)
            assert len(code) == 0x10 * len(self.looks) + 0x8
            L[at:at + len(code)] = code

    def blob2_words(self):
        return [(w, old, new, 0) for w, (old, new) in sorted(self.words.items())]

    def module_words(self):
        if not self.rawconv: return {}
        return {0x44: [(site, FALLBACK, self.bl(site, at) & ~0x01000000)                       # b, not bl
                       for at, (site, *_) in zip(self.a, PARSERS)]}
