from fuzzconfig import FuzzConfig
import nonrouting
import pytrellis
import fuzzloops

dsp_tiles = [
    "MIB_R13C4:MIB_DSP0", "MIB_R13C4:MIB2_DSP0",
    "MIB_R13C5:MIB_DSP1", "MIB_R13C5:MIB2_DSP1",
    "MIB_R13C6:MIB_DSP2", "MIB_R13C6:MIB2_DSP2",
    "MIB_R13C7:MIB_DSP3", "MIB_R13C7:MIB2_DSP3",
    "MIB_R13C8:MIB_DSP4", "MIB_R13C8:MIB2_DSP4",
    "MIB_R13C9:MIB_DSP5", "MIB_R13C9:MIB2_DSP5",
    "MIB_R13C10:MIB_DSP6", "MIB_R13C10:MIB2_DSP6",
    "MIB_R13C11:MIB_DSP7", "MIB_R13C11:MIB2_DSP7",
    "MIB_R13C12:MIB_DSP8", "MIB_R13C12:MIB2_DSP8",
]

jobs = [
    ("PRADD18_R13C4", "PRADD18_0", "MULT18_R13C4"),
    ("PRADD18_R13C5", "PRADD18_1", "MULT18_R13C5"),
    ("PRADD18_R13C8", "PRADD18_4", "MULT18_R13C8"),
    ("PRADD18_R13C9", "PRADD18_5", "MULT18_R13C9"),
]


def fmt(settings):
    return ",".join("{}={}".format(k, v) for k, v in settings.items())


CTL = "CLK0=#SIG,CLK1=#SIG,CLK2=#SIG,CLK3=#SIG,CE0=#INV,CE1=#INV,CE2=#INV,CE3=#INV,RST0=#INV,RST1=#INV,RST2=#INV,RST3=#INV"


def substs(loc, mult_loc, settings, pins="SOURCEA=0"):
    return dict(loc=loc, mult_loc=mult_loc, comment="//" if settings is None else "", settings=fmt(settings or {}),
                mult_settings="", pins=",".join(p for p in (CTL, pins) if p))


clks = ["NONE", "CLK0", "CLK1", "CLK2", "CLK3"]
cens = ["CE0", "CE1", "CE2", "CE3"]
rsts = ["RST0", "RST1", "RST2", "RST3"]
regs = ["INPUTA", "INPUTB", "OPPRE"]

settings = [
    ("SOURCEA_MODE", ["A_SHIFT", "C_SHIFT", "A_C_DYNAMIC", "HIGHSPEED"], {}),
    ("SOURCEB_MODE", ["SHIFT", "PARALLEL", "INTERNAL"], {}),
    ("FB_MUX", ["SHIFT", "SHIFT_BYPASS", "DISABLED"], {}),
    ("SYMMETRY_MODE", ["DIRECT", "INTERNAL"], {}),
    ("RESETMODE", ["SYNC", "ASYNC"], {}),
    ("CAS_MATCH_REG", ["FALSE", "TRUE"], {}),
]
for reg in regs:
    settings.append(("REG_{}_CLK".format(reg), clks, {"REG_{}_CE".format(reg): "CE3", "REG_{}_RST".format(reg): "RST3"}))
    settings.append(("REG_{}_CE".format(reg), cens, {"REG_{}_CLK".format(reg): "CLK0"}))
    settings.append(("REG_{}_RST".format(reg), rsts, {"REG_{}_CLK".format(reg): "CLK0"}))

mult_settings = [
    ("GSR", ["ENABLED", "DISABLED"], {}),
    ("HIGHSPEED_CLK", clks, {"SOURCEA_MODE": "HIGHSPEED"}),
] + [("{}_DIV".format(clk), ["ENABLED", "DISABLED"], {}) for clk in ["CLK0", "CLK1", "CLK2", "CLK3"]]

all_regs = regs + ["INPUTC"]
mode_base = dict(**{"REG_{}_CE".format(r): "CE3" for r in all_regs}, **{"REG_{}_RST".format(r): "RST3" for r in all_regs})
mode_covers = {"COVER_BASE": ({}, "SOURCEA=0"),
               "COVER_CLK3": ({"REG_{}_CLK".format(r): "CLK3" for r in all_regs}, "SOURCEA=0"),
               "COVER_SOURCEAMUX_SOURCEA": ({}, ""), "COVER_SOURCEAMUX_1": ({}, "SOURCEA=1")}
for setting, values, extra in settings + mult_settings:
    if setting.startswith("REG_"):
        continue
    for v in values[1:]:
        mode_covers["COVER_{}_{}".format(setting, v)] = (dict(extra, **{setting: v}), "SOURCEA=0")


def main():
    pytrellis.load_database("../../../database")

    items = []
    for loc, bel, mult_loc in jobs:
        cfg = FuzzConfig(job=bel, family="ECP5", device="LFE5U-25F", ncl="pradd.ncl", tiles=dsp_tiles)
        cfg.setup(skip_specimen=True)
        empty_bitfile = cfg.build_design(cfg.ncl, substs(loc, mult_loc, None))

        def get_mode_substs(x, loc=loc, mult_loc=mult_loc):
            if x == "NONE":
                return substs(loc, mult_loc, None)
            cover, pins = mode_covers.get(x, ({}, "SOURCEA=0"))
            return substs(loc, mult_loc, dict(mode_base, **cover), pins)
        items.append((cfg, "{}.MODE".format(bel), ["NONE", "PRADD18A"], get_mode_substs, empty_bitfile,
                      list(mode_covers)))

        for setting, values, extra in settings:
            def get_substs(x, loc=loc, mult_loc=mult_loc, setting=setting, extra=extra):
                return substs(loc, mult_loc, dict(extra, **{setting: x}))
            items.append((cfg, "{}.{}".format(bel, setting), values, get_substs, empty_bitfile, None))

        def get_mux_substs(x, loc=loc, mult_loc=mult_loc):
            return substs(loc, mult_loc, {}, {"SOURCEA": "", "0": "SOURCEA=0", "1": "SOURCEA=1"}[x])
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
