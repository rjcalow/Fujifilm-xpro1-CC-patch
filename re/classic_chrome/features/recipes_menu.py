"""RECIPES menu: film-simulation recipes as a shooting-menu item of their own (2026-11-20).

Shooting menu page 3, row 1 (stock SELECT CUSTOM SETTING) becomes **CUSTOM/RECIPES**: its list holds the recipes
first, then CUSTOM 1-7 as on stock. Picking a slot loads it as before; picking a recipe sets the camera's own settings to it (FILM SIMULATION, DYNAMIC RANGE, WHITE BALANCE, COLOR, SHARPNESS,
HIGHLIGHT TONE, SHADOW TONE, NOISE REDUCTION, and the WB SHIFT of AUTO white balance). The settings are then the
camera's current settings, visible and changeable in the menus as usual. The Q menu's SELECT CUSTOM SETTING (its own
node 0x7761cc) and EDIT/SAVE CUSTOM SETTING are untouched.

How (static analysis + emulator, 2026-11-20; MENUS.md / MENU_MAP.md):
  menu tree   the shooting page node's list pairs item 22 with node 0x7762cc (setting 0xa3, rows 0-6) at
              0x775b88; that child pointer → our node (copy: same group / setting / widget / parent) whose list
              holds rows 8, 9, ... (one per recipe), then 0-6 (C1-C7, stock). The cursor (FUN_00f1e248 case 0xa3 = the
              last-loaded slot, byte 0x9d1b6c) lands on a C row as on stock. The Q menu's node is not touched.
  screen      module 0x41, kind 0, record 20 {item 20, title text 990, graphic, flag, A 0x142fb04, B 0x142aaf8}: the
              pop-up draws row i with FUN_0147ea98 → `bl 0x1433604` at 0x147eacc (r0 = column, r1 = row, r2 = B[i]).
              B → our table: string pointers, then the stock texts 991-997 for C1-C7; the call goes through DRAW, which draws an ASCII string at the same
              place ((col - 1) * 20, (row - 1) * 24; 0x14328fc as menus.py's DRAW) and passes text IDs to the stock
              code. Title: text 990 ("SELECT CUSTOM SETTING", used only by this record) → "CUSTOM/RECIPES", same icon glyph.
  picking     FUN_00f22e00(0xa3, row) → FUN_00f24ecc(row) → (row != 7) `bl 0xf13e68` at 0xf24ee4 (custom-setting
              load). LOAD (on that `bl`): row 8 + k → the stock load with a virtual slot 0x52430000 + k, then AUTO's
              WB SHIFT (0x79ac60(0x50 / 0x51): FUN_0079e154 / FUN_0079e050's settings for WB mode 0) and white balance
              re-applied (0x7869a4([0x9cb300])), as the WB SHIFT menu does; the load's slot byte 0x9d1b6c (EDIT/SAVE's
              slot, re-loaded by blob2 165298) is put back. Rows 0-6 → the stock load.
  getter      0x78fb50(setting, bank, default?, slot): its first instruction → GET: slot 0x52430000 + k → recipe k's
              stored code for its eight settings, any other setting from the active settings (slot 7); every other
              slot runs the stock getter. So the camera's own load applies the recipe with all its pipeline calls,
              and nothing is written into C1-C7.
Stored codes come from the firmware's tables at build time: a menu position (+2 at the top of every slider, AUTO
first in DYNAMIC RANGE and WHITE BALANCE) → the node's row list → the conversion table's stored value (c0). WB SHIFT:
the row whose internal value (c2) is the shift. ISO and colour temperature stay as they are.
"""
import struct
from classic_chrome.engine.card import Part
from classic_chrome.config.film_sims import STOCK_ROW

SITE, LOAD = 0xf24ee4, 0xf13e68                 # `bl` to the custom-setting load in FUN_00f24ecc
GETTER, GETTER_W = 0x78fb50, (0xe92d4810, 0xe28db008)   # push {r4, fp, lr}; add fp, sp, #8
SET_ACTIVE, WB_APPLY, MODE, CUR_SLOT = 0x79ac60, 0x7869a4, 0x9cb300, 0x9d1b6c
VSLOT = 0x52430000                              # virtual slot of recipe k: VSLOT + k (no caller passes such a slot)
FIRST_ROW = 8                                   # recipe rows 8, 9, ... (0-6 = C1-C7, 7 = BASIC)
SLOTS = list(range(7))                          # the stock rows kept after the recipes: C1-C7
PAGE_PAIR, NODE_OLD = 0x775b88, 0x7762cc        # shooting page list: (22, node) → node
NODE_WORDS = [1, 0xa3, 7, 0, 0x779754]          # group, setting, widget, flag, parent (+ list pointer)
REC20 = 0x142bcc8 + 24 * 20                     # module 0x41 kind-0 record 20: SELECT CUSTOM SETTING
REC_B, B_OLD, TITLE = REC20 + 0x14, 0x142aaf8, 990
DRAW_SITE, DRAW_FN, DRAW_STR = 0x147eacc, 0x1433604, 0x14328fc
TITLE_TEXT = 'CUSTOM/RECIPES'             # keeps the item's icon glyph (U+F191, as "SELECT CUSTOM SETTING")
SLOT = 24                                       # bytes per drawn name
CONV_TABLES = 0x78ba10                          # setting → conversion table {c0, c1, c2} rows
END = 0x7ffffffe
# setting the load reads from the slot, the main-menu setting and node whose list and table give the stored code
FIELDS = {'dr': (0x43, 0x42, 0x778814), 'wb': (0x130, 0x130, 0x779d94), 'color': (0x48, 0x48, 0x777574),
          'sharp': (0x49, 0x49, 0x77af18), 'hi': (0x4a, 0x4a, 0x7799a4), 'lo': (0x4b, 0x4b, 0x775edc),
          'nr': (0x39, 0x39, 0x779cdc)}
FSIM_SETTING, FSIM_TABLE = 0x3d, 0x78f168
SHIFT = {'red': (0x50, 0x4e), 'blue': (0x51, 0x4f)}   # AUTO WB SHIFT setting, menu setting with the conversion table
DR_POS = {'AUTO': 0, '100': 1, '200': 2, '400': 3}
WB_POS = {'AUTO': 0}


class RecipesMenu(Part):
    def __init__(self, recipes, sims):
        self.recipes = list(recipes)
        assert 0 < len(self.recipes) <= 7, '1-7 recipes'
        self.on = {s.key: s for s in sims}
        for r in self.recipes:
            assert r.base in self.on or r.base in STOCK_ROW, f'{r.key}: base {r.base} not in the line-up nor stock'
            assert r.base not in self.on or not self.on[r.base].is_recipe, f'{r.key}: base {r.base} is a recipe'
            assert len(r.name) < SLOT and r.name.isascii(), f'{r.key}: name must be ASCII, at most {SLOT - 1} characters'

    def check(self, fw):
        fw.expect(PAGE_PAIR - 4, 22, 'shooting page: item 22'); fw.expect(PAGE_PAIR, NODE_OLD, 'shooting page: node')
        assert fw.words(NODE_OLD, 5) == NODE_WORDS, 'SELECT CUSTOM SETTING node'
        assert fw.words(REC20, 2) == [20, TITLE], 'record 20'
        fw.expect(REC_B, B_OLD, 'record 20 label table B')
        self.slot_texts = fw.words(B_OLD, len(SLOTS))
        assert self.slot_texts == list(range(991, 998)), self.slot_texts
        assert fw.words(fw.word(NODE_OLD + 0x14), 2 * len(SLOTS) + 1)[::2] == SLOTS + [END], 'stock rows 0-6'
        fw.expect(DRAW_SITE, self._bl_word(DRAW_SITE, DRAW_FN), 'SELECT CUSTOM SETTING row draw')
        self.check_engine(fw)

    def check_engine(self, fw):
        """The parts every recipe placement needs: the load call, the getter, the recipes' stored codes."""
        fw.expect(SITE, self._bl_word(SITE, LOAD), 'SELECT CUSTOM SETTING: bl to the custom-setting load')
        fw.expect(GETTER, GETTER_W[0], 'getter: push {r4, fp, lr}'); fw.expect(GETTER + 4, GETTER_W[1], 'getter: add fp')
        table = lambda setting: fw.word(CONV_TABLES + 4 * setting)

        def rows(t):
            out = []
            while fw.words(t, 3) != [0xffff] * 3: out.append(fw.words(t, 3)); t += 12
            return out

        def lst(node):
            out, a = [], fw.word(node + 0x14)
            while fw.word(a) != END: out.append(fw.word(a)); a += 8
            return out

        self.writes = {}
        for r in self.recipes:
            w = [(FSIM_SETTING, self.on[r.base].stored if r.base in self.on else rows(FSIM_TABLE)[STOCK_ROW[r.base]][0])]
            for key, (slot_setting, setting, node) in FIELDS.items():
                v = getattr(r, key)
                if key == 'dr': pos = DR_POS[v]
                elif key == 'wb':
                    assert v in WB_POS, f'{r.key}: white balance {v} not supported (AUTO only)'; pos = WB_POS[v]
                else:
                    assert -2 <= v <= 2, f'{r.key}: {key} {v} outside -2 ... +2 (X-Pro1 range)'; pos = 2 - v
                t = rows(table(setting)); order = lst(node)
                assert len(order) == (4 if key == 'dr' else 10 if key == 'wb' else 5), (key, order)
                w.append((slot_setting, t[order[pos]][0]))
            sh = []
            for key, (setting, menu) in SHIFT.items():
                v = getattr(r, key)
                hit = [c0 for c0, _, c2 in rows(table(menu)) if c2 - ((c2 & 0x80000000) << 1) == v]
                assert len(hit) == 1, f'{r.key}: WB SHIFT {key} {v} not in the table'
                sh.append((setting, hit[0]))
            self.writes[r.key] = (w, sh)

    @staticmethod
    def _bl_word(frm, to):
        return 0xeb000000 | (((to - frm - 8) >> 2) & 0xffffff)

    def allocate(self, alloc):
        n = len(self.recipes)
        self.NODE = alloc(24, 4)
        self.LIST = alloc(8 * (len(SLOTS) + n + 1), 4)
        self.LABELS = alloc(4 * (len(SLOTS) + n), 4)
        self.STRINGS = alloc(SLOT * n, 4)
        self.allocate_engine(alloc)
        self.DRAW = alloc(0x50, 4)

    def allocate_engine(self, alloc):
        n = len(self.recipes)
        self.LOADER = alloc(0x50 + 0x40 * n, 4)
        self.GET_SIZE = 0x50 + 0x80 * n
        self.GET = alloc(self.GET_SIZE, 4)

    def write(self, L, asm, bl):
        n = len(self.recipes)
        imm = lambda r, v: f'movw {r}, #{v & 0xffff}' + (f'\n    movt {r}, #{v >> 16}' if v >> 16 else '')

        def put(at, b, size):
            assert len(b) <= size, (hex(at), len(b), size)
            L[at:at + len(b)] = b
        put(self.NODE, struct.pack('<6I', *NODE_WORDS, self.LIST), 24)
        rows = [FIRST_ROW + k for k in range(n)] + SLOTS
        put(self.LIST, b''.join(struct.pack('<II', r, 0) for r in rows + [END]), 8 * (len(rows) + 1))
        labels = [self.STRINGS + SLOT * k for k in range(n)] + self.slot_texts
        put(self.LABELS, struct.pack(f'<{len(labels)}I', *labels), 4 * len(labels))
        put(self.STRINGS, b''.join(r.name.encode('ascii').ljust(SLOT, b'\0') for r in self.recipes), SLOT * n)
        self.write_engine(L, asm)
        # DRAW, on the `bl 0x1433604` at 0x147eacc: r0 = column, r1 = row, r2 = text ID or one of our strings
        code = asm(f'''
    {imm('ip', self.STRINGS)}
    sub ip, r2, ip
    cmp ip, #{SLOT * n}
    bhs {DRAW_FN:#x}
    push {{r4, r5, r6, lr}}
    mov r4, r2
    sub r5, r1, #1
    sub r1, r0, #1
    add r1, r1, r1, lsl #2
    lsl r1, r1, #2
    add r2, r5, r5, lsl #1
    lsl r2, r2, #3
    mov r0, r4
    movw r3, #0xffff
    sub sp, sp, #8
    str r3, [sp]
    bl {DRAW_STR:#x}
    add sp, sp, #8
    pop {{r4, r5, r6, pc}}''', self.DRAW)
        put(self.DRAW, code, 0x50)

    def write_engine(self, L, asm):
        """LOAD (rows 8 + k → the stock load on the virtual slot, then WB SHIFT) and GET (the getter's answers)."""
        n = len(self.recipes)
        imm = lambda r, v: f'movw {r}, #{v & 0xffff}' + (f'\n    movt {r}, #{v >> 16}' if v >> 16 else '')

        def put(at, b, size):
            assert len(b) <= size, (hex(at), len(b), size)
            L[at:at + len(b)] = b
        # LOAD, on the `bl` at 0xf24ee4 (r0 = row != 7)
        code = [f'sub ip, r0, #{FIRST_ROW}', f'cmp ip, #{n}', f'bhs {LOAD:#x}',
                'push {r4, r5, r6, lr}', 'mov r6, ip', imm('r4', CUR_SLOT), 'ldrb r5, [r4]',
                imm('r0', VSLOT), 'add r0, r0, r6', f'bl {LOAD:#x}', 'strb r5, [r4]']
        for k in range(n): code += [f'cmp r6, #{k}', f'beq post{k}']
        code += ['pop {r4, r5, r6, pc}']
        for k, r in enumerate(self.recipes):
            code.append(f'post{k}:')
            for setting, v in self.writes[r.key][1]:
                code += [imm('r0', setting), imm('r1', v), 'mov r2, #0', f'bl {SET_ACTIVE:#x}']
            code += [imm('r0', MODE), 'ldr r0, [r0]', f'bl {WB_APPLY:#x}', 'pop {r4, r5, r6, pc}']
        b = asm('\n    '.join(code), self.LOADER)
        assert self.GET - self.LOADER >= len(b), ('LOADER', len(b))
        put(self.LOADER, b, len(b))
        # GET, on the getter's first instruction: r0 = setting, r3 = slot
        code = [f'sub ip, r3, #{VSLOT & 0xff000000:#x}', f'sub ip, ip, #{VSLOT & 0x00ff0000:#x}', f'cmp ip, #{n}',
                'bhs stock']
        for k, r in enumerate(self.recipes):
            code += [f'cmp ip, #{k}', f'bne next{k}']
            for setting, v in self.writes[r.key][0]:
                code += [imm('ip', setting), 'cmp r0, ip', f'moveq r0, #{v}', 'bxeq lr']
            code += ['b active', f'next{k}:']
        code += ['active:', 'mov r3, #7', 'stock:', 'push {r4, fp, lr}', f'b {GETTER + 4:#x}']
        b = asm('\n    '.join(code), self.GET)
        assert len(b) <= self.GET_SIZE, ('GET', len(b), self.GET_SIZE)
        put(self.GET, b, len(b))

    def getter_marker(self):
        return (GETTER, GETTER_W[0], struct.unpack('<I', self.asm(f'b {self.GET:#x}', GETTER))[0])

    def markers(self):
        return [(PAGE_PAIR, NODE_OLD, self.NODE), self.getter_marker()]

    def blob2_words(self):
        return [(SITE, self._bl_word(SITE, LOAD), self.bl(SITE, self.LOADER), 0)]

    def module_words(self):
        return {0x41: [(REC_B, B_OLD, self.LABELS),
                       (DRAW_SITE, self._bl_word(DRAW_SITE, DRAW_FN), self.bl(DRAW_SITE, self.DRAW))]}

    def texts(self):
        return {TITLE: TITLE_TEXT}
