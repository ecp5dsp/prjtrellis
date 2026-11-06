from fuzzconfig import FuzzConfig
import nonrouting
import pytrellis
import fuzzloops
import re
import tiles
import gen


def block_tiles(c0, last):
    t = []
    for i in range(9):
        t.append("MIB_R13C{}:{}".format(c0 + i, "MIB_DSP{}".format(i) if i < 8 else last))
        t.append("MIB_R13C{}:MIB2_DSP{}".format(c0 + i, i))
    return t


x4_tiles = block_tiles(4, "MIB_DSP8")
x13_tiles = block_tiles(13, "DSP_SPINE_UL0")

CTL = "CLK0=#SIG,CE0=#INV,RST0=#INV"
halves = [
    ("ALU54_R13C7", "ALU54_3", [("MULT18_R13C4", "MULT18_0"), ("MULT18_R13C5", "MULT18_1")]),
    ("ALU54_R13C11", "ALU54_7", [("MULT18_R13C8", "MULT18_4"), ("MULT18_R13C9", "MULT18_5")]),
]

signedcin = [
    ("ALU54_7", "right", x4_tiles),
    ("ALU54_3", "left", x4_tiles + x13_tiles),
]


def known_bits(tile_names):
    out = set()
    for tile in tile_names:
        db = pytrellis.get_tile_bitdata(pytrellis.TileLocator("ECP5", "LFE5U-25F", tiles.type_from_fullname(tile)))
        groups = []
        for sink in db.get_sinks():
            mux = db.get_mux_data_for_sink(sink)
            groups += [mux.arcs[src].bits for src in mux.get_sources()]
        for w in db.get_settings_words():
            groups += list(db.get_data_for_setword(w).bits)
        for e in db.get_settings_enums():
            groups += [o for o in db.get_data_for_enum(e).options.values()]
        for g in groups:
            for b in g.bits:
                out.add((tile, b.frame, b.bit))
    return list(out)


def strip_source_bits():
    for tile in x4_tiles:
        db = pytrellis.get_tile_bitdata(pytrellis.TileLocator("ECP5", "LFE5U-25F", tiles.type_from_fullname(tile)))
        enums = list(db.get_settings_enums())
        for mux, targets in (("SOURCEAMUX", ("MODE",)), ("SOURCEBMUX", ("SOURCEB_MODE",))):
            for e in enums:
                if not e.endswith("." + mux):
                    continue
                bel = e.split(".")[0]
                drop = {(b.frame, b.bit) for o in db.get_data_for_enum(e).options.values() for b in o.bits}
                for t in targets:
                    name = "{}.{}".format(bel, t)
                    if name not in enums:
                        continue
                    old = db.get_data_for_enum(name)
                    esb = pytrellis.EnumSettingBits()
                    esb.name = name
                    for val, bg in old.options.items():
                        nbg = pytrellis.BitGroup()
                        for b in bg.bits:
                            if (b.frame, b.bit) not in drop:
                                nbg.bits.add(b)
                        esb.options[val] = nbg
                    if old.defval:
                        esb.defval = old.defval
                    db.remove_setting_enum(name)
                    db.add_setting_enum(esb)
        db.save()


def strip_cfb_bits():
    for tile in x4_tiles:
        db = pytrellis.get_tile_bitdata(pytrellis.TileLocator("ECP5", "LFE5U-25F", tiles.type_from_fullname(tile)))
        drop = set()
        halves = {}
        for sink in db.get_sinks():
            m = re.fullmatch(r"(E1_)?JCFB(\d+)_ALU54", sink)
            if m:
                mux = db.get_mux_data_for_sink(sink)
                for src in mux.get_sources():
                    for b in mux.arcs[src].bits.bits:
                        drop.add((b.frame, b.bit))
                        alu = "ALU54_7" if m.group(1) else "ALU54_3"
                        halves["{}.CFB{}".format(alu, "LO" if int(m.group(2)) < 27 else "HI")] = (b.frame, b.bit)
        if not drop:
            continue
        for name, (frame, bit) in halves.items():
            if name in db.get_settings_enums():
                db.remove_setting_enum(name)
            esb = pytrellis.EnumSettingBits()
            esb.name = name
            esb.options["ON"] = pytrellis.BitGroup()
            off = pytrellis.BitGroup()
            cb = pytrellis.ConfigBit()
            cb.frame, cb.bit, cb.inv = frame, bit, False
            off.bits.add(cb)
            esb.options["OFF"] = off
            db.add_setting_enum(esb)
        for name in db.get_settings_enums():
            if not re.fullmatch(r"MULT18_\d\.MODE", name):
                continue
            old = db.get_data_for_enum(name)
            esb = pytrellis.EnumSettingBits()
            esb.name = name
            for val, bg in old.options.items():
                nbg = pytrellis.BitGroup()
                for b in bg.bits:
                    if (b.frame, b.bit) not in drop:
                        nbg.bits.add(b)
                esb.options[val] = nbg
            if old.defval:
                esb.defval = old.defval
            db.remove_setting_enum(name)
            db.add_setting_enum(esb)
        db.save()


def main():
    pytrellis.load_database("../../../database")

    for alu, half, tile_names in signedcin:
        cfg = FuzzConfig(job="SIGNEDCIN_" + alu, family="ECP5", device="LFE5U-25F",
                         ncl="signedcin_{}.v".format(half), tiles=tile_names)
        cfg.setup(skip_specimen=True)
        baseline = cfg.build_design(cfg.ncl, dict(target=gen.target(half, False)), "baseline_")
        nonrouting.fuzz_enum_setting(cfg, "{}.SIGNEDCIN_CAS".format(alu), ["OFF", "ON"],
                                     lambda x, half=half: dict(target=gen.target(half, x == "ON")), baseline, False,
                                     ignore_bits=known_bits(tile_names), skip_empty=True)

    cfg = FuzzConfig(job="pins", family="ECP5", device="LFE5U-25F", ncl="empty.ncl", tiles=x4_tiles)
    cfg.setup()
    empty_bitfile = cfg.build_design(cfg.ncl, {})
    cfg.ncl = "dspblock.ncl"
    items = []
    for alu_loc, alu, mults in halves:
        base = dict(alu_loc=alu_loc, m0_loc=mults[0][0], m1_loc=mults[1][0], alu_settings="", m0_settings="",
                    m1_settings="", alu_pins=CTL, m0_pins=CTL, m1_pins=CTL)
        for key, (_, mult) in zip(("m0_pins", "m1_pins"), mults):
            for pin in ("SIGNEDA", "SIGNEDB"):
                items.append(("{}.{}MUX".format(mult, pin), [pin, "INV"], key,
                              {pin: "", "INV": "{}=0".format(pin)}, base))
            for pin in ("SOURCEA", "SOURCEB"):
                items.append(("{}.{}MUX".format(mult, pin), [pin, "0", "1"], key,
                              {pin: "", "0": "{}=0".format(pin), "1": "{}=1".format(pin)}, base))
        for i in range(11):
            pin = "OP{}".format(i)
            items.append(("{}.{}MUX".format(alu, pin), [pin, "INV"], "alu_pins",
                          {pin: "", "INV": "{}=0".format(pin)}, base))

    def pin_item(item):
        name, values, key, prog, base = item
        nonrouting.fuzz_enum_setting(cfg, name, values,
                                     lambda x: dict(base, **{key: ",".join(p for p in (CTL, prog[x]) if p)}),
                                     empty_bitfile, False)

    fuzzloops.parallel_foreach(items, pin_item)
    strip_source_bits()
    strip_cfb_bits()


if __name__ == "__main__":
    main()
