from fuzzconfig import FuzzConfig
import nonrouting
import pytrellis
import fuzzloops
import dsp9
import tiles

jobs = [
    ("MULT9_R13C4", "MULT9L_0"), ("MULT18_R13C4", "MULT9H_0"),
    ("MULT9_R13C5", "MULT9L_1"), ("MULT18_R13C5", "MULT9H_1"),
    ("MULT9_R13C8", "MULT9L_4"), ("MULT18_R13C8", "MULT9H_4"),
    ("MULT9_R13C9", "MULT9L_5"), ("MULT18_R13C9", "MULT9H_5"),
]

PINS = "SOURCEA=0,SOURCEB=0"


def substs(loc, settings, pins=PINS):
    return dsp9.substs([] if settings is None else [("MULT9X9D", loc, settings, pins)])


clks = ["NONE", "CLK0", "CLK1", "CLK2", "CLK3"]
cens = ["CE0", "CE1", "CE2", "CE3"]
rsts = ["RST0", "RST1", "RST2", "RST3"]
regs = ["INPUTA", "INPUTB", "INPUTC", "PIPELINE", "OUTPUT"]

settings = [
    ("SOURCEB_MODE", ["B_SHIFT", "C_SHIFT", "B_C_DYNAMIC", "HIGHSPEED"], {}),
    ("RESETMODE", ["SYNC", "ASYNC"], {}),
    ("GSR", ["ENABLED", "DISABLED"], {}),
    ("CAS_MATCH_REG", ["FALSE", "TRUE"], {}),
    ("MULT_BYPASS", ["DISABLED", "ENABLED"], {}),
    ("HIGHSPEED_CLK", clks, {"SOURCEB_MODE": "HIGHSPEED"}),
] + [("{}_DIV".format(clk), ["ENABLED", "DISABLED"], {}) for clk in ["CLK0", "CLK1", "CLK2", "CLK3"]]
for reg in regs:
    settings.append(("REG_{}_CLK".format(reg), clks, {"REG_{}_CE".format(reg): "CE3", "REG_{}_RST".format(reg): "RST3"}))
    settings.append(("REG_{}_CE".format(reg), cens, {"REG_{}_CLK".format(reg): "CLK0"}))
    settings.append(("REG_{}_RST".format(reg), rsts, {"REG_{}_CLK".format(reg): "CLK0"}))

muxes = [("{}MUX".format(p), [p, "INV"], {p: PINS, "INV": PINS + ",{}=0".format(p)}) for p in ("SIGNEDA", "SIGNEDB")]
for p, other in (("SOURCEA", "SOURCEB"), ("SOURCEB", "SOURCEA")):
    muxes.append(("{}MUX".format(p), [p, "0", "1"], {p: "{}=0".format(other), "0": PINS,
                                                     "1": "{}=0,{}=1".format(other, p)}))

mode_base = dict(**{"REG_{}_CE".format(r): "CE3" for r in regs}, **{"REG_{}_RST".format(r): "RST3" for r in regs})
mode_covers = {"COVER_BASE": ({}, PINS), "COVER_CLK3": ({"REG_{}_CLK".format(r): "CLK3" for r in regs}, PINS)}
for setting, values, extra in settings:
    if setting.startswith("REG_"):
        continue
    for v in values[1:]:
        mode_covers["COVER_{}_{}".format(setting, v)] = (dict(extra, **{setting: v}), PINS)
for mux, values, pins in muxes:
    for v in values:
        mode_covers["COVER_{}_{}".format(mux, v)] = ({}, pins[v])


def strip_cfb_bits():
    for tile in dsp9.dsp_tiles:
        db = pytrellis.get_tile_bitdata(pytrellis.TileLocator("ECP5", "LFE5U-25F", tiles.type_from_fullname(tile)))
        enums = list(db.get_settings_enums())
        drop = {(b.frame, b.bit) for e in enums if e.startswith("ALU54_") and e.split(".")[1] in ("CFBLO", "CFBHI")
                for o in db.get_data_for_enum(e).options.values() for b in o.bits}
        if not drop:
            continue
        for name in enums:
            if not (name.startswith(("MULT9L_", "MULT9H_")) and name.endswith(".MODE")):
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

    items = []
    for loc, bel in jobs:
        cfg = FuzzConfig(job=bel, family="ECP5", device="LFE5U-25F", ncl="comps.ncl", tiles=dsp9.dsp_tiles)
        cfg.setup(skip_specimen=True)
        empty_bitfile = cfg.build_design(cfg.ncl, substs(loc, None))

        def get_mode_substs(x, loc=loc):
            if x == "NONE":
                return substs(loc, None)
            cover, pins = mode_covers.get(x, ({}, PINS))
            return substs(loc, dict(mode_base, **cover), pins)
        items.append((cfg, "{}.MODE".format(bel), ["NONE", "MULT9X9D"], get_mode_substs, empty_bitfile,
                      list(mode_covers)))

        for setting, values, extra in settings:
            def get_substs(x, loc=loc, setting=setting, extra=extra):
                return substs(loc, dict(extra, **{setting: x}))
            items.append((cfg, "{}.{}".format(bel, setting), values, get_substs, empty_bitfile, None))

        for mux, values, pins in muxes:
            def get_mux_substs(x, loc=loc, pins=pins):
                return substs(loc, {}, pins[x])
            items.append((cfg, "{}.{}".format(bel, mux), values, get_mux_substs, empty_bitfile, None))

    def per_item(item):
        cfg, name, values, get_substs, empty_bitfile, cover = item
        try:
            nonrouting.fuzz_enum_setting(cfg, name, values, get_substs, empty_bitfile, False, ignore_cover=cover,
                                         skip_empty=True)
        except Exception as e:
            print("****** FAILED {}: {!r} ******".format(name, e))
            failed.append(name)

    failed = []
    fuzzloops.parallel_foreach(items, per_item)
    if failed:
        print("Failed: " + " ".join(sorted(failed)))
    strip_cfb_bits()


if __name__ == "__main__":
    main()
