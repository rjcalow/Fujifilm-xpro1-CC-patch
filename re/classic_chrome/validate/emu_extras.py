# Emulator test for the four-looks additions on the SD-boot card (convert.py --four-looks / --add / --peaking):
# real firmware code after the card's own hooks have run (stage B, module hook, HOOK_B2, tuning hook).
# usage: emu_extras.py <official FPUPDATE.DAT> <ffboot.bin> <re/work dir> <flashed firmware FPUPDATE.DAT> <sims> [--peaking]
#   <sims>: the card's film simulations in row order, e.g. classic_chrome,superia,reggie,kodachrome
#   1 names: module 0x41's row-name lookup (0x147c748) + the card's DRAW stub draw each drawn row's ASCII name
#     (glyphs = 0xE100 + character, as PR #3 checks); row 10 still draws text 819.
#   2 recipes: the real shooting-message producer (blob2 0xf79410 → copy 0xf79434) and the compact capture exporter
#     (blob1 0x9b7254): with a recipe's stored value selected, the message / record = the plain one with exactly the
#     recipe's WB, R/B shifts, Color, Highlight, Shadow and Sharpness; base entries, a recipe's stored value with
#     another MODE_FSIM, and every stock row → unchanged.
#   3 looks with extras (Superia 400): FUN_00f38780 MODE_FSIM → colour mode; the real 3x3 (FUN_00f32fcc, sRGB/alt,
#     3 modes), 2x2 (FUN_00f2d404, FUN_00f30b10), chroma gain (FUN_00f2c8fc) and tone (FUN_00f321f0 /
#     FUN_00f3232c, 9 variants) for the new colour mode = those of the stock colour modes it borrows; Classic
#     Chrome (colour mode 1) and the stock colour modes unchanged by the extra stubs.
#   3b mono look (MONO+Or FILTER, features/mono_filter.py): the real FUN_00f38818 gives filter code 4 for MODE_FSIM 4
#     and the stock codes for every other MODE_FSIM; the real 3x3 (FUN_00f32fcc, colour mode 2, sRGB/alt × 3 modes):
#     filter 4 = the stock code's +G path with G's presets replaced by the new matrix, reads the new selector, and
#     its result has three equal rows (grey before any later stage); filters 0-3 as on stock code; tuning bytes.
#   4 --peaking: the real tuning hook (0x857e44) writes the three focus-peaking bytes.
#   5 --recipes KEYS: the CUSTOM/RECIPES menu: shooting page item 22 → the card's node (rows 8+, then C1-C7), Q menu
#     unchanged; record 20's labels and row draw → the card (names drawn as glyphs); the real menu handler FUN_00f22e00(0xa3, 8 + k)
#     → the real custom-setting load on the virtual slot: active settings = the recipe, AUTO's WB SHIFT set, C1-C7
#     and the editor's slot byte untouched; picking C3 still loads C3.
import os, struct, sys, zlib
from dataclasses import replace
from unicorn import Uc, UcError, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import *
HERE = os.path.dirname(os.path.abspath(__file__))
for _p in ('..', '../..', '../../tools', '../../../public'): sys.path.insert(0, os.path.normpath(os.path.join(HERE, _p)))
from classic_chrome.engine import chain as C, hooks as H, card as CARD
from classic_chrome.engine.firmware import MODULES
from classic_chrome.config.film_sims import SIMS
from classic_chrome.features import menus as M, recipes as R, peaking as PK, cc_look as K, mono_filter as MF
import xpro1_cc_patch as P

dat, boot, W, flash, keys = sys.argv[1:6]
PEAKING = '--peaking' in sys.argv[6:]
_a = sys.argv[6:]
SLOT_KEYS = [k for k in _a[_a.index('--recipes') + 1].split(',') if k] if '--recipes' in _a else []
CC_MENU = '--cc-menu' in _a
from classic_chrome.config.film_sims import lineup
SIMS_ON = lineup(keys.split(','))
img = bytes(x ^ 0xff for x in open(dat, 'rb').read()); fimg = bytes(x ^ 0xff for x in open(flash, 'rb').read())
ffboot = open(boot, 'rb').read()
m = ffboot.find(struct.pack('<I', 0x4e494843)); _, po, pl, ol, crc = struct.unpack('<5I', ffboot[m - 0x14:m])
loader = zlib.decompress(ffboot[po:po + pl], -15)
b1 = open(os.path.join(W, 'blob1.bin'), 'rb').read(); b2 = open(os.path.join(W, 'blob2.bin'), 'rb').read()
u1, p1 = struct.unpack('<II', fimg[0x10025c:0x100264]); fb1 = P.lz_decode(fimg, 0x10025c + 20, 0x10025c + p1, u1)
m41f, m41b, m41n, m41i = MODULES[0x41]; m41 = img[m41f:m41f + m41n]
stock_db = img[K.DB_FILE:K.DB_FILE + K.DB_LEN]; v2 = fimg[K.DB_FILE:K.DB_FILE + K.DB_LEN]
ok = True
def check(name, cond, detail=''):
    global ok; ok &= bool(cond); print(f'{"OK  " if cond else "FAIL"} {name} {detail}')
W32 = lambda b, o: struct.unpack('<I', b[o:o + 4])[0]
STOP = 0x1f00000
REGS = [UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R4, UC_ARM_REG_R5]

mu = Uc(UC_ARCH_ARM, UC_MODE_ARM); mu.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_R5)
# unicorn keeps translated code across host writes: swapping blob2 / a module (stock ↔ patched) must flush it,
# or a check that runs 'stock' code after patched code silently runs the patched translation (2026-12-01)
_mem_write = mu.mem_write
def _flush_write(a, d):
    _mem_write(a, d)
    if len(d) >= 0x1000: mu.ctl_remove_cache(a, a + len(d))
mu.mem_write = _flush_write
mu.mem_map(0, 0x2000000); mu.mem_map(0x40000000, 0x4000000); mu.mem_map(0xf0000000, 0x10000000)
mu.mem_write(0, loader)
mu.mem_write(0x40000, img[0x8025c:0x8025c + 0xd7a0]); mu.mem_write(0xd0000, img[0xa025c:0xa025c + 0xd760])
mu.mem_write(0x774000, b1); mu.mem_write(C.UI_DB, img[0xc8025c:0xc8025c + C.UI_DB_LEN])
mu.mem_write(C.BOOTINFO, struct.pack('<3I', 0x0145, 2, 0xd540))
st = {'ids': []}
def code(uc, a, s, u):
    if a == 0x42c88:
        uc.reg_write(UC_ARM_REG_R0, 0); uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR)); return
    if a == 0x8554c4 and st.get('phase') == 'loader': st['at_blob1'] = True; uc.emu_stop(); return
    if a == 0xf28ba0 and st.get('phase') == 'pipe':
        st['curves'] = [uc.reg_read(r) for r in REGS[:3]]; uc.emu_stop(); return
    if a in (STOP, st.get('stop')): uc.emu_stop(); return
    if a == H.FN_DB and st.get('phase') == 'db':
        uc.mem_write(H.DB_RAM, st['db']); uc.reg_write(UC_ARM_REG_R0, 0)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR)); return
    if a == 0x857be0 and st.get('phase') == 'pipe':
        i = uc.reg_read(UC_ARM_REG_R0); st['ids'].append(i)
        uc.reg_write(UC_ARM_REG_R0, st['dbimg'][i]); uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR)); return
mu.hook_add(UC_HOOK_CODE, code)

def call(fn, regs, sp=0x1e00000, stop=STOP, lr=STOP, count=3_000_000, stack=b''):
    mu.reg_write(UC_ARM_REG_CPSR, 0x1d3); mu.reg_write(UC_ARM_REG_SP, sp); mu.reg_write(UC_ARM_REG_LR, lr)
    for r, v in zip(REGS, regs): mu.reg_write(r, v & 0xffffffff)
    mu.mem_write(sp - 0x100, b'\xa5' * 0x200); st['stop'] = stop
    if stack: mu.mem_write(sp, stack)                  # stack arguments of the call
    try: mu.emu_start(fn, 0xffffffff, count=count)
    except UcError as e: return ('error', str(e), hex(mu.reg_read(UC_ARM_REG_PC)))
    if mu.reg_read(UC_ARM_REG_PC) != stop: return ('no stop', hex(mu.reg_read(UC_ARM_REG_PC)))
    return ('ok', [mu.reg_read(r) for r in REGS])
word = lambda a: struct.unpack('<I', bytes(mu.mem_read(a, 4)))[0]

# ---- boot: stage B on the official blob1, module 0x41 hook, HOOK_B2 with the flashed blob1 (curve 38), tuning hook
st['phase'] = 'loader'
mu.reg_write(UC_ARM_REG_CPSR, 0x1d3); mu.reg_write(UC_ARM_REG_SP, 0x3f00)
mu.reg_write(UC_ARM_REG_R0, 0x8554c4); mu.reg_write(UC_ARM_REG_R3, 0x40020)
try: mu.emu_start(0x405c, 0xffffffff, count=60_000_000)
except UcError as e: print('loader run error', e, hex(mu.reg_read(UC_ARM_REG_PC)))
check('boot: loader side reaches blob1 entry', st.get('at_blob1'))
L = bytes(mu.mem_read(0, 0x10000)); b1p = bytes(mu.mem_read(0x774000, len(b1)))
st['phase'] = 'mod'
mu.mem_write(m41b, m41)
r = call(CARD.SITE_INIT, [0, 0, 0, m41i, 0, 0], stop=m41i, lr=0xdead0000)
check('boot: module 0x41 hook ran', r[0] == 'ok')
# the flashed v2 has curve 38 in its curve table (HOOK_B2's guard for the tone words): copy just that table into the
# stage-B-patched blob1 (overwriting all of blob1 would also undo stage B's call to HOOK_B2)
cnt = W32(fb1, CARD.CURVE_CNT - 0x774000)
mu.mem_write(CARD.CURVE_CNT, fb1[CARD.CURVE_CNT - 0x774000:CARD.CURVE_TAB - 0x774000 + 0x48 * cnt])
mu.mem_write(0xe0ec80, b2)
r = call(CARD.SITE_B2, [0, 0, 0, 0, 0, 0], stop=CARD.START_B2, lr=0xdead0000)
b2p = bytes(mu.mem_read(0xe0ec80, len(b2)))
check('boot: HOOK_B2 ran (curve 38 present) and patched blob2', r[0] == 'ok' and b2p != b2)
st['phase'] = 'db'; st['db'] = v2
r = call(0x857e44, [0]); dbimg = bytes(mu.mem_read(H.DB_RAM, K.DB_LEN))
check('boot: tuning hook ran on the flashed tuning area', r[0] == 'ok')
st['phase'] = 'tests'

# ---- 1 names
drawn = [s for s in SIMS_ON if not s.name_id]
bad = []
for s in drawn:
    mu.reg_write(UC_ARM_REG_R4, s.row)
    r = call(M.ROW_CAP, [0, 0, 0, 0, s.row, 0], stop=0x147c75c)
    token = mu.reg_read(UC_ARM_REG_R4)
    mu.mem_write(0x130000 + M.STYLE_ID * 10, struct.pack('<I', 64))
    draw = word(0x147c798)                                             # the patched `bl` → DRAW
    off = draw & 0xffffff; off -= (off & 0x800000) << 1; DRAW = 0x147c798 + 8 + 4 * off
    r2 = call(DRAW, [0xffffffec, 3 + drawn.index(s), token], stop=0x1488808)
    glyphs = struct.unpack(f'<{len(s.name) + 1}H', bytes(mu.mem_read(0x12b99be, 2 * (len(s.name) + 1))))
    if r[0] != 'ok' or r2[0] != 'ok' or bytes(g - 0xe100 for g in glyphs[:-1]) != s.name.encode() or glyphs[-1]:
        bad.append((s.key, r[0], r2[0], hex(token), glyphs[:6]))
check(f'names: rows {[s.row for s in drawn]} draw {[s.name for s in drawn]} through the stock lookup + DRAW', not bad, str(bad))

# ---- 2 recipes
SOURCE, COMMAND, FRAME, PACKET = 0x9cb2fc, 0x1db0000, 0x1d00000, 0x120220c
recipes = [s for s in SIMS_ON if s.is_recipe]
def baseline(group):
    b = bytearray(0x46c)
    for off, v in ((0xd0, group), (0x130, 8), (0x110, 2), (0x3c4, 1), (0x3c8, 4), (0x218, 3), (0x12c, 2), (0xdc, -6),
                   (0xe0, 5), (0xe4, 6), (0xe8, -5), (0xec, 4), (0xf0, -3), (0x230, 0x1de8000), (0x41c, 0x9876)):
        b[off:off + 4] = struct.pack('<I', v & 0xffffffff)
    return bytes(b)
def select(stored):
    bank = call(0x792fe4, [])[1][0]
    call(0x793814, [0x3d, stored, 0, bank])
    return call(0x793048, [0x3d, 0])[1][0]
def render(mode, group, tail_patched=True):
    mu.mem_write(SOURCE, baseline(group)); call(0x77ddd8, [mode])
    src = bytes(mu.mem_read(SOURCE, 0x46c))
    mu.mem_write(COMMAND, struct.pack('<2I', SOURCE, 0))
    r = call(0xf79410, [COMMAND], stop=0xf7944c)
    packet = bytes(mu.mem_read(PACKET, 0x46c))
    compact = []
    for patched in (True, False):                                      # exporter with / without the card's tail
        mu.mem_write(R.TAIL_SITE, struct.pack('<I', W32(b1p, R.TAIL_SITE - 0x774000) if patched else R.TAIL_OLD))
        mu.mem_write(FRAME, b'\xed' * 0x218); call(0x9b7254, [FRAME, SOURCE, 0])
        compact.append(bytes(mu.mem_read(FRAME, 0x218)))
    mu.mem_write(R.TAIL_SITE, struct.pack('<I', W32(b1p, R.TAIL_SITE - 0x774000)))
    return r[0], src, packet, compact
def expect(base, recipe, off):
    b = bytearray(base)
    if recipe:
        for key in ('wb', 'red', 'blue', 'color', 'hi', 'lo', 'sharp'):
            for o in (off[key] if isinstance(off[key], tuple) else (off[key],)):
                b[o:o + 4] = struct.pack('<I', recipe[key] & 0xffffffff)
    return bytes(b)
stock_rows = [(0, 0), (2, 3), (1, 1), (3, 8), (4, 9), (5, 10), (6, 7), (11, 11), (12, 12), (7, 5)]   # (stored, MODE_FSIM)
cases = [(s.stored, s.mode_fsim, s.recipe, s.key) for s in SIMS_ON] + [(st_, md, None, f'stock {st_}') for st_, md in stock_rows]
cases += [(s.stored, 0, None, f'{s.key} stored, MODE_FSIM 0 (guard)') for s in recipes]
bad = []
for stored, mode, recipe, label in cases:
    if select(stored) != stored: bad.append((label, 'select')); continue
    for group in (0, 8, 9):
        rc, src, packet, (comp, comp_stock) = render(mode, group)
        if rc != 'ok': bad.append((label, group, 'run')); continue
        if packet != expect(src, recipe, R.CAPTURE_OFF): bad.append((label, group, 'message',
            [hex(i) for i in range(0x46c) if packet[i] != expect(src, recipe, R.CAPTURE_OFF)[i]][:8]))
        if comp != expect(comp_stock, recipe, R.COMPACT_OFF): bad.append((label, group, 'compact',
            [hex(i) for i in range(0x218) if comp[i] != expect(comp_stock, recipe, R.COMPACT_OFF)[i]][:8]))
check(f'recipes: shooting message + compact record carry exactly {[s.name for s in recipes]}\'s settings; '
      f'{len(cases) - len(recipes) * 2} other selections unchanged; 3 WB modes', not bad, str(bad[:3]))

# ---- 3 looks with extras
extras = [s for s in SIMS_ON if not s.is_recipe and not s.own_data and not s.is_mono]   # borrowed looks
st['phase'] = 'pipe'
REC = 0x1e10000
def recctl(cm, alt=0, mode=0, flag180=0, e4=0, f154=0, b8=0, f118=3, f124=0, filt=0):
    mu.mem_write(REC, bytes(0x300))
    for off, v in ((0xc4, cm), (0xc8, alt), (0x104, mode), (0x180, flag180), (0xe4, e4), (0x154, f154), (0xb8, b8),
                   (0x118, f118), (0x124, f124), (0xa8, 0), (0xd0, filt), (0xfc, 0), (0x164, 0)):
        mu.mem_write(REC + off, struct.pack('<I', v))
def run(blob2, dbimage, fn, regs, out_len=0, stop=STOP):
    mu.mem_write(0xe0ec80, blob2); st['dbimg'] = dbimage; st['ids'] = []; st['curves'] = None
    mu.mem_write(0x1e20000, bytes(0x100))
    r = call(fn, regs, stop=stop)
    assert r[0] == 'ok', (hex(fn), r)
    return bytes(mu.mem_read(0x1e20000, out_len)) if out_len else st['curves']
m3x3 = lambda bl, db, cm, alt, mode, filt=0: (recctl(cm, alt, mode, filt=filt), run(bl, db, 0xf32fcc, [0x1e20000, REC], 18))[1]
m2x2 = lambda bl, db, cm, alt: run(bl, db, 0xf2d404, [0x1e20000, 0, cm, alt, 0], 16)
def m2x2b(bl, db, cm, alt, p6, p7):
    mu.mem_write(0x1e00000, struct.pack('<2I', p6, p7)); return run(bl, db, 0xf30b10, [0x1e20000, 0, cm, alt, 0, p6], 16)
gain = lambda bl, db, cm: run(bl, db, 0xf2c8fc, [0x1e20000, 3, 0, cm], 4)
tone = lambda bl, db, fn, cm, **kw: (recctl(cm, **kw), run(bl, db, fn, [REC, 0x1e20080, 0x1e200c0, 0x1e20100], stop=0xf28ba0)[:2])[1]
TONES = ((0xf321f0, {}), (0xf321f0, {'flag180': 1}), (0xf321f0, {'mode': 4}), (0xf321f0, {'e4': 7, 'mode': 4}),
         (0xf3232c, {}), (0xf3232c, {'f154': 2}), (0xf3232c, {'f154': 2, 'b8': 4}), (0xf3232c, {'mode': 5, 'f124': 3, 'f118': 7}),
         (0xf3232c, {'mode': 5}))
for s in extras:
    lk, cm = s.look, s.colour_mode
    ref3 = {2: 5}[lk['idx3']]; ref2 = {0: 0}[lk['idx2']]; reft = {3: 6}[lk['family']]   # ASTIA / PROVIA / PRO Neg. Std
    st['phase'] = 'tests'; mu.mem_write(0xe0ec80, b2p)
    mu.mem_write(0x1e30000, bytes(4)); r = call(0xf38780, [0x1e30000, s.mode_fsim])
    check(f'{s.key}: real FUN_00f38780: MODE_FSIM {s.mode_fsim} → colour mode {cm}', r[0] == 'ok' and word(0x1e30000) == cm, hex(word(0x1e30000)))
    st['phase'] = 'pipe'
    bad = [(m_, a) for m_ in (0, 4, 5) for a in (0, 1) if m3x3(b2p, dbimg, cm, a, m_) != m3x3(b2p, dbimg, ref3, a, m_)]
    check(f'{s.key}: 3x3 (sRGB/alt × 3 modes) = colour mode {ref3}', not bad, str(bad))
    bad = [a for a in (0, 1) if m2x2(b2p, dbimg, cm, a) != m2x2(b2p, dbimg, ref2, a)]
    bad += [(a, p6, p7) for a in (0, 1) for p6, p7 in ((0, 0), (1, 0), (0, 4), (0, 8))
            if m2x2b(b2p, dbimg, cm, a, p6, p7) != m2x2b(b2p, dbimg, ref2, a, p6, p7)]
    check(f'{s.key}: 2x2 (both consumers, 4 mode rows) = colour mode {ref2}', not bad, str(bad))
    check(f'{s.key}: chroma gain = colour mode 0', gain(b2p, dbimg, cm) == gain(b2p, dbimg, 0))
    bad = [(hex(fn), kw) for fn, kw in TONES if tone(b2p, dbimg, fn, cm, **kw) != tone(b2p, dbimg, fn, reft, **kw)]
    check(f'{s.key}: tone (9 variants) = colour mode {reft}', not bad, str(bad[:3]))
if extras:
    # the stock colour modes render as before the card: with Classic Chrome's look as on stock firmware (it puts PRO
    # Neg. Hi back to stock; SEPIA's tone runs through PROVIA's family, same curves), without it as the flashed
    # firmware's tuning area says (the v2 build keeps Classic Chrome data in PRO Neg. Hi)
    ref_db = stock_db if any(s.own_data for s in SIMS_ON) else v2
    bad = []
    for cmx in (0, 2, 3, 4, 5, 6, 7):
        for a in (0, 1):
            for m_ in (0, 4, 5):
                if m3x3(b2p, dbimg, cmx, a, m_) != m3x3(b2, ref_db, cmx, a, m_): bad.append(('3x3', cmx, a, m_))
            if m2x2(b2p, dbimg, cmx, a) != m2x2(b2, ref_db, cmx, a): bad.append(('2x2', cmx, a))
        for fn, kw in TONES:
            if tone(b2p, dbimg, fn, cmx, **kw) != tone(b2, ref_db, fn, cmx, **kw): bad.append(('tone', cmx, hex(fn), kw))
        if gain(b2p, dbimg, cmx) != gain(b2, ref_db, cmx): bad.append(('gain', cmx))
    check('stock colour modes 0, 2-7 render as before the card (3x3 × 3 modes, 2x2, chroma gain, tone × 9)', not bad, str(bad[:3]))
    cc = [tone(b2p, dbimg, fn, 1, **kw) for fn, kw in TONES]
    if any(s.own_data for s in SIMS_ON): check('Classic Chrome (colour mode 1): tone still curve 38 (16 in the fixed-curve mode)',
          all(c == [38, 38] or ('e4' in kw and c == [16, 16]) for c, (fn, kw) in zip(cc, TONES)), str(cc))

# ---- 3b mono look (filter code 4): fixed weights (MONO+Or) or the filter wheel (CUSTOM B&W)
for s in [s for s in SIMS_ON if s.is_mono]:
    from classic_chrome.features import bw_filter as BW
    wheel = bool(s.mono.get('wheel'))
    st['phase'] = 'tests'; mu.mem_write(0xe0ec80, b2p)
    def filt_of(fsim, blob2=b2p):
        mu.mem_write(0xe0ec80, blob2); mu.mem_write(0x1e30000, b'\xee' * 4)
        r = call(0xf38818, [0x1e30000, fsim]); return r[0], word(0x1e30000)
    def set_wheel(colour, level, other=0):
        """B&W FILTER / FILTER LEVEL fields in bank 0; the other bits of both bytes = `other` (must stay unread)."""
        for setting, v in ((BW.S_COLOUR, colour), (BW.S_LEVEL, level)):
            off, lsb, w = BW.FIELDS[setting]; m_ = ((1 << w) - 1) << lsb
            mu.mem_write(BW.BANK + off, bytes([(other & ~m_ | v << lsb & m_) & 0xff]))
    if wheel: set_wheel(1, 1)                                   # any filter on, for the MODE_FSIM sweep
    want = {f: {8: 2, 9: 1, 10: 3, s.mode_fsim: MF.CODE}.get(f, 0) for f in range(0, 16)}
    got = {f: filt_of(f) for f in want}
    check(f'{s.key}: real FUN_00f38818: MODE_FSIM {s.mode_fsim} → filter {MF.CODE}, 8/9/10 → 2/1/3, all others 0',
          all(got[f] == ('ok', v) for f, v in want.items()), str({f: g for f, g in got.items() if g != ('ok', want[f])}))
    r0 = filt_of(s.mode_fsim, b2)
    check(f'{s.key}: stock FUN_00f38818 gave 0 for MODE_FSIM {s.mode_fsim}', r0 == ('ok', 0), str(r0))
    ident = MF.encode([MF.ONE, 0, 0, 0, MF.ONE, 0, 0, 0, MF.ONE])
    enc0 = ident if wheel else MF.encode(MF.matrix(s.mono['weights']))
    check(f'{s.key}: tuning hook wrote preset {MF.PRESET} ({"identity until a filter is chosen" if wheel else "rank 1"}) '
          f'and selector {MF.SEL_ID:#x} = {MF.PRESET}', dbimg[MF.ID_3X3:MF.ID_3X3 + 18] == enc0 and dbimg[MF.SEL_ID] == MF.PRESET)
    ram19 = lambda: bytes(mu.mem_read(H.DB_RAM + MF.ID_3X3, 18))
    cases = []                                                  # (label, encoded matrix the picture must use)
    if wheel:
        tab = BW.table(); bad = []
        for other in (0x00, 0xff):
            for c in range(16):
                for l in range(4):
                    mu.mem_write(H.DB_RAM + MF.ID_3X3, ident); set_wheel(c, l, other)
                    r = filt_of(s.mode_fsim)
                    on = 1 <= c <= len(BW.COLOURS) - 1
                    exp = MF.encode(tab[(c - 1) * 3 + min(l, 2)] * 3) if on else ident
                    if r != ('ok', MF.CODE if on else 0) or ram19() != exp: bad.append((other, c, l, r))
                    if on and other == 0 and l < 3: cases.append((f'{BW.COLOURS[c][0]} {BW.LEVELS[l][0]}', exp))
        check(f'{s.key}: wheel: real FUN_00f38818 for MODE_FSIM {s.mode_fsim}, colour 0-15 × level 0-3, other bits 0 / 1: '
              'OFF and colours > 8 → filter 0 (plain MONO) and preset 19 untouched; colour 1-8 → filter 4 and preset 19 = '
              'that colour and level (level 3 → STRONG), rank 1', not bad, str(bad[:4]))
        mu.mem_write(H.DB_RAM + MF.ID_3X3, ident); set_wheel(3, 2)
        r8 = [filt_of(f) for f in (7, 8, 9, 10)]
        check(f'{s.key}: wheel set, MONO / +R / +Ye / +G still filters 0 / 2 / 1 / 3 and preset 19 untouched',
              r8 == [('ok', 0), ('ok', 2), ('ok', 1), ('ok', 3)] and ram19() == ident, str(r8))
        cases = [c for c in cases if c[0].split()[0] in ('YELLOW', 'RED', 'BLUE', 'YLW-GREEN', 'IR') or c[0] == 'ORANGE MEDIUM']
    else:
        cases = [('fixed', enc0)]
    st['phase'] = 'pipe'
    ref_db = stock_db if any(x.own_data for x in SIMS_ON) else v2
    # reference: stock code, filter 3 (+G), with +G's presets (13 sRGB, 16 alt) holding the new matrix
    g_ids = lambda p: [struct.unpack_from('<H', b2, 0xf33b94 - 0xe0ec80 + 0x12 * (p - 1) + 2 * k)[0] for k in range(9)]
    bad, neutral, sel = [], [], True
    for label, enc in cases:
        db_s, db_g = bytearray(dbimg), bytearray(dbimg)
        db_s[MF.ID_3X3:MF.ID_3X3 + 18] = enc                    # the tuning area as FILT left it
        for p in (13, 16):
            for k, i in enumerate(g_ids(p)): db_g[i:i + 2] = enc[2 * k:2 * k + 2]
        for a in (0, 1):
            for m_ in ((0, 4, 5) if len(cases) == 1 else (0,)):
                out = m3x3(b2p, bytes(db_s), 2, a, m_, filt=MF.CODE); sel &= MF.SEL_ID in st['ids']
                if out != m3x3(b2, bytes(db_g), 2, a, m_, filt=3): bad.append((label, 'vs G path', a, m_))
                if not (out[0:6] == out[6:12] == out[12:18]): neutral.append((label, a, m_, out.hex()))
    for a in (0, 1):
        for m_ in (0, 4, 5):
            for f in (0, 1, 2, 3):
                if m3x3(b2p, dbimg, 2, a, m_, filt=f) != m3x3(b2, ref_db, 2, a, m_, filt=f): bad.append(('filter', f, a, m_))
    check(f'{s.key}: real 3x3, colour mode 2, filter {MF.CODE} ({len(cases)} filter(s), sRGB/alt) = stock +G path with that '
          f'matrix, selector {MF.SEL_ID:#x} read; filters 0-3 as on stock', not bad and sel, str(bad[:4]))
    check(f'{s.key}: the 3x3 result has three equal rows (grey before tone / YCC)', not neutral, str(neutral[:2]))
    if wheel: set_wheel(0, 0)

# ---- 4 peaking
if PEAKING:
    check('peaking: tuning hook wrote ' + ', '.join(f'{i:#x}={n}' for i, (o, n) in PK.BYTES.items()),
          all(dbimg[i] == n for i, (o, n) in PK.BYTES.items()), str([dbimg[i] for i in PK.BYTES]))
# ---- 5 RECIPES menu
if SLOT_KEYS and not CC_MENU:
    from classic_chrome.config.film_sims import MENU_RECIPES
    from classic_chrome.engine.firmware import Firmware
    from classic_chrome.features import recipes_menu as RM
    st['phase'] = 'tests'; mu.mem_write(0xe0ec80, b2p)
    part = RM.RecipesMenu([MENU_RECIPES[k] for k in SLOT_KEYS], SIMS_ON); part.check(Firmware(dat, flash))
    n = len(part.recipes)
    tgt = lambda at: (lambda w: at + 8 + 4 * ((w & 0xffffff) - ((w & 0x800000) << 1)))(word(at))
    node = word(RM.PAGE_PAIR); lst = []
    a = word(node + 0x14) if node < 0x10000 else 0
    while a and word(a) != RM.END: lst.append(word(a)); a += 8
    qa, q = word(0x7761cc + 0x14), []
    while word(qa) != RM.END: q.append(word(qa)); qa += 8
    check('CUSTOM/RECIPES: shooting page item 22 → card node {group 1, setting 0xa3, recipe rows 8+ then C1-C7}; Q menu node unchanged',
          node < 0x10000 and [word(node + 4 * i) for i in range(5)] == RM.NODE_WORDS and lst == list(range(8, 8 + n)) + RM.SLOTS
          and q == list(range(8)), str((hex(node), lst, q)))
    labels = word(RM.REC_B); rec_title = word(RM.REC20 + 4)
    check('RECIPES: record 20 label table → card strings, title text 990, row draw call → card',
          labels < 0x10000 and rec_title == RM.TITLE and tgt(RM.DRAW_SITE) < 0x10000, hex(labels))
    mu.mem_write(0x130000 + 819 * 10, struct.pack('<I', 64))
    bad = []
    for k, r in enumerate(part.recipes):
        rr = call(tgt(RM.DRAW_SITE), [2, 3 + k, word(labels + 4 * k)], stop=0x1488808)
        g = struct.unpack(f'<{len(r.name) + 1}H', bytes(mu.mem_read(0x12b99be, 2 * (len(r.name) + 1))))
        if rr[0] != 'ok' or bytes(x - 0xe100 for x in g[:-1]) != r.name.encode() or g[-1]: bad.append((r.key, rr[0], g[:6]))
    rr = call(tgt(RM.DRAW_SITE), [2, 3, word(labels + 4 * n)], stop=RM.DRAW_FN)
    check(f'CUSTOM/RECIPES: C1-C7 labels = texts 991-997 (to the stock draw); rows draw {[r.name for r in part.recipes]} (glyphs)',
          not bad and rr[0] == 'ok' and [word(labels + 4 * (n + i)) for i in range(7)] == list(range(991, 998)), str((bad, rr[0])))
    # OS services the load reaches (kernel calls the emulator has no kernel for): return 0 at once
    OS = {0x96fe00, 0x96fdd4}
    def os_ret(uc, a, s_, u):
        if a in OS: uc.reg_write(UC_ARM_REG_R0, 0); uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
    for a in OS: mu.hook_add(UC_HOOK_CODE, os_ret, begin=a, end=a)
    get = lambda setting, slot: call(0x78fb50, [setting, 0, 0, slot])[1][0]
    put = lambda setting, v, slot: call(0x793814, [setting, v, 0, slot])
    active = call(0x792fe4, [])[1][0]
    DR_NOW = 0x9cb428                              # the pipeline's DR (internal value), set by the load (0x77ddf8)
    mu.mem_write(0x9cb300, struct.pack('<I', 0x1d))   # a shooting mode whose DR the load saves (table 0x77a3b4)
    SETTINGS = [0x3d, 0x43, 0x130, 0x48, 0x49, 0x4a, 0x4b, 0x39]
    for k, r in enumerate(part.recipes):
        w, sh = part.writes[r.key]
        for slot in range(7):                      # C1-C7 and the active settings hold something else
            for setting, v in w: put(setting, (slot + 1) % 3 if v != (slot + 1) % 3 else 2, slot)
        for setting, v in w: put(setting, 1 if v != 1 else 2, active)
        for setting, v in sh: put(setting, 5 if v != 5 else 4, active)   # a shift the recipe must change
        slots_before = [[get(s_, slot) for s_ in SETTINGS] for slot in range(7)]
        if r.key == 'reset':                       # RESET = what the getter answers for a default request
            dflt = [call(0x78fb50, [s_, 0, 1, 0])[1][0] for s_, _ in w]
            check('reset: codes = the getter\'s defaults (slot settings), WB SHIFT stored 9 (0)',
                  [v for _, v in w] == dflt and [v for _, v in sh] == [9, 9], str(([v for _, v in w], dflt, sh)))
        iso = get(0x103, active)
        check(f'{r.key}: getter on its virtual slot = recipe; other settings from the active ones (ISO)',
              all(get(s_, RM.VSLOT + k) == v for s_, v in w) and get(0x103, RM.VSLOT + k) == iso,
              str([get(s_, RM.VSLOT + k) for s_, _ in w]))
        mu.mem_write(RM.CUR_SLOT, bytes([3])); mu.mem_write(DR_NOW, struct.pack('<I', 0x55))
        res = call(0xf22e00, [0xa3, RM.FIRST_ROW + k], count=20_000_000)
        check(f'{r.key}: real menu handler FUN_00f22e00(0xa3, {RM.FIRST_ROW + k}) returns', res[0] == 'ok', str(res))
        act = {s_: get(s_, active) for s_, _ in w}
        dr_int = call(0x78a9ec, [0x42, dict(w)[0x43], 1, 3])[1][0]
        check(f'{r.key}: active settings = recipe (FILM SIM, DR, WB, COLOR, SHARP, H, S, NR), pipeline DR {dr_int}',
              all(act[s_] == v for s_, v in w) and word(DR_NOW) == dr_int,
              str(({hex(x): v for x, v in act.items()}, hex(word(DR_NOW)))))
        shg = {s_: get(s_, active) for s_, _ in sh}
        check(f'{r.key}: AUTO WB SHIFT R {r.red:+d} / B {r.blue:+d} (stored {[v for _, v in sh]})',
              all(shg[s_] == v for s_, v in sh), str(shg))
        slots_after = [[get(s_, slot) for s_ in SETTINGS] for slot in range(7)]
        check(f'{r.key}: C1-C7 untouched, the editor\'s slot byte back to 3',
              slots_before == slots_after and bytes(mu.mem_read(RM.CUR_SLOT, 1))[0] == 3, str(bytes(mu.mem_read(RM.CUR_SLOT, 1))))
        for setting, v in sh: put(setting, 9, active)
        res = call(0xf22e00, [0xa3, 2], count=20_000_000)
        check(f'{r.key}: picking C3 in the same list (FUN_00f22e00(0xa3, 2)) loads C3, WB SHIFT untouched',
              res[0] == 'ok' and [get(s_, active) for s_ in SETTINGS if s_ != 0x43] == [x for s_, x in zip(SETTINGS, slots_before[2]) if s_ != 0x43]
              and all(get(s_, active) == 9 for s_, _ in sh), str(([get(s_, active) for s_ in SETTINGS], slots_before[2])))
# ---- 6 CC PATCH page (--recipes KEYS --cc-menu)
if SLOT_KEYS and CC_MENU:
    from classic_chrome.config.film_sims import MENU_RECIPES
    from classic_chrome.engine.firmware import Firmware
    from classic_chrome.features import cc_menu as CM, recipes_menu as RM
    st['phase'] = 'tests'; mu.mem_write(0xe0ec80, b2p)
    part = CM.CCMenu([MENU_RECIPES[k] for k in SLOT_KEYS], SIMS_ON); part.check(Firmware(dat, flash))
    n = len(part.recipes)
    tgt = lambda at: (lambda w: at + 8 + 4 * ((w & 0xffffff) - ((w & 0x800000) << 1)))(word(at))
    def pairs(a):
        out = []
        while word(a) != CM.END: out.append((word(a), word(a + 4))); a += 8
        return out
    sl = word(CM.SHOOT_NODE + 0x14); rl = word(CM.ROOT_NODE + 0x14)
    sp_, rp = pairs(sl), pairs(rl)
    node = sp_[36][1] if len(sp_) > 36 else 0
    k90 = [v for v, _ in rp].index(90) if rp else -1
    recs = part.records(); nrec = len(recs)
    check(f'CC: SHOOTING list → copy in the gap: stock 36 items + {[i for _, i, _ in recs]} (100 = card node {{1, 0xa3, 7, 0, '
          'SHOOTING, rows 8+}})',
          sl == CM.SHOOT_GAP and len(sp_) == 36 + nrec and sp_[:36] == part.shoot and [v for v, _ in sp_[36:]] == [i for _, i, _ in recs]
          and sp_[36][0] == CM.ITEM
          and [word(node + 4 * i) for i in range(5)] == [1, 0xa3, 7, 0, CM.SHOOT_NODE]
          and [v for v, _ in pairs(word(node + 0x14))] == list(range(8, 8 + n)), str((hex(sl), len(sp_))))
    check('CC: root list → copy: (101, SHOOTING) right after (90, SHOOTING), the other 11 entries unchanged',
          rl == CM.ROOT_GAP and len(rp) == 12 and rp[k90 + 1] == (CM.ROOT_VALUE, CM.SHOOT_NODE)
          and rp[:k90 + 1] + rp[k90 + 2:] == part.root, str(rp))
    # module 0x41 (the module hook ran in the boot section above: tables + COPY)
    by = lambda a: bytes(mu.mem_read(a, 1))[0]
    lay_want = [len(part.records())] + [b_ for r_, _, _ in part.records() for b_ in (r_, 1)]
    lay_ok = all(by(CM.LAYOUT + 0x60 * v - 2) == 6 and [by(CM.LAYOUT + 0x60 * v + 74 + i) for i in range(len(lay_want))] == lay_want
                 for v in CM.VARIANTS)
    RN = CM.REC_NEW
    recs_ok = bytes(mu.mem_read(CM.GAP, RN * 24)) == bytes(mu.mem_read(CM.REC0, RN * 24))   # patched module RAM
    r53 = [word(CM.GAP + RN * 24 + 4 * i) for i in range(6)]
    refs_ok = all(CM.CCMenu._movwt(word(a), word(a + 4)) == CM.GAP for a in CM.REC_REFS)
    S = lambda k: r53[1] + CM.SLOT * (k - 2)            # the card's strings: CC, CC PATCH, RECIPES, names
    info_ok = bytes(mu.mem_read(CM.INFO_GAP, RN * 3)) == bytes(mu.mem_read(CM.INFO, RN * 3)) \
        and list(bytes(mu.mem_read(CM.INFO_GAP + RN * 3, 3))) == [n, n, CM.POPUP_TOP[n]] \
        and all(CM.CCMenu._movwt(word(a), word(a + 4)) == CM.INFO_GAP for a in CM.INFO_REFS)
    check('CC: layout page count 6, page 6 = record 0x50; records + info 0-0x4f copied to the gap, record 0x50 = '
          'RECIPES {n, n, stock start row}; 7 + 5 references → gap', lay_ok and recs_ok and refs_ok and info_ok and r53[0] == RN
          and r53[2] == r53[1] and r53[5] != 0, str((lay_ok, recs_ok, refs_ok, info_ok, [hex(x) for x in r53])))
    r = [call(0x1476b8c, [0, 5, 0])[1][0], call(0x1479320, [0, 5, 0])[1][0], call(0x1475f18, [0])[1][0],
         [call(0x1479a0c, [0, 5, 0, i])[1][0] for i in range(n)], call(0x1478470, [0, 5, 0])[1][0],
         call(0x14796fc, [0, 5, 0])[1][0], call(0x1476b8c, [0, 2, 0])[1][0], call(0x1478470, [0, 2, 0])[1][0]]
    check('CC: real lookups: page 6 row 1 = record 0x50, title "RECIPES" (text and graphic word), n rows, 6 pages, labels = the '
          'names; page 3 row 1 still record 20 with 7 rows',
          r[0] == RN and r[1] == S(2) and r[2] == 6 and r[3] == [S(3 + i) for i in range(n)] and r[4] == n
          and r[5] == S(2) and r[6] == 20 and r[7] == 7,
          str([hex(x) if isinstance(x, int) else [hex(y) for y in x] for x in r]))
    def glyphs(name):
        g = struct.unpack(f'<{len(name) + 1}H', bytes(mu.mem_read(0x12b99be, 2 * (len(name) + 1))))
        return all(0xe100 <= x < 0xe200 for x in g[:-1]) and bytes(x - 0xe100 for x in g[:-1]) == name.encode() \
            and not g[-1] or [hex(x) for x in g]
    mu.mem_write(0x12b99be, bytes(64))
    d1 = call(CM.DRAW_FN, [9, 1, S(1)], stop=0x1488808); g1 = glyphs('CC PATCH')
    d2 = call(CM.DRAW_FN, [9, 1, 0x20e], stop=0x1433480)
    mu.mem_write(0x12b99be, bytes(64)); sp0 = 0x1e00000
    b1 = call(CM.BOX_FN, [3, 0, 4, 5], sp=sp0, stop=0x1488808, stack=struct.pack('<3I', 1, 2, S(2))); g2 = glyphs('RECIPES')
    b2_ = call(CM.BOX_FN, [3, 0, 4, 5], sp=sp0, stop=CM.BOX_FN + 4, stack=struct.pack('<3I', 1, 2, 0x3de))
    check('CC: 0x1433604 and 0x143324c draw our strings ("CC PATCH", "RECIPES"), pass text IDs to the stock code',
          d1[0] == 'ok' and g1 is True and d2[0] == 'ok' and b1[0] == 'ok' and g2 is True and b2_[0] == 'ok',
          str((d1, g1, d2[0], b1, g2, b2_[0])))
    hb = word(CM.HDR_SITE); hdr = CM.HDR_SITE + 8 + 4 * ((hb & 0xffffff) - ((hb & 0x800000) << 1))
    def title(kind, page):
        mu.reg_write(UC_ARM_REG_R6, page); mu.reg_write(UC_ARM_REG_R8, 0)
        call(hdr, [0, 0, 0, 0x1474b0c, kind, 0]); return mu.reg_read(UC_ARM_REG_R8)
    t = [title(0, 5), title(1, 5), title(0, 4), title(4, 5), title(6, 0)]
    check('CC: header title: SHOOTING page 6 → "CC PATCH", pages 1-5 and other menus stock',
          t == [S(1), S(1), 0x20e, 0x47a, 0xc] and hb >> 24 == 0x9b, str([hex(x) for x in t]))
    # whole screens through the real code (renderer 0x1488808 stubbed): strip, page 6, header
    seen = {'str': [], 'txt': []}
    def scr(uc, a, s_, u):
        if a == 0x14328fc:
            p_ = uc.reg_read(UC_ARM_REG_R0)
            seen['str'].append((bytes(uc.mem_read(p_, 24)).split(b'\0')[0], uc.reg_read(UC_ARM_REG_R2)))
            seen.setdefault('strx', []).append((bytes(uc.mem_read(p_, 24)).split(b'\0')[0], uc.reg_read(UC_ARM_REG_R1), uc.reg_read(UC_ARM_REG_R2)))
        elif a == 0x1433480:
            seen['txt'].append((uc.reg_read(UC_ARM_REG_R1) & 0xff, uc.reg_read(UC_ARM_REG_R2)))
            seen.setdefault('txtcol', []).append((uc.reg_read(UC_ARM_REG_R0) & 0xff, uc.reg_read(UC_ARM_REG_R1) & 0xff, uc.reg_read(UC_ARM_REG_R2)))
        elif a == 0x1488808:
            sp_ = uc.reg_read(UC_ARM_REG_SP)
            seen.setdefault('gfx', []).append((uc.reg_read(UC_ARM_REG_R0) & 0xffff, uc.reg_read(UC_ARM_REG_R1) & 0xffff,
                                                struct.unpack('<I', bytes(uc.mem_read(sp_ + 4, 4)))[0]))
            uc.reg_write(UC_ARM_REG_R0, 0); uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
    hs = [mu.hook_add(UC_HOOK_CODE, scr, begin=a, end=a) for a in (0x14328fc, 0x1433480, 0x1488808)]
    def screen(fn, regs):
        seen['str'].clear(); seen['txt'].clear(); seen['gfx'] = []; res = call(fn, regs, count=30_000_000)
        return res[0], list(seen['str']), list(seen['txt']), list(seen['gfx'])
    strips = {sel_: (screen(0x1472a1c, [0, 2, st_, sel_]), st_) for st_ in (1, 2) for sel_ in (0, 5)}
    sb, sc = screen(0x14834d0, [0, 2, 5, 0]), screen(0x14746b8, [0, 5])
    sb1 = screen(0x14834d0, [0, 2, 5, 1])                 # cursor elsewhere (e.g. in the strip): title via word 2
    ref = screen(0x14834d0, [0, 2, 2, 0])                 # page 3, cursor on row 1: a stock title in rows 4-5
    def popup(page, row):
        seen['str'].clear(); seen['txt'].clear(); seen['gfx'] = []
        res = call(0x1480984, [0, page, row, 0], count=20_000_000, stack=struct.pack('<2I', 0, 6))
        return res[0], list(seen['str']), list(seen['gfx'])
    p_ref, p_cc = popup(2, 5), popup(5, 0)             # SHOOT WITHOUT LENS (ON / OFF, [2, 2, 7]) vs RECIPES
    frames = {}
    def frm(uc, a_, s_, u):
        if a_ == 0x14327ec: frames.setdefault('f', []).append([uc.reg_read(r_) & 0xffff for r_ in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)])
    hf = mu.hook_add(UC_HOOK_CODE, frm, begin=0x14327ec, end=0x14327ec)
    def frame(page, row):
        frames['f'] = []; mu.mem_write(0x12af308, struct.pack('<I', 7))
        call(0x14812ac, [0, 2, page, row], count=30_000_000, stack=struct.pack('<2I', 0, 0)); return frames['f'][:1]
    f_ref, f_cc = frame(2, 5), frame(5, 0)
    mu.hook_del(hf); mu.mem_write(0x12af308, struct.pack('<I', 0))
    pb = screen(0x1472a1c, [4, 2, 2, 0])                  # playback strip: 2 + 3 icons, stock rows
    for h in hs: mu.hook_del(h)
    want_y = [CM.TOP + CM.STEP * i for i in range(9)]
    bad = []
    for sel_, (sa, st_) in strips.items():
        ys = [y for x, y, g in sa[3]]
        ids = [g for x, y, g in sa[3]]
        cc = [(x, y, g) for x, y, g in sa[3] if g == CM.CC_GLYPH]
        other = [y for x, y, g in sa[3] if g != CM.CC_GLYPH]
        if sa[0] != 'ok' or len(ys) != 9 or other != want_y[:5] + want_y[6:] or len(cc) != 1 or ids.index(CM.CC_GLYPH) != 5 \
                or cc[0][:2] != (CM.CC_X, want_y[5] + CM.CC_DY) or sa[2]:
            bad.append((st_, sel_, sa))
    check('CC: real tab strip (both icon sets, CC selected or not): 9 icons at 48 + 42·i px, the 6th = Classic '
          'Chrome glyph 1215 at its calibrated place, SET-UP icons 7-9; nothing through the row-based draw', not bad, str(bad[:1]))
    check('CC: playback strip unchanged (5 icons through the stock row-based draw, rows 3-11)',
          pb[0] == 'ok' and [r_ for r_, _ in pb[2]] == [3, 5, 7, 9, 11], str(pb[:3]))
    # a stock text's renderer y is its vertical centre; 0x14328fc takes the glyphs' top (camera photo 2026-11-20)
    ref_y = [y - CM.GLYPH_H // 2 for x, y, g in ref[3] if g == 0x3de]    # SELECT CUSTOM SETTING's title, selected
    first = lambda lst: [e for e in lst if e[0] == b'RECIPES'][:1]
    check('CC: real page draw of page 6: "RECIPES" centred where the stock title is, selected or not; header "CC PATCH"',
          sb[0] == 'ok' and first(sb[1]) == [(b'RECIPES', ref_y[0])] and sb1[0] == 'ok' and first(sb1[1]) == [(b'RECIPES', ref_y[0])]
          and (part.bw or len(sb[1]) == 1) and sc[0] == 'ok' and [x for x, _ in sc[1]] == [b'CC PATCH'], str((sb[1], sb1[1], ref_y, sc[1])))
    ref_xy = [(x, y) for x, y, g in p_ref[2]]
    check('CC: real pop-up frame (FUN_014812ac) = the stock 2-row pop-up\'s', f_cc == f_ref and f_ref, str((f_ref, f_cc)))
    check('CC: real pop-up: RESET / REGGIE\'S where the stock ON / OFF pop-up puts its two labels',
          p_ref[0] == 'ok' and p_cc[0] == 'ok' and [x for x, _ in p_cc[1]] == [r_.name.encode() for r_ in part.recipes]
          and [y for _, y in p_cc[1]] == [y - CM.GLYPH_H // 2 for _, y in ref_xy][:n], str((ref_xy, p_cc[1])))
    # root row rule in each context: current node = the root, rows = the copied list
    STATES = 0x9d1404
    def rule(ctx, mode=0):
        mu.mem_write(0x9d1254, struct.pack('<I', CM.ROOT_NODE)); mu.mem_write(0x9d16ac, struct.pack('<I', len(rp)))
        mu.mem_write(STATES, bytes(4 * len(rp)))
        mu.mem_write(CM.CONTEXT, struct.pack('<I', ctx)); mu.mem_write(CM.MODE, struct.pack('<I', mode))
        res = call(tgt(CM.RULE_SITE), [0, 0, 0, 0])
        return res[0], {v: word(STATES + 4 * i) for i, (v, _) in enumerate(rp)}
    r3, r4, r5, r29 = rule(3), rule(4), rule(5), rule(3, 0x29)
    shown = lambda st: sorted(v for v, x in st[1].items() if x != 2)
    check('CC: root rule: shooting context shows 86-90 + 101; playback 91-92; set-up 94-96; mode 0x29 only 86',
          all(x[0] == 'ok' for x in (r3, r4, r5, r29)) and shown(r3) == [86, 87, 88, 89, 90, 101]
          and shown(r4) == [91, 92] and shown(r5) == [94, 95, 96] and shown(r29) == [86],
          str((shown(r3), shown(r4), shown(r5), shown(r29))))
    mu.mem_write(CM.CONTEXT, struct.pack('<I', 3)); mu.mem_write(CM.MODE, struct.pack('<I', 0x1d))
    # picking a recipe on the CC page: the same engine as the RECIPES menu (virtual slot, real load)
    OS = {0x96fe00, 0x96fdd4}
    def os_ret(uc, a, s_, u):
        if a in OS: uc.reg_write(UC_ARM_REG_R0, 0); uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
    for a in OS: mu.hook_add(UC_HOOK_CODE, os_ret, begin=a, end=a)
    get = lambda setting, slot: call(0x78fb50, [setting, 0, 0, slot])[1][0]
    active = call(0x792fe4, [])[1][0]
    for k, rc in enumerate(part.recipes):
        w, sh = part.writes[rc.key]
        for setting, v in w: call(0x793814, [setting, 1 if v != 1 else 2, 0, active])
        res = call(0xf22e00, [0xa3, RM.FIRST_ROW + k], count=20_000_000)
        act = [get(s_, active) for s_, _ in w] + [get(s_, active) for s_, _ in sh]
        check(f'CC: picking {rc.name} (FUN_00f22e00(0xa3, {RM.FIRST_ROW + k})) sets its settings and WB SHIFT',
              res[0] == 'ok' and act == [v for _, v in w] + [v for _, v in sh], str((res[0], act)))
# ---- 7 B&W filter wheel on the CC PATCH page (CUSTOM B&W in the line-up): settings 0x193 / 0x192
if SLOT_KEYS and CC_MENU and part.bw:
    from classic_chrome.features import bw_filter as BW
    S_ = {s: BW.field_addr(s) for s in BW.FIELDS}
    def field(s, bank=0, shadow=False):
        off, lsb, w = BW.FIELDS[s]; a_ = (BW.SHADOW + off) if shadow else BW.field_addr(s, bank)
        return bytes(mu.mem_read(a_, 1))[0] >> lsb & ((1 << w) - 1)
    raw = lambda s, bank=0: bytes(mu.mem_read(BW.field_addr(s, bank), 1))[0]
    nodes = {s: sp_[36 + 1 + j][1] for j, s in enumerate(CM.BW_SETTINGS)}
    ok_nodes = all([word(nodes[s] + 4 * i) for i in range(5)] == [1, s, 7, 0, CM.SHOOT_NODE]
                   and [v for v, _ in pairs(word(nodes[s] + 0x14))] == list(range(BW.VALUES[s])) for s in CM.BW_SETTINGS)
    rec = {s: [word(CM.GAP + CM.BW_RECS[s] * 24 + 4 * i) for i in range(6)] for s in CM.BW_SETTINGS}
    info = {s: list(bytes(mu.mem_read(CM.INFO_GAP + CM.BW_RECS[s] * 3, 3))) for s in CM.BW_SETTINGS}
    labels = {s: [bytes(mu.mem_read(word(rec[s][5] + 4 * i), 24)).split(b'\0')[0].decode() for i in range(BW.VALUES[s])] for s in CM.BW_SETTINGS}
    titles = {s: bytes(mu.mem_read(rec[s][1], 24)).split(b'\0')[0].decode() for s in CM.BW_SETTINGS}
    check('BW: nodes {1, setting, 7, 0, SHOOTING, rows 0..n-1} for 0x193 / 0x192; records 0x51 / 0x52 = {title, stock icon '
          f'(FILM SIMULATION / COLOR), value flag 1, A = B = labels}}; pop-up info {{7, {BW.VALUES[BW.S_COLOUR]}, 3}} (7 visible, as '
          'stock record 4) / {3, 3, 7}',
          ok_nodes and all(rec[s][0] == CM.BW_RECS[s] and rec[s][3] == 1 and rec[s][4] == rec[s][5] and rec[s][2] >> 24 == 0xff
                           and titles[s] == BW.TITLES[s] and labels[s] == BW.LABELS[s] for s in CM.BW_SETTINGS)
          and info == {BW.S_COLOUR: [7, BW.VALUES[BW.S_COLOUR], 3], BW.S_LEVEL: [3, 3, 7]}, str((ok_nodes, titles, labels, info, {s: [hex(x) for x in r_] for s, r_ in rec.items()})))
    conv = lambda s, v, frm, to: call(0x78a9ec, [s, v, frm, to])[1][0]
    check('BW: real conversion engine, both settings: row k ↔ stored k ↔ internal k',
          all(conv(s, k, 0, 1) == k and conv(s, k, 1, 0) == k and conv(s, k, 0, 3) == k for s in CM.BW_SETTINGS for k in range(BW.VALUES[s])))
    lk = [(call(0x1476b8c, [0, 5, r_])[1][0], call(0x1478470, [0, 5, r_])[1][0]) for r_ in (1, 2)]
    check('BW: real lookups: page 6 rows 2 / 3 = records 0x51 / 0x52, 7 / 3 visible pop-up rows', lk == [(0x51, 7), (0x52, 3)], str(lk))
    # picking through the real menu code (FUN_00f22e00 default → 0x79ac60 → setter → SETX), the bank's other bits kept
    mu.mem_write(S_[BW.S_COLOUR], bytes([0xa0])); mu.mem_write(S_[BW.S_LEVEL], bytes([0x9f]))
    mu.mem_write(BW.SHADOW + BW.FIELDS[BW.S_COLOUR][0], bytes([0x50])); mu.mem_write(BW.SHADOW + BW.FIELDS[BW.S_LEVEL][0], bytes([0x0f]))
    bad = []; prev = {s: field(s) for s in CM.BW_SETTINGS}
    for s in CM.BW_SETTINGS:
        for row in list(range(BW.VALUES[s])) + [1]:
            other = raw(s) & ~(((1 << BW.FIELDS[s][2]) - 1) << BW.FIELDS[s][1]) & 0xff
            res = call(0xf22e00, [s, row], count=20_000_000)
            if res[0] != 'ok' or field(s) != row or raw(s) & ~(((1 << BW.FIELDS[s][2]) - 1) << BW.FIELDS[s][1]) & 0xff != other \
                    or field(s, shadow=True) != prev[s]:
                bad.append((hex(s), row, res[0], field(s), field(s, shadow=True), prev[s]))
            prev[s] = field(s)
    check('BW: real FUN_00f22e00(setting, row) → the field = row, the byte\'s other bits kept, the shadow bank holds the '
          'previous value (as the stock setter cases), every row of both settings', not bad, str(bad[:3]))
    gw = lambda s: call(0x793048, [s, 0])[1][0]
    call(0xf22e00, [BW.S_COLOUR, 7]); call(0xf22e00, [BW.S_LEVEL, 2])
    g1 = (gw(BW.S_COLOUR), gw(BW.S_LEVEL), call(0x78fb50, [BW.S_COLOUR, 0, 1, 7])[1][0], call(0x78fb50, [BW.S_LEVEL, 0, 1, 7])[1][0])
    cur = [call(0xf1e248, [0, 0, s, 0], count=20_000_000) for s in CM.BW_SETTINGS]
    check(f'BW: real getter (0x793048) = the fields ({BW.LABELS[BW.S_COLOUR][7]}, STRONG), a default request → 0; real cursor FUN_00f1e248 → rows 7 / 2',
          g1 == (7, 2, 0, 0) and [c_[1][0] if c_[0] == 'ok' else c_ for c_ in cur] == [7, 2], str((g1, cur)))
    r1 = call(0x793814, [BW.S_COLOUR, 0x1affffff, 0, 7])[1][0]; d1 = field(BW.S_COLOUR)
    b0 = field(BW.S_COLOUR); r2 = call(0x793814, [BW.S_COLOUR, 5, 1, 7])[1][0]
    check('BW: setter: the "default" value 0x1affffff → 0 (OFF); bank 1 → its own byte (+0x12a), bank 0 untouched; returns 1; '
          'getter of bank 1 reads it', r1 == 1 and d1 == 0 and r2 == 1 and field(BW.S_COLOUR, 1) == 5 and field(BW.S_COLOUR) == b0
          and call(0x78fb50, [BW.S_COLOUR, 1, 0, 7])[1][0] == 5, str((r1, d1, r2, field(BW.S_COLOUR, 1), b0)))
    other = [call(0x793048, [0x3d, 0])[1][0], call(0x793048, [0x48, 0])[1][0]]
    call(0x793814, [0x48, 3, 0, 7]); c48 = call(0x793048, [0x48, 0])[1][0]
    check('BW: stock settings still through the stock getter / setter (FILM SIMULATION read, COLOR written and read)',
          c48 == 3 and all(isinstance(x, int) for x in other), str((other, c48)))
    # the page: value of the selected row on the right, the other rows' icon + value (as stock rows); pop-ups
    call(0xf22e00, [BW.S_COLOUR, 2]); call(0xf22e00, [BW.S_LEVEL, 2])                      # row 2 (IR), STRONG
    L2 = BW.LABELS[BW.S_COLOUR][2].encode()
    hs = [mu.hook_add(UC_HOOK_CODE, scr, begin=a, end=a) for a in (0x14328fc, 0x1433480, 0x1488808)]
    seen['strx'] = []; pg2 = screen(0x14834d0, [0, 2, 5, 1]); s2 = list(seen['strx'])
    seen['strx'] = []; pg3 = screen(0x14834d0, [0, 2, 5, 2]); s3 = list(seen['strx'])
    seen['strx'] = []; p9 = popup(5, 1); x9 = list(seen['strx'])
    seen['strx'] = []; p3 = popup(5, 2); x3 = list(seen['strx'])
    for h in hs: mu.hook_del(h)
    ic = lambda s: [g for x, y, g in (pg3 if s == BW.S_COLOUR else pg2)[3] if x == 100 and g >> 24 == 0xff]
    want2 = [(b'RECIPES', 100), (b'B&W FILTER', 100), (L2, CM.VALUE_X), (b'STRONG', 160)]
    want3 = [(b'RECIPES', 100), (L2, 160), (b'FILTER LEVEL', 100), (b'STRONG', CM.VALUE_X)]
    check(f'BW: real page draw: selected row = title + value at x {CM.VALUE_X}; other row = stock icon (FILM SIMULATION / COLOR) '
          '+ value at x 160 (stock value column)', pg2[0] == 'ok' and pg3[0] == 'ok' and [(a_, b_) for a_, b_, _ in s2] == want2
          and [(a_, b_) for a_, b_, _ in s3] == want3 and part.bw_icon[BW.S_LEVEL] in ic(BW.S_LEVEL) and part.bw_icon[BW.S_COLOUR] in ic(BW.S_COLOUR),
          str((s2, s3, ic(BW.S_LEVEL), ic(BW.S_COLOUR))))
    check(f'BW: real pop-ups: B&W FILTER shows its first 7 of {BW.VALUES[BW.S_COLOUR]} rows (scrolls), FILTER LEVEL WEAK / MEDIUM / STRONG, in the stock '
          'label column, one row (48 px) apart', p9[0] == 'ok' and p3[0] == 'ok'
          and [a_ for a_, _, _ in x9] == [l.encode() for l in BW.LABELS[BW.S_COLOUR][:7]] and [a_ for a_, _, _ in x3] == [l.encode() for l in BW.LABELS[BW.S_LEVEL]]
          and {b_ for _, b_, _ in x9 + x3} == {140} and all(y2 - y1 == 48 for (_, _, y1), (_, _, y2) in zip(x9, x9[1:])), str((x9, x3)))
    call(0xf22e00, [BW.S_COLOUR, 0]); call(0xf22e00, [BW.S_LEVEL, 0])
print('\nRESULT:', 'ALL OK' if ok else 'FAILED'); sys.exit(0 if ok else 1)
