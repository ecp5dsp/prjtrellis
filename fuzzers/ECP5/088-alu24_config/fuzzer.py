from fuzzconfig import FuzzConfig
import nonrouting
import pytrellis
import fuzzloops
import dsp9
import tiles

LEFT = ["MULT9_R13C4", "MULT9_R13C5", "MULT18_R13C4", "MULT18_R13C5"]
RIGHT = ["MULT9_R13C8", "MULT9_R13C9", "MULT18_R13C8", "MULT18_R13C9"]
jobs = [
    ("ALU24_R13C6", "ALU24_2", LEFT),
    ("ALU54_R13C7", "ALU24_3", LEFT),
    ("ALU24_R13C10", "ALU24_6", RIGHT),
    ("ALU54_R13C11", "ALU24_7", RIGHT),
]

MULT_PINS = "SOURCEA=0,SOURCEB=0"


def pins(opcinsel="0", opaddnsub=None):
    return ",".join(["OPCINSEL=" + opcinsel] + (["OPADDNSUB=" + opaddnsub] if opaddnsub else []))


def substs(loc, mults, settings, alu_pins=None):
    comps = [("MULT9X9D", m, {}, MULT_PINS) for m in mults]
    if settings is not None:
        comps.append(("ALU24B", loc, settings, pins() if alu_pins is None else alu_pins))
    return dsp9.substs(comps)


clks = ["NONE", "CLK0", "CLK1", "CLK2", "CLK3"]
cens = ["CE0", "CE1", "CE2", "CE3"]
rsts = ["RST0", "RST1", "RST2", "RST3"]
regs = ["OUTPUT", "OPCODE_0", "OPCODE_1", "INPUTCFB"]

settings = [
    ("RESETMODE", ["SYNC", "ASYNC"], {}),
    ("GSR", ["ENABLED", "DISABLED"], {}),
] + [("{}_DIV".format(clk), ["ENABLED", "DISABLED"], {}) for clk in ["CLK0", "CLK1", "CLK2", "CLK3"]]
for reg in regs:
    settings.append(("REG_{}_CLK".format(reg), clks, {"REG_{}_CE".format(reg): "CE3", "REG_{}_RST".format(reg): "RST3"}))
    settings.append(("REG_{}_CE".format(reg), cens, {"REG_{}_CLK".format(reg): "CLK0"}))
    settings.append(("REG_{}_RST".format(reg), rsts, {"REG_{}_CLK".format(reg): "CLK0"}))

muxes = [("OPADDNSUBMUX", ["OPADDNSUB", "INV"], {"OPADDNSUB": pins(), "INV": pins(opaddnsub="0")}),
         ("OPCINSEL", ["0", "1"], {"0": pins(), "1": pins("1")})]

mode_base = dict(**{"REG_{}_CE".format(r): "CE3" for r in regs}, **{"REG_{}_RST".format(r): "RST3" for r in regs})
mode_covers = {"COVER_BASE": ({}, pins()), "COVER_CLK3": ({"REG_{}_CLK".format(r): "CLK3" for r in regs}, pins())}
for setting, values, extra in settings:
    if setting.startswith("REG_"):
        continue
    for v in values[1:]:
        mode_covers["COVER_{}_{}".format(setting, v)] = (dict(extra, **{setting: v}), pins())
for mux, values, p in muxes:
    for v in values:
        mode_covers["COVER_{}_{}".format(mux, v)] = ({}, p[v])


def clear_defaults():
    for tile in dsp9.dsp_tiles:
        db = pytrellis.get_tile_bitdata(pytrellis.TileLocator("ECP5", "LFE5U-25F", tiles.type_from_fullname(tile)))
        changed = False
        for name in list(db.get_settings_enums()):
            if name not in ("ALU24_3.REG_INPUTCFB_CLK", "ALU24_7.REG_INPUTCFB_CLK"):
                continue
            old = db.get_data_for_enum(name)
            esb = pytrellis.EnumSettingBits()
            esb.name = name
            for val, bg in old.options.items():
                esb.options[val] = bg
            db.remove_setting_enum(name)
            db.add_setting_enum(esb)
            changed = True
        if changed:
            db.save()


def main():
    pytrellis.load_database("../../../database")

    items = []
    for loc, bel, mults in jobs:
        cfg = FuzzConfig(job=bel, family="ECP5", device="LFE5U-25F", ncl="comps.ncl", tiles=dsp9.dsp_tiles)
        cfg.setup(skip_specimen=True)
        empty_bitfile = cfg.build_design(cfg.ncl, substs(loc, mults, None))

        def get_mode_substs(x, loc=loc, mults=mults):
            if x == "NONE":
                return substs(loc, mults, None)
            cover, p = mode_covers.get(x, ({}, pins()))
            return substs(loc, mults, dict(mode_base, **cover), p)
        items.append((cfg, "{}.MODE".format(bel), ["NONE", "ALU24B"], get_mode_substs, empty_bitfile,
                      list(mode_covers)))

        for setting, values, extra in settings:
            def get_substs(x, loc=loc, mults=mults, setting=setting, extra=extra):
                return substs(loc, mults, dict(extra, **{setting: x}))
            items.append((cfg, "{}.{}".format(bel, setting), values, get_substs, empty_bitfile, None))

        for mux, values, p in muxes:
            def get_mux_substs(x, loc=loc, mults=mults, p=p):
                return substs(loc, mults, {}, p[x])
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
    clear_defaults()


if __name__ == "__main__":
    main()
