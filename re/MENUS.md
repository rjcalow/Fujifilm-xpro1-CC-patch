# X-Pro1 menus: how they work, the full map, and what can be changed

State 2026-11-20. Mostly **static analysis** (official 3.82 firmware); §10 adds what the CUSTOM/RECIPES work
(2026-11-20) mapped and checked in the emulator, with its patches read back over USB on the camera. Everything that
film-simulation work has proven on the camera is in `FINDINGS.md`; this file generalises it to every menu.
The complete generated tables (every page, item, setting, node, list, conversion table, storage bit field, screen
layout, hidden item, free bit) are in **[`MENU_MAP.md`](MENU_MAP.md)**, written by `tools/menumap.py`:

```
cd re && ~/.venvs/xpro1-re/bin/python tools/menumap.py        # needs work/ (setup_work.sh) and decompiled/*.c.gz
```

RAM addresses throughout (blob1 0x774000, blob2 0xe0ec80, module 0x41 0x1420000, module 0x44 0x15c0000).

## 1. Summary

A menu entry exists in **four places that must agree**. The film-simulation work touched all four:

| Layer | Where | What it holds | Changeable by |
|---|---|---|---|
| Menu tree | blob1 data 0x774000–0x77c000 | nodes {group, setting, widget, flag, parent, list}; a list = (value, child) pairs | data poke (live) / stage-B patch (card) |
| Settings | blob1 data 0x78a000–0x790000 + getter code | conversion table per setting (row → stored value → internal value); a bit field in the settings bank | data poke; capacity changes need getter/setter code |
| Screens | module 0x41 (code + data) | per screen kind: page layout, item records (title, icon, label tables), draw code with row caps | data / code patch at module-0x41 init (card) |
| Rules | blob2 code | which rows are greyed or hidden in which mode (`FUN_00f0f2c8`) | code patch (HOOK_B2) |

Plus the **consumer**: the code that acts on the internal value (pipeline, AF, display). A new option needs it to
understand the new value. That was the hard part for film simulations (FINDINGS §6c, §6d).

| What was mapped (2026-11-18) | Result |
|---|---|
| Menu tree | 241 nodes; 5 roots (MENU, Q, 3 small) + 12 pop-ups opened by code; 90 item IDs |
| Main menu | SHOOTING 5 pages × 7, PLAYBACK 2 × 7, SET-UP 3 × 7: every item named, its setting, list, table and storage known |
| Q menu | 16 items (+1 hidden), all named |
| Sub-screens | ISO AUTO, WB SHIFT / colour temperature, custom-setting editor C1–C7, mount adaptor (6 lenses), Fn button, display custom (OVF 15 / EVF 22 toggles), flash, MF assist / peaking, RAW CONVERSION, image search, photobook, date/time, sensor cleaning, file names |
| Settings | 506 IDs; 192 conversion tables; 269 storage fields (address, bits) parsed from the getter |
| Screen kinds (module 0x41) | 30 kinds; 22 with record arrays, all main menus aligned with blob1 |
| Hidden things | 4 always-hidden items, 12 settings with table rows no menu offers, free bits in the settings bank |

## 2. The menu tree (blob1)

**Node** (6 words): `{group, setting, widget, flag, parent, list}`. **List**: `(value, child)` pairs ending
`0x7ffffffe`. `child = 0` means a leaf value (or an action item on a page); a child pointer opens that node.

* **Pages** are nodes whose setting is **5**. Their list values are **global item IDs** (0–134); the child is the item's
  node. The same item ID means the same item everywhere (2 = FILM SIMULATION in the shooting menu and the Q menu,
  56 = LCD BRIGHTNESS in SET-UP and Q).
* **Setting nodes**: list values are **row numbers of the setting's conversion table**, in menu order (FILM SIMULATION
  `0,1,2,8,7,6,4,3,5,9`). One setting can have several nodes (main menu, Q menu, custom-setting editor, …).
* **Roots** (parent 0): main MENU `0x776b24` (values 86–90 → SHOOTING page node `0x779754`, 91–93 → PLAYBACK
  `0x775a3c`, 94–96 → SET-UP `0x7765ec`; one entry per page, all pointing at the same node), **Q menu `0x776214`**,
  ISO pop-up `0x77758c`, a reduced playback menu `0x777624` and an unknown root `0x7793c4` (setting 0x113),
  plus 12 parentless pop-ups (LANGUAGE at first start `0x77a27c`, settings 0x136/0x139/0x13a/0x149/0x14a/0x14b/
  0x12b/0x161/0x162, page items 97–99), all in `MENU_MAP.md`.
* **Widget** (word 2): 7 list, 5 slider (SHARPNESS/HIGHLIGHT/SHADOW/NR in the shooting menu; the Q menu uses 7 for
  the same settings), 6 sub-page, 2 two-field (WB SHIFT, FLASH SET-UP), 19 R/B grid, 10/11 11-step slider, 42 text
  entry (file name), 16 Q grid, 1 menu root, 3/8 other sub-pages.
* **Group** (word 0) groups related nodes (1 shooting, 3 playback, 5 set-up, 0x3c Q, 0x2e RAW CONVERSION, 0x2b
  custom settings, 0x2a display custom, …). It selects the node's row-rule function (§5); the engine also tests it
  in places (`*[0x9d1254] == 0x21`). The node → screen link is in code (each screen's draw function passes a
  fixed kind, §3).
* Menu engine (blob2): current node `[0x9d1254]`, cursor `[0x9d1258]`, row count `[0x9d16ac]` (`FUN_00f0eb98`
  counts to the end marker, cap 0xaa rows), row states at 0x9d1404.
* **Value chosen**: blob2 **`FUN_00f22e00(setting, row value)`** (called with `[0x9d1254][1]` and the list value at
  the cursor). It converts the value (`0x78a9ec(setting, v, 0, 1)` and `(…, 0, 3)`) and switches on the setting:
  default = store it with `0x79ac60`; special cases call the setting's consumer (0x4e / 0x4f WB SHIFT →
  `FUN_0079e154` / `FUN_0079e050`; 0x9a–0x9c custom editor → `FUN_00f13bcc`; **0xa3 SELECT CUSTOM SETTING →
  `FUN_00f24ecc(row)`, nothing stored**). A list value is passed through unchanged, so a node can carry values its
  setting's table does not have, as long as the case handles them (§10).

## 3. Screens (module 0x41)

* **Screen kind** = first argument of the module-0x41 helpers. `FUN_01476b8c(kind, page, row)` returns the record
  index: byte at `layout + page·15 + row·2 + variant·0x60` (each page: count byte at −1, then 7 × (record, flag);
  variant `[0x12af4f8]` 0–3). `FUN_014796fc` / `0x1479630` return a record's fields, `FUN_01477318` its y position.
* **Item record** (24 bytes, per kind): `{item, title text ID, graphic 0xff000000|n, flag, label table A, label
  table B}`. Title text IDs are UI text IDs (`tools/uitext.py`); A/B are u32 text-ID tables, one entry per option, in
  menu order, packed against the next table (copy to extend; FINDINGS §6).
* **Alignment rule (verified for all three main menus):** a page node's list is in screen order, and the kind's
  layout lists the same items in the same order once the always-hidden items are skipped. Counts match exactly
  (SHOOTING 36 − 1 = 35 slots, PLAYBACK 15 − 1 = 14, SET-UP 23 − 2 = 21), and every pair agrees in value count and
  labels. So layout slot *k* ↔ the *k*-th visible list entry. **A page change needs both: the blob1 list entry and
  the layout byte.**
* Main kinds: **0 SHOOTING** (layout 0x1429d4a, records 0x142bcc8, 53 records incl. variants, e.g. ISO ×3, FLASH
  MODE ×9), **4 PLAYBACK** (0x142a03a / 0x142a4bc), **6 SET-UP** (0x142ce16 / 0x142fcd4). Sub-screens: 1 movie
  menu, 0xf image search, 0x15 custom-setting editor, 0x16/0x17 display custom, 0x1c RAW CONVERSION, 0x1d ISO AUTO,
  0x20 mount-adaptor lenses, 0x23 FS BKT films, 0x24 sensor cleaning, 0x27 MF ASSIST, 0x28 colour space.
  The Q menu's screen is not among them (open, §8).
* **Option labels** are drawn by per-menu code with **row caps** (film sim: `cmp r4,#9` at 0x147c748 and
  0x147c61c; WB name table cap 8). Other menus' caps are in the same functions (`FUN_0147c5dc`, `FUN_0147c7ac`:
  cases per kind, e.g. kind 0x1a WB 0x1483c48 cap 8, 0x18 0x1483bf8 cap 9, 0 0x1483968 cap 9, 1 0x1483990 cap 7).
  Extending any list past its cap needs that `cmp` raised (code, module-0x41 init hook).

## 4. Settings: conversion tables and storage

* **Conversion table** `0x78ba10[setting]` (506 entries): rows `{c0, c1, c2}` ending `{0xffff ×3}`; `0x7ffffffe` =
  none. Engine blob1 `0x78a9ec(setting, value, from, to)` (0 = row, 1–3 = c0–c2). Usually **c0 = stored value,
  c2 = internal value** for the consumer (FILM SIMULATION: c2 = MODE_FSIM; COLOR: c0 3/4/0/6/5, c2 7/8/0/10/9).
  Some tables have only c2 (RAW CONVERSION parameters: colour temperature 10000…2500 K, DR 100/200/400, …).
* **Storage**: getter `FUN_0078fb50(setting, bank, default?, slot)` (blob1; setter `0x793814`, wrapper `0x793048`).
  One switch case per setting, reading a bit field of the **settings bank** (bank 0 at 0x9caf00…, stride 0x12a).
  Image-quality settings are kept **per custom-setting slot** (byte + 7·slot, slots 0–6 = C1–C7; slot 7 elsewhere):
  FILM SIMULATION = 0x9cafef bits 7..4, WHITE BALANCE = same byte bits 3..0, COLOR 0x9cafec 7..5, SHARPNESS
  0x9cafed 7..5, SHADOW 0x9cafee 7..5, NR 0x9caff0 6..4, HIGHLIGHT 0x9caff1 5..3. `param_3 = 1` returns the default
  (table at `[0x791694]`). The parsed field of every setting is in `MENU_MAP.md`.
* **Getter dispatch**: `push {r4, fp, lr}; add fp, sp, #8; …; cmp r0, #0x1f6; ldrls pc, [pc, r0, lsl #2]` at
  0x78fb68 with the jump table at **0x78fb70[setting − 1]**; at a case r1 = bank, r2 = default?, r3 = slot. Either
  the table entry of one setting or the first instruction can be redirected (stage-B words; §10).
* **Slot 7 = the active settings**, at `[0x791698]`-relative offsets (FILM SIMULATION +0x66 low nibble, COLOR +0x20,
  SHARPNESS +0x26, HIGHLIGHT +0x29, SHADOW +0x27, DR (0x43) +0x34 bits 6..5, …), not in the 7-byte slot records.
  `0x792fe4()` returns the slot in use (7, or 0–2 from 0x79eb94 when `[0x9d05fc]` is 3–5).
  `0x79ac60(setting, value, 0)` = setter on that slot plus the OS change notifications (0x793704 / 0x7935ec, kernel
  calls); `0x793814(setting, value, bank, slot)` = raw setter.
* **Not in a slot**: WB SHIFT is kept **per WB mode**: settings 0x50/0x51 (R/B) for mode 0 = AUTO, 0x52/0x53 mode
  8, 0x54/0x55 mode 10, 0x56 … 0x63 modes 1–7 (`FUN_0079e154` / `FUN_0079e050` by `[0x9cb3cc]`); 5-bit fields,
  stored 9 = 0, table rows {r, –, 9 − r} (menu settings 0x4e / 0x4f carry the tables). The active DR is setting
  0x43 of slot 7; setting 0x42 (8 bits at 0x9cb02c) is a different, per-bank value. `FUN_0079bc84(mode)` saves the
  pipeline DR `[0x9cb428]` into 0x43 only for shooting modes flagged in 0x77a3b4 (29–33, 42–47, 50, 52, 56, 58, 60,
  62).
* **Capacity = 2^bits.** "spare" in `MENU_MAP.md` = stored values the field can hold that no row uses. Key ones:

| Setting | Field | Used | Spare stored values |
|---|---|---|---|
| FILM SIMULATION 0x3d (and FS BKT 0x3f–0x41) | 4 bits | 10 | 8, 9, 10, 13, 14, 15 (converter uses them, FINDINGS §11b) |
| WHITE BALANCE 0x130 | 4 bits | 10 | 10–15 |
| COLOR / SHARPNESS / HIGHLIGHT / SHADOW / NR | 3 bits each | 5 | 3 each (COLOR 1, 2, 7; others 5, 6, 7) |
| IMAGE QUALITY 0x3c | 3 bits | 5 | 5, 6, 7 |
| MOUNT ADAPTOR lens 0xa6 | 3 bits | 6 | 6, 7 |
| BACKGROUND COLOR 0x30 | 3 bits | 6 (+row 6 defined) | 7 |
| PLAYBACK VOLUME 0x19 | 4 bits | 11 | 11–15 |
| **MF ASSIST 0x110, PEAK level 0x111** | **1 bit each** (0x9caf5c b5, 0x9caf5b b7) | 2 | **none** |
| Fn BUTTON 0xd / second button 0xe | 4 bits | 16 | none |

* **Free bank bits** (no getter case reads them): e.g. 0x9caf24/26/2a/2b/2d/31 bits 7..5, 0x9caf36 bits 4..0,
  0x9caf38 bits 6..5, 0x9caf51/52 bits 4..0 (table in `MENU_MAP.md`). Caution: code that copies, resets or saves
  the bank as a whole is not covered. Check before using one.

## 5. Row states: greyed and hidden rows (blob2)

`FUN_00f0f2c8(setting, value, state)` sets the state of the row carrying `value` in the current node, if the node's
setting matches: **0 normal, 1 greyed, 2 hidden**. `FUN_00f1ff44` counts the rows, clears their states and then
calls one rule function chosen by the **node's group**:

| Group | Rule function | Menu |
|---|---|---|
| 1, 2, 0x3c, 0x46 | `FUN_00f12184` (param = group) | shooting menu, Q menu, flash set-up |
| 3, 4, 0x11 | `FUN_00f184b8` | playback menus |
| 5 | `FUN_00f10220` | set-up |
| 0x2e / 0x2b / 0x2a | `FUN_00f10140` / `FUN_00f11484` / `FUN_00f0f680` | RAW CONVERSION / custom-setting editor / display custom |
| 0x14, 0x2d, 0x33 | `FUN_00f0f850` | ISO AUTO |
| 0x35 / 0x36 / 0x44, 0x45 | `FUN_00f15fc0` / `FUN_00f113f4` / `FUN_00f1591c` | setting-0x113 root / mount adaptor / file names |
| 0, 9, 10, 0xb, 0x10, 0x12, 0x13, 0x1a, 0x1b, 0x1f, 0x20 | `FUN_00f0f3f0`, `00f103d8`, `00f10280`, `00f183f0`, `00f18474`, `00f1055c`, `00f0fe50`, `00f104d8`, `00f161e4`, `00f10508` | main root, date/time, language, image search, … |

Rules key on the shooting mode `[0x9cb300]` (0x1d, 0x29, …), flash, lens and similar. A new option that must be
greyed in some modes gets a call in its group's function (blob2 code: HOOK_B2 stub).

**Always hidden on this body** (the module-0x41 layouts have no slot for them):

| Item | Menu | Setting / node | Rule |
|---|---|---|---|
| 113 | SHOOTING, Q | 0x1a6, values rows 3, 2 (stored 1/0, internal 6/3), 1 bit 0x9caf57 b7 | `FUN_00f12184`, both branches |
| 79 | PLAYBACK | 0x16d (two on/off children 0x16e, 0x16f) | `FUN_00f184b8`, unconditional |
| 68 | SET-UP | 0x34, on/off, 0x9caf72 b2 | `FUN_00f10220`, unconditional |
| 134 | SET-UP | action item | greyed by `FUN_00f10220`; no layout slot |

These are probably features of other bodies sharing the code (the firmware also has a movie menu, internal-memory
copy and IR communication screens the X-Pro1 never shows).

## 6. The map at a glance

Full detail: `MENU_MAP.md`. Format: *page.row title (setting)*; † = item opens a sub-screen.

* **SHOOTING**. 1: ISO (0xf7)†, IMAGE SIZE (0x3a), IMAGE QUALITY (0x3c), DYNAMIC RANGE (0x42), FILM SIMULATION (0x3d),
  FILM SIMULATION BKT (0x3e → 0x3f/0x40/0x41)†, SELF-TIMER (0x67). 2: WHITE BALANCE (0x130 → WB SHIFT 0x4d, colour
  temperature 0x131)†, COLOR (0x48), SHARPNESS (0x49), HIGHLIGHT TONE (0x4a), SHADOW TONE (0x4b), NOISE REDUCTION
  (0x39), LONG EXPOSURE NR (0x15). 3: SELECT CUSTOM SETTING (0xa3), EDIT/SAVE CUSTOM SETTING (0x92 → 0x93: 0xa2,
  0x94–0xa1)†, AF MODE (0x64), CORRECTED AF FRAME (0x35), MOUNT ADAPTOR SETTING (0xa6 → 0xa7: 0xa8–0xab, 0xb2, 0xba,
  0xed)†, SHOOT WITHOUT LENS (0xf4), FUNCTION (Fn) SETTING (0xc → 0xd, 0xe)†. 4: MULTIPLE EXPOSURE (0xf5), DISP.
  CUSTOM SETTING (0x6a → EVF/LCD 0x6b: 0x6c–0x81, OVF 0x82: 0x83–0x91)†, FRAMING GUIDELINE (0x69), AF ILLUMINATOR
  (0xa), AE/AF-LOCK MODE (0xf), AE/AF-LOCK BUTTON (0x10), AUTOROTATE PB (0x1a). 5: FLASH SET-UP (0x65 → FLASH MODE
  0x144, FLASH COMPENSATION 0x66)†, RED EYE REMOVAL (0x8), SAVE ORG IMAGE (0x9), IS MODE (0x1ae), APERTURE SETTING
  (0x10e), MF ASSIST (0x110 → PEAK 0x111)†, AF+MF (0x112).
* **PLAYBACK**. 1: RAW CONVERSION (0x14e → 0x150–0x15d)†, ERASE (0x168), CROP (action), RESIZE (0x173), PROTECT
  (0x16c), IMAGE ROTATE (action), RED EYE REMOVAL (action). 2: SLIDE SHOW (0x14d), PHOTOBOOK ASSIST (0x15f)†, MARK FOR
  UPLOAD TO (0x169), IMAGE SEARCH (0x163 → 0x164–0x167)†, PRINT ORDER (0x16b), DISP ASPECT (0x174), PLAYBACK VOLUME
  (0x19).
* **SET-UP**. 1: DATE/TIME (0x24 → 0x25–0x2a)†, TIME DIFFERENCE (0x2b → 0x2c: 0x2d–0x2f)†, LANGUAGE (0x1f), RESET
  (action), SILENT MODE (0x20), FRAME NO. (0x7), FOCUS RING (0x12). 2: LCD BRIGHTNESS (action; Q uses node 0x128),
  POWER SAVE MODE (0x22), QUICK START MODE (0x23), AUTO POWER OFF (0x21), OPERATION VOL. (0x16), IMAGE DISP. (0x6),
  SENSOR CLEANING (0x36 → 0x37, 0x38)†. 3: COLOR SPACE (0x14), GUIDANCE DISPLAY (0x31), FOCUS SCALE UNITS (0x13),
  BACKGROUND COLOR (0x30), PREVIEW EXP. IN MANUAL MODE (0x1b), EDIT FILE NAME (0x1a1 → 0x1a2, 0x1a3)†, FORMAT (action).
* **Q MENU** (node order): SELECT CUSTOM SETTING (0xa3, 8 values: BASIC + C1–C7), [hidden 0x1a6], ISO, DYNAMIC
  RANGE, WHITE BALANCE, NOISE REDUCTION, IMAGE SIZE, IMAGE QUALITY, FILM SIMULATION, HIGHLIGHT TONE, SHADOW TONE,
  COLOR, SHARPNESS, SELF-TIMER, AF MODE, FLASH MODE (0x144), LCD BRIGHTNESS (0x128). Separate nodes from the main
  menu (e.g. film sim Q node 0x779ffc vs main 0x77a544) on the same settings.
* **Copies of the image settings** that a new option must also reach: Q nodes; custom-setting editor 0x94–0xa1
  (C1–C7, kind 0x15); RAW CONVERSION 0x150–0x15d (own tables, c2 only); FS BKT 0x3f–0x41.

## 7. How to change things (recipes)

Rules from the camera owner apply to every step (FINDINGS §9.1): RAM only (USB live test, then SD card); results
from USB reads, EXIF or photos, never LEDs; before a live test say what the user will see and undo it afterwards.

**a) Reorder or remove options of a setting.** Data only: copy the list with the new order and repoint the node's
list word (+0x14). Do it for every node of the setting (main, Q, custom editor). **Label tables are indexed by
list position, not table row** (FILM SIMULATION's name table 0x1483c20 runs PROVIA, Velvia, ASTIA, Neg Hi, Neg Std,
MONO, +Ye, +R, +G, SEPIA = list order of rows 0,1,2,8,7,6,4,3,5,9), so every A/B table of the item's records and
the draw code's own tables must be reordered the same way. Check by selecting a row and reading the stored value
over USB.

**b) Offer a table row that already exists** (§8 list, `MENU_MAP.md` "Table rows defined but not offered"). Append
the row number to the list (copy + repoint). Then the label: the new list position has no label-table entry, so
the row is likely blank, or shows whatever word follows the packed table (the WHITE BALANCE slip, FINDINGS
§12.3 a); copy the tables with an extra entry and raise the cap (§3). Then check what the consumer does with the
internal value. One live poke shows whether the
camera accepts it.

**c) Add a new option** (worked example: Classic Chrome, `ADDING_FILM_SIMS.md`, converter `features/menus.py`):
1. a spare **stored value** in the field (§4), or widen the field (getter + setter case: code);
2. a **conversion row** {stored, –, internal} (use an empty row or copy the table and repoint 0x78ba10[setting]);
3. the row number in **every node's list**;
4. **labels**: an entry in each record's A/B tables (copy, repoint the record fields) and the draw function's cap;
   text via a repointed unused text ID or a drawn string (converter `features/texts.py`, `menus.py` DRAW stub);
5. **row rules** if the option must be greyed in some modes;
6. the **consumer** for the new internal value (the bulk of the work; trace it live with `tools/fsimlog.py`, FINDINGS §9.5);
7. the copies listed at the end of §6, and EXIF if the setting is written to files.

**d) Change what an existing option does.** Keep the menu, change the consumer's data: tuning bytes through the
cchook tuning hook (e.g. focus peaking HIGH in PR #3, `features/peaking.py`), or remap c2 in the conversion table.
Cheapest and safest kind of change; only the label stays wrong (rename with `features/texts.py`).

**e) Rename an item or option.** Text IDs are shared by all screens that use them; repoint the descriptor in each
of the 35 language blocks (`tools/uiname.py`, `uitextmark.py` live; `features/texts.py` on the card).

**f) Move, replace or add a main-menu item.** Replace: change the item ID in the page list *and* the record byte in
the module-0x41 layout (same slot). Moving within a page is the same pair of edits. **Cheaper, proven in the
emulator (§10): keep the item ID and its record, and give it a new meaning** by repointing the page list's child
node (one word) to a copy with another list, the record's label table (one module word) and its title text. An
item that also lives in the Q menu (separate node) loses nothing; the shooting menu's SELECT CUSTOM SETTING was the
first one used this way. Adding needs a free slot: every
page is full (7 rows), so a new page is needed, i.e. a layout page with a count byte, a new main-root value
(86–96 are taken; the root list must grow) and whatever code fixes the page count (not found yet). Free item IDs
(not in any list or row rule): 24, 25, 28, 34, 37, 40, 43, 49, 50, 53, 54, 65, 82, 100–105, 107, 110–112, 117–124,
126–128, 135+ (other uses of item IDs not checked).

**g) Unhide a hidden item.** Remove its `FUN_00f0f2c8(…, 2)` call (blob2 code, HOOK_B2) *and* give it a layout slot
(f). Without a slot the cursor and the drawn rows go out of step.

## 8. Research: candidate adjustments

Ranked by value for this project and how much is already known. "Live test" means a RAM poke over USB with
the debug firmware, undone by `restore` or a power cycle.

| # | Adjustment | What the map shows | Feasibility / first step |
|---|---|---|---|
| 1 | **Focus peaking: more levels** (TODO, user 2026-11-17) | MF ASSIST 0x110 {STANDARD, PEAK} and PEAK level 0x111 {LOW, HIGH} are **1-bit fields** (0x9caf5c b5, 0x9caf5b b7); that byte has no free bit. Table 0x111 {1,–,1} {0,–,2}: internal 1 / 2. Screen kind 0x27 (MF ASSIST) | A third level needs a wider field: widen getter/setter case 0x111 into a free bank bit (e.g. 0x9caf36 b4..0, check other users first), a third row + list entry, a label and cap, and the consumer path internal level → `FUN_010bfa6c` (levels 4/5 → sets 0xc87d / 0xc88b). **Cheaper alternative: keep two levels and retune them** (d), e.g. LOW = today's HIGH and HIGH = stronger. First step: trace 0x111 → picker live (`fsimlog.py`, toggle LOW/HIGH) |
| 2 | **Highlight / Shadow beyond ±2** (NOTES 2026-11-12 "Highlight / Shadow tone mapped") | 3-bit fields, 5 used → **3 spare stored values each**; 5-row tables (no empty row → copy); shooting widget = slider (5), Q = list; labels in records 14/15 A/B (5 entries, packed); RAW CONVERSION (0x15b/0x15c) and custom editor (0x9f/0xa0) are separate copies | Menu side feasible (c); the slider's 5 positions may be fixed in draw code (unknown). Simpler: remap the existing 5 positions to wider tone curves (NOTES "route 1"), no menu change |
| 3 | **COLOR / SHARPNESS / NR extra steps** | same 3-bit pattern, 3 spare each; COLOR's c2 is 0, 7–10 | same as 2; consumer = tuning lookup by internal value |
| 4 | **Seventh BACKGROUND COLOR** (menu colour theme; relates to the green UI work) | table row 6 {6,–,–} exists, list offers 0–5; field 3 bits | **Cheapest test in the map**: live, copy list 0x77741c with row 6 appended, repoint node 0x778864 → SET-UP's BACKGROUND COLOR list shows a 7th row (no label entry: blank, or the next packed table's first word); select it, read 0x9caf23 over USB (bits 7..5 = 6?) and look at the menu colours. Undo: power cycle. Visible side effect: that extra row only |
| 5 | Other defined-but-hidden options | FRAMING GUIDELINE row 2, Fn row 4 (stored 3) / second button row 4, FLASH MODE row 9, SLIDE SHOW rows 5–6, IMAGE SEARCH row 2, ISO rows 0–4 (stored 20–24, internal 1–4, 28), ISO AUTO default row 16, AF MODE row 4 | Same one-poke test as 4 each; identify by what the camera does. ISO rows: only after reading the consumer (sensor settings) |
| 6 | Film simulations in **FS BKT** and the **custom-setting editor** | FS BKT: settings 0x3f–0x41, own 4-bit fields (0x9caf69 b7..4, 0x9caf67), tables with an empty row 10, labels 0x142ac5c / 0x14275b0 (cap 9 in 0x143dfa8); editor: node 0x779d4c (setting 0x9a, no own table), kind 0x15 | Same recipe as the shooting menu (FINDINGS §12.2 "not yet"); next converter modules |
| 7 | **Q menu**: own slot layout, film-sim icon | 17 nodes (16 + hidden); the Q screen kind is not in the module-0x41 kind switch | Find the Q draw function (screen table 0x1430190; Q group 0x3c) to see where its icons and layout come from |
| 8 | Fn button: new function (e.g. cycle the new film simulations) | 4-bit field, 16 rows all used (row 4 hidden); labels via table 0x1429e7c | Needs the Fn dispatcher (not mapped); row 4 is the natural slot |
| 9 | Unhide items 113 / 79 / 68 | functions unknown; no layout slots | Low value; only with (f) |

## 9. Open questions

* Which code decides the page count of a menu (needed to add a page)? And what `[0x12af4f8]` (layout variant 0–3) is.
  (Still open 2026-11-20; the RECIPES work used §7 f's "new meaning for an existing item" instead. §11 has the
  state of the search for a new top-level tab: root structure, free layout pages, and a live probe to run.)
* Pop-ups with more rows than the stock list: the kind-0 row draw (`FUN_01480984` case 0) takes a scroll offset and
  a visible-row count from the layout (`FUN_01478470`); confirm on the camera that CUSTOM/RECIPES (8 rows, stock 7)
  scrolls like FILM SIMULATION (13 rows) does.
* Where the Q menu is drawn and how its 4×4 slots are assigned.
* Names of the parentless pop-ups (settings 0x136, 0x139, 0x13a, 0x149–0x14b, 0x12b, 0x161/0x162; items 97–99) and
  of setting 0x113's root (eight single-value children 0x114–0x11b). Likely shooting-screen buttons (photometry,
  drive, AF area); confirm by reading `[0x9d1254]` over USB while each is open.
* The setter `0x793814`: confirm it mirrors the getter's fields (needed before widening a field).
* EVF/LCD display-toggle names (0x6c–0x81, 22 toggles; the OVF list's names are assumed from kind 0x16's records).
* Everything in this file is static. Cheap camera confirmations: read 0x9caf5b over USB with PEAK LOW vs HIGH
  (bit 7 should flip), and the BACKGROUND COLOR row test (§8 #4).

## 10. Picking a value, custom settings and the CUSTOM/RECIPES item (2026-11-20, static + emulator)

Worked example of a main-menu item with a new meaning (FINDINGS §15, converter `features/recipes_menu.py`).

**SELECT CUSTOM SETTING, end to end.**
* Tree: shooting page node 0x779754's list holds (22, **0x7762cc**) at 0x775b84 / 0x775b88; node 0x7762cc =
  {group 1, setting 0xa3, widget 7, flag 0, parent 0x779754, list 0x77994c: rows 0–6}. The Q menu has its own node
  0x7761cc {group 0x3c, setting 0xa3, list 0–7 (BASIC + C1–C7)}. Setting 0xa3 has no conversion table and no field.
* Cursor: `FUN_00f1e248` case 0xa3 returns byte **0x9d1b6c** (the last-loaded slot; with param_2 = 1 a 7 = BASIC is
  turned into 0). The engine places the cursor on the row with that value.
* Screen (module 0x41, kind 0): record **20** = {item 20, title text 990, graphic 0xff0002c3, flag 0, A 0x142fb04
  (zeros), B 0x142aaf8 = texts 991–997 "CUSTOM 1" … "CUSTOM 7"}. Row draw chain: `FUN_01480984` (pop-up, case 0) →
  label `FUN_01479a0c(kind, page, row, i)` = B[i] → `FUN_0147f330` (per-record drawers; record 0x14 → `FUN_0147ea98`)
  → **`bl 0x1433604` at 0x147eacc** (r0 = column, r1 = row, r2 = text ID). `FUN_01433480` places a text ID at
  ((col − 1)·20, (row − 1)·24) (−20 = the text's own position from 0x148c0a0 / 0x148c10c), IDs < 0x69f only.
  Text 990 ("SELECT CUSTOM SETTING") is referenced only by record 20 in module 0x41; the same string also exists as
  texts 183, 184, 501 and 989 (183 / 184 / 501 referenced elsewhere in module 0x41, e.g. the Fn-button list), which
  the rename leaves alone.
  Titles carry their icon as the first glyph (U+F191 here).
* Picking: `FUN_00f22e00(0xa3, row)` → **`FUN_00f24ecc(row)`**: 7 → BASIC (`FUN_00f24bbc`), else `bl 0xf13e68` at
  **0xf24ee4** = the custom-setting load **`FUN_00f13e68(slot)`**: writes the slot to 0x9d1b6c, then for each item of
  the editor list 0x777ebc reads the slot with the getter (ISO 0x103 + 0xf8 / 0xfe / 0xfc / 0x100, DR 0x43, FILM
  SIM 0x3d, WB 0x130, COLOR 0x48, SHARPNESS 0x49, HIGHLIGHT 0x4a, SHADOW 0x4b, NR 0x39, colour temperature 0x131) and
  applies it: `0x79ac60(setting, v, 0)`, `0x78a9ec(setting, v, 1, 3)` and the consumer (0x77ddd8 + 0x78710c film
  sim, 0x77d330 + 0x7869a4 WB, 0x77d594 colour, 0x77d4d4 sharpness, 0x77df38 / 0x77df58 tones, 0x77d4b4 NR, DR
  0x77ddf8 + 0x79bc84). blob2 165298 calls `FUN_00f24ecc(0x9d1b6c)` again later (re-apply).
* EDIT/SAVE CUSTOM SETTING (node 0x7784d4 → 0x77845c, kind 0x15, record 21 B 0x142d84c = texts 999–1005) reads the
  slot named by 0x9d1b6c with the getter (blob2 156485 ff.); its preview `FUN_00f13bcc` shows a slot's values live.

**What CUSTOM/RECIPES changes** (all checked against the stock word first):
1. 0x775b88 → a copy of node 0x7762cc whose list is rows 8, 9, … (recipes) then 0–6 (C1–C7). Q menu untouched.
2. Record 20's B → pointers to ASCII strings, then 991–997 (same order as the list); `bl` at 0x147eacc → a stub that draws such a string
   with 0x14328fc at the same place and passes text IDs on (same idea as the FILM SIMULATION DRAW at 0x147c798).
3. Text 990 → "CUSTOM/RECIPES" (language hook; in-use text, loose descriptor guard).
4. `bl` at 0xf24ee4 → LOAD: rows 0–6 → the stock load; row 8 + k → the stock load with a virtual slot
   0x52430000 + k, then the recipe's WB SHIFT (0x79ac60(0x50 / 0x51)), `0x7869a4([0x9cb300])`, 0x9d1b6c restored.
5. Getter's first instruction → GET: virtual slot → the recipe's stored codes for its settings, anything else from
   slot 7; all real slots go to the stock getter.
So a recipe is applied by the camera's own load and consumers, and the slot records are never written.

**Lessons**:
* Writing values into a slot only at load time is not enough: the editor reads the slot first (v1 on the camera
  showed an empty C7). Answer from the getter instead.
* A slot-name text box is laid out for its stock text (991–997: width 180); "REGGIE'S PORTRA" did not fit. Drawn
  strings (stub on the draw call) or short names avoid it.
* A card only takes effect at a card boot (battery out, Fn + command dial). USB reads of the patched words tell
  which build is running (v2's stubs were still in RAM after the card file had changed).

**Reuse**: any action-style setting handled in `FUN_00f22e00` with a function call (rather than a store) can get
extra list values handled by a stub on that call, e.g. more rows in other pop-ups. A new main-menu item still needs
a free layout slot (§7 f).

## 11. A new top-level menu ("CC PATCH" tab): research state (2026-11-20, static)

Goal (user, 2026-11-20): a top-level menu of its own, next to SHOOTING / PLAYBACK / SET-UP, for recipes now and
UI, colour and other card options later, so future mods do not have to take stock items.

**What a tab is today.**
* Root node **0x776b24** {group 0, setting 5, widget 1, parent 0, list 0x77879c} lists one entry per menu page:
  values **86–90 → 0x779754** (SHOOTING node, 36 items), **91–93 → 0x775a3c** (PLAYBACK, 15 items),
  **94–96 → 0x7765ec** (SET-UP, 23 items). So a tab is one node with one long item list, and the root has one
  value per page of it (the value is a global item ID, probably the tab-page icon). Referenced from 0x7740f0 and
  the three tab nodes' parent words.
* A tab's pages are cut from its list by the screen layout (§3): 7 slots per page, 15 bytes per page, 0x60 per
  variant. **Free page slots exist**: kind 0 (SHOOTING) variants 0 and 1 have a 6th page with count 0 (bytes 75–89
  of each variant), kind 4 (PLAYBACK) has pages 3–6 empty, kind 6 (SET-UP) variant 0 has pages 4–6 empty. In kind
  0's variants 2–3 and kind 6's variants 1–3 the 0x60 stride runs into other packed tables, so the layout variant
  `[0x12af4f8]` is presumably 0 or 1 for the main menus (unconfirmed).
* Item IDs 97–99 are taken (parentless pop-up node 0x77426c, group 0x28). Free item IDs: §7 f (100–105, 107,
  110–112, 117–124, 126–128, 135+).

**How the MENU knows its page (found 2026-11-20).**
* blob2 `FUN_00f1c4c4` builds the UI state for the current node `[0x9d1254]`: **row** `0x9d1220` =
  `FUN_00f0ed8c(list value at the cursor)` (the item's position in the node's list, optionally counting hidden
  rows), **page** `0x9d121c` = row / node widget (`0x9c2a9c` is the unsigned divide; widget 7 for the tab nodes),
  mode `0x9d1218` (0 none, 1 list, 2 sub-item), `0x9d1224` / `0x9d1228` / `0x9d1250` for open pop-ups, and
  `0x9d122c` = the node's setting.
* `FUN_00f7bc14` copies that block (shared struct `[0x9d5978]` = 0x9cc040, offsets 0x51d8–0x5210 = 0x9d1218 …)
  into a UI message; `FUN_00f7c2c4` posts it into the 16-slot mailbox at 0x12a5884 (0x96c bytes each); module 0x41
  `FUN_01425e24` copies the slot into **0x128b054** (mode), **0x128b058** (page), **0x128b05c** (row), 0x128b060,
  0x128b064, which the page draws read (`FUN_01447c18` for kind 0: page 0x128b058, row 0x128b05c % 6).
* So **a page is only "row / 7 in the tab node's list"**: appending items to a tab node's list makes new pages,
  as long as the layout has a page for them (the free slots above) and their records exist.
* The kind (SHOOTING 0 / PLAYBACK 4 / SET-UP 6) is a property of the draw function the module runs for the node,
  not of the page number. `FUN_014834d0(kind, mode, page, row)` is the generic page draw (about 50 callers,
  most with a fixed kind / page / row: item sub-screens drawing their page behind them); the variable-page main
  draws are `FUN_01447c18` (kind 0, reached from screen-table entries 0 and 1), `FUN_01440924` (kind 4),
  `FUN_01447120`, `FUN_0144142c`, `FUN_014447b0`, `FUN_01446c68`, `FUN_01447a7c` (kind 6). Past screen entries the
  module dispatches through function pointers (`0x12af188`, `0x12af18c`, …), so the static call graph stops there.
* Not the MENU: blob2 `FUN_00ee58d4` / `FUN_00ee5734` and module `FUN_01431b64` / `FUN_0143152c` are the firmware's
  **SYSHALT / UISYSHALT / DETAILDISP** debug screen (7 tabs, "PRE LEFT NXT RIGHT"; events 0x91b / 0xa6d); its tab
  4 dumps menu pages (counts 5 / 1 / 3 at 0x9d1ecd–0x9d1ecf). Offset 0x348c of the shared struct is a message ID
  (firmware-update texts), not the page.
* No live probe: the camera's UI is locked in USB mode (FAILURES.md E27), so the MENU cannot be watched over USB.

**Tab strip, page counts and tab switching (found 2026-11-20).**
* **Page count = data**: the byte at layout − 2 (`FUN_01475f18(kind)`): kind 0 = **5**, kind 4 = 2, kind 6 = 3 (both
  variants; kind 6 variant 1 = 0); layout − 1 = 7 rows per page; layout − 6 (`FUN_01475948`, u32) = frame style
  (4 → the strip is drawn).
* **Tab strip** = module `FUN_01472a1c(kind, mode, page-ish, selected)` (from `FUN_014835a0` when the style is 4):
  column 1, screen rows 3, 5, 7, …: first one icon per page of the current tab (count from the layout byte), then
  **always 3 SET-UP icons** (loop `!= 3`, table 0x14296d0, 9 per set). Icons are UI graphics `0xff000xxx`, one
  per page and state {selected, normal, greyed}: SHOOTING 0x142ebdc[set·15 + page·3 + state], PLAYBACK
  0x142d878[set·36 + page·12 + 0/4], SET-UP 0x14296d0[set·9 + page·3 + state]; set = 0x1474cbc[mode − 1] = 1 or
  2. In SET-UP the first group shows the SHOOTING or PLAYBACK icons (normal state) of the mode the menu came from.
  Greyed SHOOTING icons: pages 3–4 in shooting mode 0x1d. **The SHOOTING table has no room for a 6th page**
  (index set·15 + 15 is the next set's page 1), so a 6th icon needs a stub on that loop's draw call (or a copied
  table plus the two `·15` multiplies).
* **Header** `FUN_014746b8(kind, page)`: title text 0x1474b0c[kind] (kind 0/1 "SHOOTING MENU", 4 "PLAYBACK MENU",
  6 "SET-UP") and graphic 0x1474a30[kind]; `FUN_01479280` turns the page number into the shown page by skipping
  pages whose rows are all hidden.
* **Which tab is active** = menu context **`[0x9cf4b0]`**: 3 shooting, 4 playback, else SET-UP. The main root's row
  rule `FUN_00f0f3f0` hides every root entry but the active tab's pages (context 3: hides 91–96, and 87–90 too in
  mode 0x29, greys 88–89 in mode 0x1d; context 4: hides 86–90, 93–96; else: hides 86–93). So the root's visible
  entries are always the current tab's pages, and page n ↔ the n-th visible root entry (`FUN_00f0f35c`,
  `FUN_00f1e248` case 5, page = row / widget). Nothing found counts 5 or 11 entries in code.
* Kind-0 records (0x142bcc8, 53 × 24 bytes) are referenced by 6 functions, 7 constants (`FUN_01474628`,
  `FUN_01479320`, `FUN_014796fc`, `FUN_01479a0c`, `FUN_01479e2c`, `FUN_01481ee4`).

**Plan** (step 1 "tab icons" done; step 1 below **built and working on the camera** 2026-11-20 as
`features/cc_menu.py`, FINDINGS §16).

**What the camera taught (2026-11-20, three rounds; the emulator now checks each):**
* **Strip capacity**: icons are 100 × 48 px, drawn 2 rows (48 px) apart from y 48; 8 fill the strip to y 432, a 9th
  goes under the bottom bar. With 9, draw every icon 42 px apart (both strip loops, pixel draw `0x1488808` with the
  graphic's own size `0x148c4b0` / `0x148c51c`); the 6 px overlap is not noticeable.
* **No spare tab art**: every 100 × 48 tab graphic is used by some icon set. An ASCII string did not show in the
  strip; a font glyph through the stock text renderer does (CC = text 1215, the Classic Chrome glyph). The
  renderer reports that glyph 30 px wide but draws ~42 px, so its place was calibrated from a photo (x 22, slot top).
* **Record indexes are not free above the array**: kind 0 has 53 records, but code special-cases indexes up to 0x44
  (`FUN_01475030` 0x35 / 0x38 = wide scrolling pop-up frame, `FUN_0147f330`, `FUN_0147e5dc` …). A new record needs an
  index none of them test (0x50 used; 0x45–0x5b were free of tests) and the copy has to keep the bytes in between.
* **Per-record pop-up info** 0x142b834 (3 bytes: visible rows, rows, start row; 5 references) must grow with the
  records. 2-row lists start at row 7, 7-row lists at 3 (table in `cc_menu.POPUP_TOP`).
* **Record words**: 1 = title text (selected row, `FUN_0147e5dc`), 2 = title graphic (unselected rows,
  `FUN_0147f86c`), 4 / 5 = label tables. A record with word 2 = 0 loses its title when not selected.
* **Text positions**: for a text ID the renderer's y is the text's vertical centre (a title in rows 4–5: y 96);
  `0x14328fc` (ASCII strings) takes the glyphs' top, so a string goes at top + (box − 36) / 2 (y 78).
* **USB mode locks the UI**: the menu cannot be watched live over USB (FAILURES P8); photos of the screen did the job.
1. **"CC PATCH" as a 6th SHOOTING page with its own tab icon** — built and working (FINDINGS §16). Differences from this
   table: the list copies are built in the gap at module init (filler space), not at stage B; the per-record
   pop-up info 0x142b834 (3 bytes, 5 references) also needed copying; record word 2 is a graphic, word 1 the title.

| # | Piece | Where | Kind of change |
|---|---|---|---|
| a | items: SHOOTING node 0x779754's list + up to 7 new item IDs (free: 100–105, 107, …), each with its node (e.g. a CUSTOM/RECIPES-style list node) | blob1 data | copy list, repoint (stage B) |
| b | a 12th root entry, value X (free item ID) → 0x779754, after 90 | blob1 data: root list 0x77879c | copy list, repoint (stage B) |
| c | hide X outside the shooting context and in mode 0x29 | blob2 `FUN_00f0f3f0` | hook (extra `FUN_00f0f2c8(5, X, 2)`) |
| d | page count 5 → 6, page 6 = count 7 + record indexes | module 0x41 layout 0x1429d48 / 0x1429d4a + 75 (variants 0, 1) | data words at module init |
| e | records for the new items (title text or drawn string, icon tables) | module 0x41: copy 0x142bcc8 with more records, repoint the 7 references | data + 7 code words |
| f | the 6th tab icon (CC) | `FUN_01472a1c`'s SHOOTING icon draw | stub on the draw call: page 5 → our icon / drawn "CC" |
| g | header "CC PATCH" instead of "SHOOTING MENU" on page 6 | `FUN_014746b8` title draw | stub on the title draw call |
| h | names of the new items | language texts or drawn strings (texts.py / DRAW stubs) | as for RECIPES |

   To the user it is its own entry in the tab strip with its own title; under it, SHOOTING's drawing code, row
   rules (group 1) and navigation (down from page 5 reaches it). Checks: emulator (stage B / module words,
   FUN_00f0f3f0 with each context, the strip loop drawing 6 + 3 icons, page 6 rows through the generic draw).
2. **A tab with its own node and context** (a 4th context, its own icon group after SET-UP's): needs the strip
   loop extended, the context switch found (where `[0x9cf4b0]` changes when the cursor leaves the last tab), and
   a kind for the node. Only after 1.
