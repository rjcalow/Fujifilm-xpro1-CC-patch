"""CC PATCH: a top-level menu entry of the card's own, after SHOOTING page 5 (2026-11-20; MENUS.md §11).

In the menu's tab strip a 6th icon "CC" follows SHOOTING's five; its page is titled "CC PATCH" and holds the card's
own items. Item 1 is RECIPES (RESET, REGGIE'S, ...): picking one sets the camera's settings to it (recipes_menu.py's
engine). The stock menus are untouched: SELECT CUSTOM SETTING stays on SHOOTING page 3.

How (MENUS.md §11; all checked against the stock words):
  menu tree (list copies built in the gap and their pointers set at module 0x41's init, with the records)
    SHOOTING node 0x779754's list 0x775b0c (36 items) → a copy + (ITEM 100, RECIPES node): visible row 35 = page 6,
      row 1 (page = row / 7, blob2 FUN_00f1c4c4). RECIPES node = {group 1, setting 0xa3, widget 7, parent
      SHOOTING, rows 8 + k}: picked through FUN_00f22e00 case 0xa3 → FUN_00f24ecc → the recipes LOAD.
    root 0x776b24's list 0x77879c (11 page entries) → a copy with (ROOT_VALUE 101, SHOOTING) after 90: the 6th
      visible root entry in the shooting context = page 6 (FUN_00f0f35c / FUN_00f1e248 case 5).
  row rule (blob2): the main root's rule FUN_00f0f3f0 (one caller, `bl` at 0xf20108) hides every entry but the active
    tab's; RULE runs it, then hides 101 outside the shooting context ([0x9cf4b0] != 3) and in mode 0x29 (where
    pages 2-5 are hidden too).
  screen (module 0x41, words at module init)
    kind-0 layout 0x1429d4a, variants 0 and 1: page count (layout - 2) 5 → 6; page 6 = {count n, (record 53, 1)}.
    records: kind 0's records (0x142bcc8, 24 bytes; 53 real ones, and code special-cases indexes up to 0x44) are
      copied at module init (HOOK_INIT call COPY), indexes 0 .. 0x4f byte for byte, into the free gap after module
      0x41 (0x14ba9a0-0x14c0000, zero in both RAM dumps, referenced by no code) with record 0x50 = {53, title "RECIPES", graphic 0 (none), flag, A 0x142fb04, B = our labels}; the 7 movw/movt pairs that
      load 0x142bcc8 are repointed there. The per-record pop-up info (0x142b834, 3 bytes: visible rows, rows, ?;
      5 references) is copied the same way with record 53 = {n, n, 3} (record 20 has {7, 7, 3}).
    title: `ldrls r8, [r3, r4, lsl #2]` at 0x1474730 (header FUN_014746b8, r4 = kind, r6 = page) → HDR: kind 0/1 on
      page 6 → "CC PATCH".
    tab icon: the strip's page-icon draw `bl 0x1433604` at 0x1472cb8 (FUN_01472a1c, column 1, rows 3, 5, ...) →
      STRIP: row 13 (the 6th icon; the table's next set would answer there) → "CC".
    strings: entry hooks on 0x1433604 (text at (col, row)) and 0x143324c (text in a box: titles, pop-up rows) draw
      our ASCII strings with 0x14328fc where a text ID is expected; text IDs go on to the stock code.
  B&W filter wheel (only with CUSTOM B&W in the line-up; bw_filter.py, FINDINGS §18): items 2 and 3 of the page,
    B&W FILTER (OFF + 8 colours) and FILTER LEVEL (WEAK / MEDIUM / STRONG), ordinary pop-up settings of the card's
    own: settings 0x193 / 0x192, nodes {1, setting, 7, 0, SHOOTING, rows 0..n-1}, conversion tables {k, -, k} at
    0x78ba10[setting] (stage B), records 0x51 / 0x52 (labels in A for the page's value and B for the pop-up). The
    stock code does the rest: picking = FUN_00f22e00's default (conversion table, then 0x79ac60 → setter), cursor =
    FUN_00f1e248's default (getter, conversion table back). Stubs: SETX on the setter's first instruction 0x793814
    (stage B: lock the bank like the stock cases, keep the old value in the shadow bank, store, unlock, return 1),
    the getter stub GET answers both settings (a default request: 0), VAL on 0x146ef68 (the page's value index for
    a record: our two records read their field), TXT on 0x1433480 (the page draws the value text there: our
    strings drawn as above).
"""
import struct
from classic_chrome.engine.card import Part
from classic_chrome.features import recipes_menu as RM, bw_filter as BW

SHOOT_NODE, SHOOT_LIST = 0x779754, 0x775b0c
ROOT_NODE, ROOT_LIST = 0x776b24, 0x77879c
ITEM, ROOT_VALUE, AFTER = 100, 101, 90          # free item IDs (MENUS.md §7 f); the root entry goes after page 5's
END = 0x7ffffffe
RULE_SITE, RULE_FN, ROW_STATE = 0xf20108, 0xf0f3f0, 0xf0f2c8
CONTEXT, MODE, MODE_FEW = 0x9cf4b0, 0x9cb300, 0x29
LAYOUT, VARIANTS, PAGES_OLD = 0x1429d4a, (0, 1), 5
REC0, NREC, REC_SIZE = 0x142bcc8, 53, 24
REC_NEW = 0x50                                  # CC's record index: code special-cases kind-0 indexes up to 0x44 (e.g.
                                                # FUN_01475030 gives 0x35 a wide scrolling pop-up), none at 0x45-0x5b
REC_REFS = [0x147469c, 0x14793f4, 0x14797cc, 0x1479ae4, 0x1479e10, 0x1479f00, 0x14820c8]   # movw; movt follows
GAP = 0x14bb000                                 # free RAM after module 0x41 (ends 0x14ba9a0; module 0x42 0x14c0000)
INFO, INFO_SIZE = 0x142b834, 3                  # per-record pop-up info {visible rows, rows, ?} (FUN_01478470 / 01477ce8)
INFO_REFS = [0x1477458, 0x1477cc4, 0x1477e1c, 0x14785a8, 0x1478ba8]
INFO_GAP = GAP + 0x800
SHOOT_GAP, ROOT_GAP = GAP + 0x900, GAP + 0xa40         # list copies (built with the records at module init)
REC_TEMPLATE = 20                               # SELECT CUSTOM SETTING: graphic and A table for the RECIPES row
HDR_SITE, HDR_OLD = 0x1474730, 0x97938104       # ldrls r8, [r3, r4, lsl #2]
STRIP_SITE, ICON_TAB, ICON_SETS = 0x1472cb8, 0x142ebdc, (1, 2)
DRAW_FN, BOX_FN, DRAW_STR = 0x1433604, 0x143324c, 0x14328fc
DRAW_W, BOX_W = 0xe92d4800, 0xe92d4ff0          # push {fp, lr}; push {r4-r8, sb, sl, fp, lr}
SETUP_SITE = 0x1472d88                          # the strip's SET-UP icon draw (`bl 0x1433604`, r1 = row)
GFX, GFX_W, GFX_H = 0x1488808, 0x148c4b0, 0x148c51c          # draw at pixels; a graphic's width / height
TXT_STYLE, TXT_W, TXT_H, COLOUR = 0x148c248, 0x148c178, 0x148c1e0, 0x1432574   # a text's style / size; text colour
CC_GLYPH = 1215                                 # Classic Chrome's film-sim icon text (texts.py: U+F2B9, X-E2 glyph)
TOP, STEP = 48, 42                              # 9 strip icons (100 x 48) in the 8 stock slots: 42 px apart
ICON_W, ICON_H, GLYPH_H = 100, 48, 36           # strip icon size; height of 0x14328fc's glyphs
CC_X, CC_DY = 22, 0                             # CC glyph position in its slot, calibrated on the camera photo
                                                # samples/PXL_20261120_170823624.jpg (x 36, dy 8 sat 14 px right, 8 low)
POPUP_TOP = {1: 9, 2: 7, 3: 7, 4: 5, 5: 5, 6: 4, 7: 3}   # pop-up start row by row count (stock records)
SLOT = 24
TAB, TITLE, RECIPES = 'CC', 'CC PATCH', 'RECIPES'
SIZES = dict(COPY=0x34, RULE=0x44, HDR=0x1c, STRIP=0x20, SETUP=0x18, S_GFX=0x58, S_CC=0x9c, DRAW=0x5c, BOX=0x94)   # stub bytes
# B&W filter wheel (bw_filter.py)
BW_SETTINGS = (BW.S_COLOUR, BW.S_LEVEL)
BW_ITEMS = {BW.S_COLOUR: 102, BW.S_LEVEL: 103}   # free item IDs (MENUS.md §7 f)
BW_RECS = {BW.S_COLOUR: REC_NEW + 1, BW.S_LEVEL: REC_NEW + 2}
CONV_PTRS = 0x78ba10                            # setting → conversion table
SETTER, SETTER_W = 0x793814, 0xe92d48f0         # push {r4, r5, r6, r7, fp, lr}
BANK_LOCK, BANK_UNLOCK = 0x793758, 0x7936b0     # what the setter's own cases call around a bank-0 write
VAL_SITE, VAL_W = 0x146ef68, 0xe52db004         # FUN_0146ef68 (value index by record): str fp, [sp, #-4]!
TXT_FN, TXT_FN_W = 0x1433480, 0xe92d4df0        # text at (col, row): push {r4-r8, sl, fp, lr}
INFO_LONG = 4                                   # stock record 4: a 9-row pop-up, info {7, 9, 3}
BW_SIZES = dict(SETX=0x150, VAL=0x50, TXT=0x5c)
BW_ICON_REC = {BW.S_COLOUR: 8, BW.S_LEVEL: 12}  # icon for the rows not selected: FILM SIMULATION's, COLOR's graphic
VALUE_X = 440                                   # x of the selected row's value (stock values sit at 500, ours are longer)


class CCMenu(RM.RecipesMenu):
    def __init__(self, recipes, sims):
        super().__init__(recipes, sims)
        self.bw = any(s.is_mono and s.mono.get('wheel') for s in sims)   # CUSTOM B&W: the filter wheel items

    def records(self):
        """(record index, item ID, setting or None) of the page's items, in page order."""
        return [(REC_NEW, ITEM, None)] + ([(BW_RECS[s], BW_ITEMS[s], s) for s in BW_SETTINGS] if self.bw else [])

    def names(self):
        out = [TAB, TITLE, RECIPES] + [r.name for r in self.recipes]
        if self.bw: out += [BW.TITLES[s] for s in BW_SETTINGS] + [x for s in BW_SETTINGS for x in BW.LABELS[s]]
        return out

    def check(self, fw):
        self.check_engine(fw)
        fw.expect(SHOOT_NODE + 0x14, SHOOT_LIST, 'SHOOTING node list'); fw.expect(ROOT_NODE + 0x14, ROOT_LIST, 'root list')
        pairs = lambda a: [tuple(fw.words(a + 8 * i, 2)) for i in range(64) if not any(fw.word(a + 8 * j) == END for j in range(i + 1))]
        self.shoot = pairs(SHOOT_LIST); self.root = pairs(ROOT_LIST)
        assert len(self.shoot) == 36 and len(self.root) == 11, (len(self.shoot), len(self.root))
        assert (AFTER, SHOOT_NODE) in self.root and not any(v in (ITEM, ROOT_VALUE) for v, _ in self.shoot + self.root)
        fw.expect(RULE_SITE, self._bl_word(RULE_SITE, RULE_FN), 'root row rule call')
        for v in VARIANTS:
            a = LAYOUT + 0x60 * v
            assert fw.word(a - 2 & ~3) >> 8 * ((a - 2) & 3) & 0xff == PAGES_OLD, f'variant {v}: page count'
            assert all(self._byte(fw, a + 5 * 15 - 1 + i) == 0 for i in range(15)), f'variant {v}: page 6 not free'
        for at in REC_REFS:
            assert self._movwt(fw.word(at), fw.word(at + 4)) == REC0, hex(at)
        assert [fw.word(REC0 + REC_SIZE * i) for i in range(NREC)] == list(range(NREC)), 'kind-0 records'
        for at in INFO_REFS:
            assert self._movwt(fw.word(at), fw.word(at + 4)) == INFO, hex(at)
        self.info_template = [self._byte(fw, INFO + INFO_SIZE * REC_TEMPLATE + i) for i in range(INFO_SIZE)]
        assert self.info_template == [7, 7, 3], self.info_template
        assert (REC_NEW + 1) * REC_SIZE <= INFO_GAP - GAP and (REC_NEW + 1) * INFO_SIZE <= SHOOT_GAP - INFO_GAP
        self.rec_template = fw.words(REC0 + REC_SIZE * REC_TEMPLATE, 6)
        fw.expect(HDR_SITE, HDR_OLD, 'header title load')
        fw.expect(STRIP_SITE, self._bl_word(STRIP_SITE, DRAW_FN), 'tab-strip icon draw')
        fw.expect(SETUP_SITE, self._bl_word(SETUP_SITE, DRAW_FN), 'tab-strip SET-UP icon draw')
        assert any(s_.icon_id == CC_GLYPH for s_ in self.on.values()), 'the CC icon needs Classic Chrome in the line-up'
        fw.expect(DRAW_FN, DRAW_W, 'text draw entry'); fw.expect(BOX_FN, BOX_W, 'text-in-box draw entry')
        t = fw.words(ICON_TAB, 48)
        self.icon6 = {s: t[s * 15 + 15:s * 15 + 18] for s in ICON_SETS}   # what the strip reads for a 6th page
        if self.bw:
            for s in BW_SETTINGS: fw.expect(CONV_PTRS + 4 * s, 0, f'setting {s:#x}: no conversion table (free)')
            assert not any(v in BW_ITEMS.values() for v, _ in self.shoot + self.root), 'B&W item IDs in use'
            fw.expect(SETTER, SETTER_W, 'setter: push {r4-r7, fp, lr}')
            fw.expect(VAL_SITE, VAL_W, 'FUN_0146ef68 entry'); fw.expect(TXT_FN, TXT_FN_W, 'FUN_01433480 entry')
            assert [self._byte(fw, INFO + INFO_SIZE * INFO_LONG + i) for i in range(INFO_SIZE)] == [7, 9, 3], 'record 4 info'
            assert len(self.records()) <= 7, 'page 6 holds 7 items'
            self.bw_icon = {s: fw.word(REC0 + REC_SIZE * r + 8) for s, r in BW_ICON_REC.items()}
            assert all(g >> 24 == 0xff for g in self.bw_icon.values()), self.bw_icon
        self.fw = fw

    @staticmethod
    def _byte(fw, a):
        return fw.word(a & ~3) >> 8 * (a & 3) & 0xff

    @staticmethod
    def _movwt(w1, w2):
        dec = lambda w: ((w >> 4) & 0xf000) | (w & 0xfff)
        return dec(w1) | dec(w2) << 16

    @staticmethod
    def _imm(word, v):
        return word & 0xfff0f000 | (v & 0xf000) << 4 | v & 0xfff

    def allocate(self, alloc):
        n = len(self.recipes)
        self.NODE = alloc(24, 4)
        self.LIST = alloc(8 * (n + 1), 4)
        self.LABELS = alloc(4 * n, 4)
        self.STR = alloc(SLOT * len(self.names()), 4)
        nr = len(self.records())                            # records 0x50 (+ 0x51, 0x52), their info bytes, the list additions
        self.REC = alloc(REC_SIZE * nr + ((INFO_SIZE * nr + 3) & ~3) + 8 * nr + 8 + 8, 4)
        self.OPS = alloc(12 * 9 + 4, 4)                     # COPY's steps {dst, src, bytes}
        self.allocate_engine(alloc)
        for k, size in SIZES.items(): setattr(self, k, alloc(size + (8 if k == 'BOX' and self.bw else 0), 4))
        if self.bw:
            self.BWN = {s: alloc(24, 4) for s in BW_SETTINGS}                     # nodes
            self.BWL = {s: alloc(8 * BW.VALUES[s] + 8, 4) for s in BW_SETTINGS}   # row lists
            self.BWT = {s: alloc(12 * BW.VALUES[s] + 12, 4) for s in BW_SETTINGS} # conversion tables
            self.BWA = {s: alloc(4 * BW.VALUES[s], 4) for s in BW_SETTINGS}       # labels (A and B)
            for k, size in BW_SIZES.items(): setattr(self, k, alloc(size, 4))

    def allocate_engine(self, alloc):          # recipes LOAD / GET, sized to their code (the filler is nearly full)
        n = len(self.recipes)
        self.LOADER = alloc(0x30 + 0x40 * n, 4)
        self.GTAB = alloc(32 * n, 4)                        # GET's answers: 8 x {u16 setting, u16 code} per recipe
        self.GET = alloc(0x50 + (0x80 if getattr(self, 'bw', False) else 0), 4)

    def write_engine(self, L, asm):
        """LOAD as recipes_menu.py; GET table-driven (smaller than recipes_menu.py's)."""
        n = len(self.recipes)
        imm = lambda r, v: f'movw {r}, #{v & 0xffff}' + (f'\n    movt {r}, #{v >> 16}' if v >> 16 else '')

        def put(at, b, size):
            assert len(b) <= size, (hex(at), len(b), size)
            L[at:at + len(b)] = b
        code = [f'sub ip, r0, #{RM.FIRST_ROW}', f'cmp ip, #{n}', f'bhs {RM.LOAD:#x}',
                'push {r4, r5, r6, lr}', 'mov r6, ip', imm('r4', RM.CUR_SLOT), 'ldrb r5, [r4]',
                imm('r0', RM.VSLOT), 'add r0, r0, r6', f'bl {RM.LOAD:#x}', 'strb r5, [r4]']
        for k in range(n): code += [f'cmp r6, #{k}', f'beq post{k}']
        code += ['pop {r4, r5, r6, pc}']
        for k, r in enumerate(self.recipes):
            code.append(f'post{k}:')
            for setting, v in self.writes[r.key][1]:
                code += [imm('r0', setting), imm('r1', v), 'mov r2, #0', f'bl {RM.SET_ACTIVE:#x}']
            code += [imm('r0', RM.MODE), 'ldr r0, [r0]', f'bl {RM.WB_APPLY:#x}', 'pop {r4, r5, r6, pc}']
        put(self.LOADER, asm('\n    '.join(code), self.LOADER), self.GTAB - self.LOADER)
        tab = b''
        for r in self.recipes:
            w = self.writes[r.key][0]
            assert len(w) == 8
            tab += b''.join(struct.pack('<HH', st, v) for st, v in w)
        put(self.GTAB, tab, 32 * n)
        bw = ''
        if self.bw:
            # r0 = setting, r1 = bank, r2 = 1 for a default request, r3 = slot: our settings → their field (0 by default)
            for s in BW_SETTINGS:
                bw += f'''
    movw ip, #{s:#x}
    cmp r0, ip
    beq g_{s:x}'''
            bw += '''
    b g_main'''
            for s in BW_SETTINGS:
                off, lsb, w = BW.FIELDS[s]
                bw += f'''
g_{s:x}:
    cmp r2, #1
    moveq r0, #0
    bxeq lr
    {imm('r0', BW.BANK + off)}
    movw ip, #{BW.BANK_STRIDE}
    mla r0, ip, r1, r0
    ldrb r0, [r0]
    ubfx r0, r0, #{lsb}, #{w}
    cmp r0, #{BW.VALUES[s] - 1}
    movhi r0, #0
    bx lr'''
            bw += '''
g_main:'''
        put(self.GET, asm(f'''{bw}
    sub ip, r3, #{RM.VSLOT & 0xff000000:#x}
    sub ip, ip, #{RM.VSLOT & 0x00ff0000:#x}
    cmp ip, #{n}
    bhs g_stock
    push {{r4, r5, r6}}
    {imm('r4', self.GTAB)}
    add r4, r4, ip, lsl #5
    mov r5, #8
g_loop:
    ldrh r6, [r4], #2
    ldrh ip, [r4], #2
    cmp r6, r0
    moveq r0, ip
    popeq {{r4, r5, r6}}
    bxeq lr
    subs r5, r5, #1
    bne g_loop
    pop {{r4, r5, r6}}
    mov r3, #7
g_stock:
    push {{r4, fp, lr}}
    b {RM.GETTER + 4:#x}''', self.GET), 0x50 + (0x80 if self.bw else 0))

    def s(self, k):
        return self.STR + SLOT * k

    def write(self, L, asm, bl):
        n = len(self.recipes)
        imm = lambda r, v: f'movw {r}, #{v & 0xffff}' + (f'\n    movt {r}, #{v >> 16}' if v >> 16 else '')

        def put(at, b, size):
            assert len(b) <= size, (hex(at), len(b), size)
            L[at:at + len(b)] = b
        pk = lambda prs: b''.join(struct.pack('<II', *p) for p in prs) + struct.pack('<II', END, 0)
        put(self.NODE, struct.pack('<6I', 1, 0xa3, 7, 0, SHOOT_NODE, self.LIST), 24)
        put(self.LIST, pk([(RM.FIRST_ROW + k, 0) for k in range(n)]), 8 * (n + 1))
        put(self.LABELS, struct.pack(f'<{n}I', *(self.s(3 + k) for k in range(n))), 4 * n)
        names = self.names()
        assert all(len(x) < SLOT and x.isascii() for x in names), names
        put(self.STR, b''.join(x.encode('ascii').ljust(SLOT, b'\0') for x in names), SLOT * len(names))
        t = self.rec_template
        recs = self.records(); nrec = len(recs)
        # word 1 = title text (the selected row), word 2 = title graphic (the other rows): both our string
        rec_b = struct.pack('<6I', REC_NEW, self.s(2), self.s(2), t[3], t[4], self.LABELS)
        info = [n, n, POPUP_TOP[n]]
        adds = [(ITEM, self.NODE)]
        if self.bw:
            pk = lambda prs: b''.join(struct.pack('<II', *p) for p in prs) + struct.pack('<II', END, 0)
            first = 3 + n + len(BW_SETTINGS)                                     # first label string
            for j, s in enumerate(BW_SETTINGS):
                nv = BW.VALUES[s]; lab0 = first + sum(BW.VALUES[x] for x in BW_SETTINGS[:j])
                put(self.BWN[s], struct.pack('<6I', 1, s, 7, 0, SHOOT_NODE, self.BWL[s]), 24)
                put(self.BWL[s], pk([(k_, 0) for k_ in range(nv)]), 8 * nv + 8)
                put(self.BWT[s], BW.conv_table(s), 12 * nv + 12)
                put(self.BWA[s], struct.pack(f'<{nv}I', *(self.s(lab0 + k_) for k_ in range(nv))), 4 * nv)
                title = self.s(3 + n + j)
                # word 2 = the graphic of the rows not selected (a stock icon; the value is drawn beside it at x 160);
                # word 3 = 1: the page shows the item's value (FUN_01479e2c; 47 of 53 stock records)
                rec_b += struct.pack('<6I', BW_RECS[s], title, self.bw_icon[s], 1, self.BWA[s], self.BWA[s])
                info += [nv, nv, POPUP_TOP[nv]] if nv <= 7 else [7, nv, 3]       # 9 rows: as stock record 4
                adds.append((BW_ITEMS[s], self.BWN[s]))
        info_at = self.REC + REC_SIZE * nrec
        tail = info_at + ((INFO_SIZE * nrec + 3) & ~3)
        add_b = b''.join(struct.pack('<2I', *a_) for a_ in adds) + struct.pack('<2I', END, 0)
        put(self.REC, rec_b + bytes(info).ljust(tail - info_at, b'\0') + add_b + struct.pack('<2I', ROOT_VALUE, SHOOT_NODE),
            tail - self.REC + len(add_b) + 8)
        k = self.root.index((AFTER, SHOOT_NODE)) + 1          # root entries up to page 5's
        ns, nr = 8 * len(self.shoot), 8 * len(self.root)
        # indexes NREC .. REC_NEW - 1 keep the stock bytes that follow the tables (code reading them sees the same)
        ops = [(GAP, REC0, REC_NEW * REC_SIZE), (GAP + REC_NEW * REC_SIZE, self.REC, REC_SIZE * nrec),
               (INFO_GAP, INFO, REC_NEW * INFO_SIZE), (INFO_GAP + REC_NEW * INFO_SIZE, info_at, INFO_SIZE * nrec),
               (SHOOT_GAP, SHOOT_LIST, ns), (SHOOT_GAP + ns, tail, len(add_b)),
               (ROOT_GAP, ROOT_LIST, 8 * k), (ROOT_GAP + 8 * k, tail + len(add_b), 8),
               (ROOT_GAP + 8 * k + 8, ROOT_LIST + 8 * k, nr - 8 * k + 8)]           # the rest and the END pair
        assert SHOOT_GAP + ns + len(add_b) <= ROOT_GAP and ROOT_GAP + nr + 16 <= GAP + 0x1000
        assert GAP + (REC_NEW + nrec) * REC_SIZE <= INFO_GAP and INFO_GAP + (REC_NEW + nrec) * INFO_SIZE <= SHOOT_GAP
        put(self.OPS, b''.join(struct.pack('<3I', *o) for o in ops) + bytes(4), 12 * len(ops) + 4)
        self.write_engine(L, asm)
        # COPY (HOOK_INIT, module 0x41 in RAM, before its init): run the steps {dst, src, bytes} until dst = 0
        put(self.COPY, asm(f'''
    push {{r0, r1, r2, r3, r4, r5, lr}}
    {imm('r5', self.OPS)}
o_loop:
    ldr r0, [r5], #4
    cmp r0, #0
    beq o_done
    ldr r1, [r5], #4
    ldr r2, [r5], #4
c_loop:
    ldrb r4, [r1], #1
    strb r4, [r0], #1
    subs r2, r2, #1
    bne c_loop
    b o_loop
o_done:
    pop {{r0, r1, r2, r3, r4, r5, pc}}''', self.COPY), SIZES['COPY'])
        # RULE, on the `bl FUN_00f0f3f0` at 0xf20108
        put(self.RULE, asm(f'''
    push {{r4, lr}}
    bl {RULE_FN:#x}
    {imm('r4', CONTEXT)}
    ldr r4, [r4]
    cmp r4, #3
    bne hide
    {imm('r4', MODE)}
    ldr r4, [r4]
    cmp r4, #{MODE_FEW}
    bne done
hide:
    mov r0, #5
    mov r1, #{ROOT_VALUE}
    mov r2, #2
    bl {ROW_STATE:#x}
done:
    pop {{r4, pc}}''', self.RULE), SIZES['RULE'])
        # HDR, by `blls` at 0x1474730 (the stock load, then page 6 of kind 0/1 → our title); flags are free here
        put(self.HDR, asm(f'''
    ldr r8, [r3, r4, lsl #2]
    cmp r4, #1
    bxhi lr
    cmp r6, #{PAGES_OLD}
    bxne lr
    {imm('r8', self.s(1))}
    bx lr''', self.HDR), SIZES['HDR'])
        # STRIP: the strip's two icon draws (`bl 0x1433604`: r0 = 1, r1 = row, r2 = graphic). With 6 SHOOTING pages
        # the strip has 9 icons (100 x 48): draw them TOP + i * STEP pixels down so they fit the 8 stock slots; the 6th
        # (CC) is Classic Chrome's glyph (text 1215), in the selected-row colour when it is the selected page.
        # Page-icon loop 0x1472cb8: sl = page count, r4 = index + 1. SET-UP loop 0x1472d88: rows 15+ only with 6 pages.
        sel = sorted({self.icon6[s_][0] for s_ in ICON_SETS})
        put(self.STRIP, asm(f'''
    cmp sl, #{PAGES_OLD + 1}
    blt {DRAW_FN:#x}
    push {{r4, r5, r6, lr}}
    sub r5, r4, #1
    cmp r4, #{PAGES_OLD + 1}
    beq {self.S_CC:#x}
    b {self.S_GFX:#x}''', self.STRIP), SIZES['STRIP'])
        put(self.SETUP, asm(f'''
    cmp r1, #{3 + 2 * (PAGES_OLD + 1)}
    blt {DRAW_FN:#x}
    push {{r4, r5, r6, lr}}
    sub r5, r1, #3
    lsr r5, r5, #1
    b {self.S_GFX:#x}''', self.SETUP), SIZES['SETUP'])
        # S_GFX: r2 = graphic, r5 = icon index, {r4, r5, r6, lr} pushed: draw at (0, TOP + index * STEP)
        put(self.S_GFX, asm(f'''
    mov r6, #{STEP}
    mul r5, r5, r6
    add r5, r5, #{TOP}
    mov r4, r2
    mov r0, r4
    bl {GFX_W:#x}
    mov r6, r0
    mov r0, r4
    bl {GFX_H:#x}
    mov r3, r0
    mov r2, r6
    mov r1, r5
    mov r0, #0
    sub sp, sp, #16
    mov ip, #0x18
    str ip, [sp]
    str r4, [sp, #4]
    mov ip, #1
    str ip, [sp, #8]
    bl {GFX:#x}
    add sp, sp, #16
    pop {{r4, r5, r6, pc}}''', self.S_GFX), SIZES['S_GFX'])
        # S_CC: the 6th icon: Classic Chrome's glyph, selected-row colour when r2 is a selected-state graphic
        put(self.S_CC, asm(f'''
    {imm('ip', sel[0])}
    cmp r2, ip
    {(imm('ip', sel[1]) + chr(10) + '    cmpne r2, ip') if len(sel) > 1 else ''}
    moveq r0, #0xd
    movne r0, #0xf
    bl {COLOUR:#x}
    mov r6, #{STEP}
    mul r5, r5, r6
    add r5, r5, #{TOP + CC_DY}
    movw r0, #{CC_GLYPH}
    bl {TXT_H:#x}
    push {{r0}}
    movw r0, #{CC_GLYPH}
    bl {TXT_W:#x}
    push {{r0}}
    movw r0, #{CC_GLYPH}
    bl {TXT_STYLE:#x}
    mov r6, r0
    pop {{r2}}
    pop {{r3}}
    mov r0, #{CC_X}
    mov r1, r5
    sub sp, sp, #16
    str r6, [sp]
    movw ip, #{CC_GLYPH}
    str ip, [sp, #4]
    mov ip, #1
    str ip, [sp, #8]
    bl {GFX:#x}
    add sp, sp, #16
    mov r0, #0xf
    bl {COLOUR:#x}
    pop {{r4, r5, r6, pc}}''', self.S_CC), SIZES['S_CC'])
        # DRAW, entry of 0x1433604 (r0 = column, r1 = row, r2 = text): our strings → 0x14328fc
        rng = [imm('ip', self.STR), 'sub ip, r2, ip', f'cmp ip, #{SLOT * len(names)}']
        put(self.DRAW, asm('\n    '.join(rng + [
            'bhs d_stock', 'push {r4, r5, r6, lr}', 'mov r4, r2', 'sxtb r0, r0', 'sxtb r1, r1', 'sub r5, r1, #1',
            'sub r1, r0, #1', 'add r1, r1, r1, lsl #2', 'lsl r1, r1, #2', 'add r2, r5, r5, lsl #1', 'lsl r2, r2, #3',
            'mov r0, r4', 'movw r3, #0xffff', 'sub sp, sp, #8', 'str r3, [sp]', f'bl {DRAW_STR:#x}', 'add sp, sp, #8',
            'pop {r4, r5, r6, pc}', 'd_stock:', 'push {fp, lr}', f'b {DRAW_FN + 4:#x}']), self.DRAW), SIZES['DRAW'])
        # BOX, entry of 0x143324c (r0 = column, r2 = top row, r3 = bottom row, [sp] align, [sp, #4] vertical mode,
        # [sp, #8] text): x = (column - 1) * 20; y = (top - 1) * 24, in vertical mode 2 + (box height - GLYPH_H) / 2:
        # 0x14328fc takes the glyphs' top (camera photo 2026-11-20: with + box / 2 the title hung below its bar)
        put(self.BOX, asm('\n    '.join([
            'ldr ip, [sp, #8]', 'push {r4}', imm('r4', self.STR), 'sub r4, ip, r4', f'cmp r4, #{SLOT * len(names)}',
            'pop {r4}', 'bhs b_stock', 'push {r4, r5, r6, lr}', 'ldr r6, [sp, #20]', 'mov r4, ip', 'sxtb r0, r0',
            'sxtb r2, r2', 'sxtb r3, r3', 'sub r5, r2, #1', 'add r5, r5, r5, lsl #1', 'lsl r5, r5, #3',
            'cmp r6, #2', 'subeq r3, r3, r2', 'addeq r3, r3, #1', 'addeq r3, r3, r3, lsl #1', 'lsleq r3, r3, #3',
            f'subeq r3, r3, #{GLYPH_H}', 'asreq r3, r3, #1', 'addeq r5, r5, r3', 'sub r1, r0, #1', 'add r1, r1, r1, lsl #2', 'lsl r1, r1, #2']
            # column -20 = "the text's own position": the selected row's value (stock: x 500 from the text's attributes)
            + (['cmn r0, #20', f'moveq r1, #{VALUE_X}'] if self.bw else []) + ['mov r2, r5',
            'mov r0, r4', 'movw r3, #0xffff', 'sub sp, sp, #8', 'str r3, [sp]', f'bl {DRAW_STR:#x}',
            'add sp, sp, #8', 'pop {r4, r5, r6, pc}', 'b_stock:', 'push {r4, r5, r6, r7, r8, sb, sl, fp, lr}',
            f'b {BOX_FN + 4:#x}']), self.BOX), SIZES['BOX'] + (8 if self.bw else 0))
        if self.bw: self.write_bw(L, asm, put, imm, rng)

    def write_bw(self, L, asm, put, imm, rng):
        # SETX, on the setter's first instruction (blob1, stage B): r0 = setting, r1 = value (0x1affffff = default),
        # r2 = bank, r3 = slot. Bank 0 as the stock cases do it: lock the bank, previous bits into the shadow bank, store,
        # unlock; another bank: store. Returns 1 (stored), as the stock cases, so 0x79ac60 commits.
        code = []
        for s in BW_SETTINGS: code += [f'movw ip, #{s:#x}', 'cmp r0, ip', f'beq s_{s:x}']
        code += ['push {r4, r5, r6, r7, fp, lr}', f'b {SETTER + 4:#x}']
        for s in BW_SETTINGS:
            off, lsb, w = BW.FIELDS[s]
            code += [f's_{s:x}:', 'push {r4, r5, r6, lr}', 'mov r5, r1', 'mvn r4, #0xe5000000', 'cmp r5, r4', 'moveq r5, #0',
                     f'cmp r5, #{BW.VALUES[s] - 1}', 'movhi r5, #0', 'mov r6, r2', 'cmp r6, #0', f'bne s_{s:x}_bank',
                     imm('r0', BW.BANK), f'bl {BANK_LOCK:#x}', imm('r4', BW.BANK + off), 'ldrb r0, [r4]',
                     imm('r1', BW.SHADOW + off), 'ldrb r2, [r1]', f'ubfx r3, r0, #{lsb}, #{w}', f'bfi r2, r3, #{lsb}, #{w}',
                     'strb r2, [r1]', f'bfi r0, r5, #{lsb}, #{w}', 'strb r0, [r4]', imm('r0', BW.BANK), f'bl {BANK_UNLOCK:#x}',
                     f'b s_{s:x}_done', f's_{s:x}_bank:', imm('r4', BW.BANK + off), f'movw r1, #{BW.BANK_STRIDE}',
                     'mla r4, r1, r6, r4', 'ldrb r0, [r4]', f'bfi r0, r5, #{lsb}, #{w}', 'strb r0, [r4]',
                     f's_{s:x}_done:', 'mov r0, #1', 'pop {r4, r5, r6, pc}']
        put(self.SETX, asm('\n    '.join(code), self.SETX), BW_SIZES['SETX'])
        # VAL, on FUN_0146ef68 (module 0x41: r0 = record index → the value's position in the record's A table)
        code = []
        for s in BW_SETTINGS: code += [f'cmp r0, #{BW_RECS[s]:#x}', f'beq v_{s:x}']
        code += ['str fp, [sp, #-4]!', f'b {VAL_SITE + 4:#x}']
        for s in BW_SETTINGS:
            off, lsb, w = BW.FIELDS[s]
            code += [f'v_{s:x}:', imm('r0', BW.BANK + off), 'ldrb r0, [r0]', f'ubfx r0, r0, #{lsb}, #{w}',
                     f'cmp r0, #{BW.VALUES[s] - 1}', 'movhi r0, #0', 'bx lr']
        put(self.VAL, asm('\n    '.join(code), self.VAL), BW_SIZES['VAL'])
        # TXT, on FUN_01433480 (r0 = column, r1 = row, r2 = text): our strings drawn as DRAW does, the rest stock
        put(self.TXT, asm('\n    '.join(rng + [
            'bhs t_stock', 'push {r4, r5, r6, lr}', 'mov r4, r2', 'sxtb r0, r0', 'sxtb r1, r1', 'sub r5, r1, #1',
            'sub r1, r0, #1', 'add r1, r1, r1, lsl #2', 'lsl r1, r1, #2', 'add r2, r5, r5, lsl #1', 'lsl r2, r2, #3',
            'mov r0, r4', 'movw r3, #0xffff', 'sub sp, sp, #8', 'str r3, [sp]', f'bl {DRAW_STR:#x}', 'add sp, sp, #8',
            'pop {r4, r5, r6, pc}', 't_stock:', 'push {r4, r5, r6, r7, r8, sl, fp, lr}', f'b {TXT_FN + 4:#x}']),
            self.TXT), BW_SIZES['TXT'])

    def markers(self):
        out = [self.getter_marker()]
        if self.bw:
            out += [(SETTER, SETTER_W, struct.unpack('<I', self.asm(f'b {self.SETX:#x}', SETTER))[0])]
            out += [(CONV_PTRS + 4 * s, 0, self.BWT[s]) for s in BW_SETTINGS]
        return out

    def blob2_words(self):
        return super().blob2_words() + [(RULE_SITE, self._bl_word(RULE_SITE, RULE_FN), self.bl(RULE_SITE, self.RULE), 0)]

    def module_words(self):
        fw, n = self.fw, len(self.recipes)
        byte_set = {}
        recs = self.records()
        for v in VARIANTS:
            a = LAYOUT + 0x60 * v
            byte_set[a - 2] = PAGES_OLD + 1
            p = a + 5 * 15 - 1
            byte_set[p] = len(recs)
            for i, (rec, _, _) in enumerate(recs):
                byte_set[p + 1 + 2 * i] = rec
                byte_set[p + 2 + 2 * i] = 1
        words = {}
        for a, val in byte_set.items():
            w = a & ~3
            old = words.get(w, (fw.word(w),) * 2)
            words[w] = (old[0], old[1] & ~(0xff << 8 * (a & 3)) | val << 8 * (a & 3))
        out = [(w, o, nw) for w, (o, nw) in sorted(words.items())]
        # the SHOOTING and root list pointers (blob1 data) → the copies COPY builds in the gap; set together with
        # the records at module 0x41's init (no menu can open before the menu module runs)
        out += [(SHOOT_NODE + 0x14, SHOOT_LIST, SHOOT_GAP), (ROOT_NODE + 0x14, ROOT_LIST, ROOT_GAP)]
        for refs, to in ((REC_REFS, GAP), (INFO_REFS, INFO_GAP)):
            for at in refs:
                w1, w2 = fw.word(at), fw.word(at + 4)
                out += [(at, w1, self._imm(w1, to & 0xffff)), (at + 4, w2, self._imm(w2, to >> 16))]
        blls = 0x9b000000 | (((self.HDR - HDR_SITE - 8) >> 2) & 0xffffff)
        out += [(HDR_SITE, HDR_OLD, blls),
                (STRIP_SITE, self._bl_word(STRIP_SITE, DRAW_FN), self.bl(STRIP_SITE, self.STRIP)),
                (SETUP_SITE, self._bl_word(SETUP_SITE, DRAW_FN), self.bl(SETUP_SITE, self.SETUP)),
                (DRAW_FN, DRAW_W, struct.unpack('<I', self.asm(f'b {self.DRAW:#x}', DRAW_FN))[0]),
                (BOX_FN, BOX_W, struct.unpack('<I', self.asm(f'b {self.BOX:#x}', BOX_FN))[0])]
        if self.bw:
            out += [(VAL_SITE, VAL_W, struct.unpack('<I', self.asm(f'b {self.VAL:#x}', VAL_SITE))[0]),
                    (TXT_FN, TXT_FN_W, struct.unpack('<I', self.asm(f'b {self.TXT:#x}', TXT_FN))[0])]
        return {0x41: out}

    def module_init_calls(self):
        return {0x41: [self.COPY]}

    def texts(self):
        return {}
