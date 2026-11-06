from fuzzconfig import FuzzConfig
import nonrouting
import pytrellis
import fuzzloops
import dsp9

LEFT, RIGHT = ["DISABLED"], ["SHIFT", "SHIFT_BYPASS"]
jobs = [
    ("PRADD9_R13C4", "PRADD9L_0", "MULT9_R13C4", LEFT), ("PRADD18_R13C4", "PRADD9H_0", "MULT18_R13C4", LEFT),
    ("PRADD9_R13C5", "PRADD9L_1", "MULT9_R13C5", RIGHT), ("PRADD18_R13C5", "PRADD9H_1", "MULT18_R13C5", RIGHT),
    ("PRADD9_R13C8", "PRADD9L_4", "MULT9_R13C8", LEFT), ("PRADD18_R13C8", "PRADD9H_4", "MULT18_R13C8", LEFT),
    ("PRADD9_R13C9", "PRADD9L_5", "MULT9_R13C9", RIGHT), ("PRADD18_R13C9", "PRADD9H_5", "MULT18_R13C9", RIGHT),
]

MULT_PINS = "SOURCEA=0,SOURCEB=0"


def substs(loc, mult_loc, settings, pins="SOURCEA=0"):
    comps = [("MULT9X9D", mult_loc, {}, MULT_PINS)]
    if settings is not None:
        comps.append(("PRADD9A", loc, settings, pins))
    return dsp9.substs(comps)


clks = ["NONE", "CLK0", "CLK1", "CLK2", "CLK3"]
cens = ["CE0", "CE1", "CE2", "CE3"]
rsts = ["RST0", "RST1", "RST2", "RST3"]
regs = ["INPUTA", "INPUTB", "OPPRE"]


def settings_for(fb):
    s = [
        ("SOURCEA_MODE", ["A_SHIFT", "C_SHIFT", "A_C_DYNAMIC", "HIGHSPEED"], {}),
        ("SOURCEB_MODE", ["SHIFT", "PARALLEL", "INTERNAL"], {}),
        ("FB_MUX", fb, {}),
        ("SYMMETRY_MODE", ["DIRECT", "INTERNAL"], {}),
        ("RESETMODE", ["SYNC", "ASYNC"], {}),
        ("CAS_MATCH_REG", ["FALSE", "TRUE"], {}),
    ]
    for reg in regs:
        s.append(("REG_{}_CLK".format(reg), clks, {"REG_{}_CE".format(reg): "CE3", "REG_{}_RST".format(reg): "RST3"}))
        s.append(("REG_{}_CE".format(reg), cens, {"REG_{}_CLK".format(reg): "CLK0"}))
        s.append(("REG_{}_RST".format(reg), rsts, {"REG_{}_CLK".format(reg): "CLK0"}))
    return s


mult_settings = [
    ("GSR", ["ENABLED", "DISABLED"], {}),
    ("HIGHSPEED_CLK", clks, {"SOURCEA_MODE": "HIGHSPEED"}),
] + [("{}_DIV".format(clk), ["ENABLED", "DISABLED"], {}) for clk in ["CLK0", "CLK1", "CLK2", "CLK3"]]

all_regs = regs + ["INPUTC"]
mode_base = dict(**{"REG_{}_CE".format(r): "CE3" for r in all_regs}, **{"REG_{}_RST".format(r): "RST3" for r in all_regs})


def mode_covers_for(fb):
    covers = {"COVER_BASE": ({}, "SOURCEA=0"),
              "COVER_CLK3": ({"REG_{}_CLK".format(r): "CLK3" for r in all_regs}, "SOURCEA=0"),
              "COVER_SOURCEAMUX_SOURCEA": ({}, ""), "COVER_SOURCEAMUX_1": ({}, "SOURCEA=1")}
    for setting, values, extra in settings_for(fb) + mult_settings:
        if setting.startswith("REG_"):
            continue
        for v in values[1:]:
            covers["COVER_{}_{}".format(setting, v)] = (dict(extra, **{setting: v}), "SOURCEA=0")
    return covers


def main():
    pytrellis.load_database("../../../database")

    items = []
    for loc, bel, mult_loc, fb in jobs:
        cfg = FuzzConfig(job=bel, family="ECP5", device="LFE5U-25F", ncl="comps.ncl", tiles=dsp9.dsp_tiles)
        cfg.setup(skip_specimen=True)
        empty_bitfile = cfg.build_design(cfg.ncl, substs(loc, mult_loc, None))
        base = {"FB_MUX": fb[0]}
        covers = mode_covers_for(fb)

        def get_mode_substs(x, loc=loc, mult_loc=mult_loc, base=base, covers=covers):
            if x == "NONE":
                return substs(loc, mult_loc, None)
            cover, pins = covers.get(x, ({}, "SOURCEA=0"))
            return substs(loc, mult_loc, dict(mode_base, **dict(base, **cover)), pins)
        items.append((cfg, "{}.MODE".format(bel), ["NONE", "PRADD9A"], get_mode_substs, empty_bitfile, list(covers)))

        for setting, values, extra in settings_for(fb):
            if len(values) < 2:
                continue
            def get_substs(x, loc=loc, mult_loc=mult_loc, setting=setting, extra=extra, base=base):
                return substs(loc, mult_loc, dict(base, **extra, **{setting: x}))
            items.append((cfg, "{}.{}".format(bel, setting), values, get_substs, empty_bitfile, None))

        def get_mux_substs(x, loc=loc, mult_loc=mult_loc, base=base):
            return substs(loc, mult_loc, base, {"SOURCEA": "", "0": "SOURCEA=0", "1": "SOURCEA=1"}[x])
        items.append((cfg, "{}.SOURCEAMUX".format(bel), ["SOURCEA", "0", "1"], get_mux_substs, empty_bitfile, None))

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


if __name__ == "__main__":
    main()
