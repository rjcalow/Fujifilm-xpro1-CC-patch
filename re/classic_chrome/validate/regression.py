"""Known-good card builds: ffboot.bin SHA-256 by converter options (official 3.82 input, camera-tested boot stub
chain_crumbs.bin 19069ea8…, flashed firmware re/build/ptpdebug_385). A change to the engine or a feature that is
not meant to alter an existing card must keep these; a change that is meant to must update them (and NOTES.md).

2026-11-17: all cards changed on purpose. The FILM SIMULATION name table is now copied instead of written past its
end: its word 10 (0x1483c48) is entry 0 of the WHITE BALANCE name table, where the earlier cards put the
CLASSIC CHROME name. Earlier builds: default 6693177b… (camera-confirmed 2026-11-15), --no-rawconv 8d8364dc…,
--look borrow 127c321c…, --no-green b8547c4b… (tools/build_sdchain.py --fsim11 now gives the new builds too).
All entries below pass the emulator checks. Camera-confirmed: four-looks 4261ad85… (2026-11-17, before all entries got
RAW CONVERSION rows); the entries below not yet.
"""
KNOWN = {   # options (default values left out) → ffboot.bin SHA-256 (or its first 16 hex digits)
    frozenset(): 'da594a002391a5d841f803ed18aafa8dba835b67de1f21ee4017970ec75680e8',
    frozenset({'--no-rawconv'}): '69a66f1f83f7c9568fd5eb9898a2dfc0860ed42414bdf28c0657f5fe39725dbe',
    frozenset({'--look=borrow'}): '57c9ab436a3e32d0572f152f628057177361d9ab3e02e85b145e012f7afe4d00',
    frozenset({'--no-green'}): '5002b18f37ddf047597538853428a5f4419080d33a177dafa7460d3d477af746',
    # 2026-12-01: the three cards with Kodachrome II changed on purpose: its icon is now PRO Neg. Std's (FilmSim.icons
    # used the conversion-table row as the menu-order index and gave it the +R filter's icon). Earlier: --four-looks
    # 28479b21…, --looks-and-recipes 553cec05…, --cc-patch d87101f4… (camera-confirmed 2026-11-20, with the +R icon)
    frozenset({'--four-looks'}): '2cd4e83530b8cfe97aea056045a3e99b319e49b0715d50caaab2e2e7a45b434c',   # + RAW rows for all
    # (4261ad85… = the camera-confirmed four-looks card with only Classic Chrome in RAW CONVERSION)
    # 2026-11-20: Reggie's Portra moved from the FILM SIMULATION menu to a RECIPES item in the shooting menu
    # (recipes_menu.py: CUSTOM/RECIPES = RESET, REGGIE'S, then C1-C7; REGGIE'S first fe05a782…, REGGIE'S only 995d2139…, C1-C7 first 5bba72b3…, RECIPES-only d131d65c…, C7 builds 0d5fad1c… / 87ff6ecc…);
    # not camera-tested yet
    frozenset({'--looks-and-recipes'}): 'eb5f982c700ab54f2d6e284f09355b18ed58464e8a42d5277588644cdb1a3a9a',
    # 2026-11-20: CC PATCH, a 6th tab-strip entry after SHOOTING page 5 with RECIPES (cc_menu.py); v2 after the first
    # camera test of ead01fba… (missing SET-UP icon, no CC icon, cut pop-up); v3 after photo of bedc60d3… (title text
    # half a row low); v4 CC glyph placed from the photo (x 22, slot top): camera-confirmed 2026-11-20
    frozenset({'--cc-patch'}): 'a771f259fa4ff57c8bed6ef6a542b49d856632e6aa19e5bbb36d15a28f407479',
    # 2026-12-04: CC PATCH + CUSTOM B&W with the B&W filter wheel on the CC PATCH page (FINDINGS §18). aef0299c… (8 colours,
    # camera: filters act, weak on overcast scenes) → this build: + IR, YLW-GREEN and IR first in the list
    frozenset({'--cc-patch', '--lineup=classic_chrome,superia,kodachrome,custom_bw'}):
        '99b5b2d4be6d400c5bdaafc9b00f986f29bd044935fd1613e50e3a068a2716ba',
}
# 2026-12-11: every card changed on purpose: EXIF FilmMode per look + RAW CONVERSION starting entry (features/exif.py).
# --no-exif gives the earlier builds byte for byte (checked for all eight), so they stay known under that option.
KNOWN.update({
    frozenset({'--no-exif'}):
        '72d00748c77b9db78183f69554a7049cc1e77004cc4b06b17d522c76a098c214',
    frozenset({'--no-exif', '--no-rawconv'}):
        'e048ffa2ae4eef944958e671cc95d629741ba00ede1d7bdf3479aee51ae21264',
    frozenset({'--no-exif', '--look=borrow'}):
        '429be0fb7c79f6cafc798d196ccb7b048add23aafab046b469aabbe38c377c94',
    frozenset({'--no-exif', '--no-green'}):
        'd76d9ee112108ceb441c56566647fe9f0aaf6f9d123fe4eb593a2cf48721bc9e',
    frozenset({'--no-exif', '--four-looks'}):
        '946a797f52b4a1bbec3ce78c2d3cb621bc95538681dabe7dd85072fe1415ab88',
    frozenset({'--no-exif', '--looks-and-recipes'}):
        'a6b8786ed531e462f7535d00343ee2252120e9550f8f1b3efd7cb4874b61597d',
    frozenset({'--no-exif', '--cc-patch'}):
        'beb003b5c2e3996642e008852d489991ce261a24bf73a05cd15b7249e32bb35f',
    frozenset({'--no-exif', '--cc-patch', '--lineup=classic_chrome,superia,kodachrome,custom_bw'}):
        '6be905ef8bf26e1569bea8fea7912c5b312ce3da436069a25eace03e35c45d3b',
})
DEFAULTS = {'--sim': 'classic_chrome', '--look': 'own'}
WITH_VALUE = ('--sim', '--look', '--flash', '--stub', '--add', '--lineup', '--recipes')


def expected(opts):
    """Known hash (or prefix) for these converter options, or None (unknown combination, own --flash / --stub)."""
    o, key = list(opts), set()
    while o:
        a = o.pop(0)
        if a in WITH_VALUE:
            v = o.pop(0)
            if a in ('--flash', '--stub'): return None
            if DEFAULTS.get(a) != v: key.add(f'{a}={v}')
        else: key.add(a)
    return KNOWN.get(frozenset(key))


def matches(digest, opts):
    """True / False if the build is known, None if it is not."""
    e = expected(opts)
    return None if e is None else digest.startswith(e)
