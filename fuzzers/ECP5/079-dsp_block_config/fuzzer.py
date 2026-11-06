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

halves = [
    ("ALU54_R13C7", "ALU54_3", [("MULT18_R13C4", "MULT18_0"), ("MULT18_R13C5", "MULT18_1")]),
    ("ALU54_R13C11", "ALU54_7", [("MULT18_R13C8", "MULT18_4"), ("MULT18_R13C9", "MULT18_5")]),
]

clks = ["NONE", "CLK0", "CLK1", "CLK2", "CLK3"]
cens = ["CE0", "CE1", "CE2", "CE3"]
rsts = ["RST0", "RST1", "RST2", "RST3"]

mult_settings = [
    ("MULT_BYPASS", ["DISABLED", "ENABLED"], {}),
    ("CAS_MATCH_REG", ["FALSE", "TRUE"], {}),
    ("HIGHSPEED_CLK", clks, {}),
    ("REG_INPUTC_CE", cens, {"REG_INPUTC_CLK": "CLK0"}),
    ("REG_INPUTC_RST", rsts, {"REG_INPUTC_CLK": "CLK0"}),
    ("REG_OUTPUT_CE", cens, {"REG_OUTPUT_CLK": "CLK0"}),
    ("REG_OUTPUT_RST", rsts, {"REG_OUTPUT_CLK": "CLK0"}),
]

alu_settings = [
    ("REG_INPUTCFB_CLK", clks, {"REG_INPUTCFB_CE": "CE3", "REG_INPUTCFB_RST": "RST3"}),
    ("REG_INPUTCFB_CE", cens, {"REG_INPUTCFB_CLK": "CLK0"}),
    ("REG_INPUTCFB_RST", rsts, {"REG_INPUTCFB_CLK": "CLK0"}),
    ("REG_INPUTC0_CE", cens, {"REG_INPUTC0_CLK": "CLK0"}),
    ("REG_INPUTC0_RST", rsts, {"REG_INPUTC0_CLK": "CLK0"}),
    ("REG_INPUTC1_CE", cens, {"REG_INPUTC1_CLK": "CLK0"}),
    ("REG_INPUTC1_RST", rsts, {"REG_INPUTC1_CLK": "CLK0"}),
    ("REG_OUTPUT0_CE", cens, {"REG_OUTPUT0_CLK": "CLK0"}),
    ("REG_OUTPUT1_CE", cens, {"REG_OUTPUT1_CLK": "CLK0"}),
    ("REG_OUTPUT0_RST", rsts, {"REG_OUTPUT0_CLK": "CLK0"}),
    ("REG_OUTPUT1_RST", rsts, {"REG_OUTPUT1_CLK": "CLK0"}),
    ("REG_FLAG_CE", cens, {"REG_FLAG_CLK": "CLK0"}),
    ("REG_FLAG_RST", rsts, {"REG_FLAG_CLK": "CLK0"}),
]


def fmt(settings):
    return ",".join("{}={}".format(k, v) for k, v in settings.items())


def main():
    pytrellis.load_database("../../../database")

    items = []
    for alu_loc, alu, mults in halves:
        cfg = FuzzConfig(job=alu, family="ECP5", device="LFE5U-25F", ncl="empty.ncl", tiles=dsp_tiles)
        cfg.setup()
        empty_bitfile = cfg.build_design(cfg.ncl, {})
        cfg.ncl = "dspblock.ncl"

        def substs(alu_loc=alu_loc, mults=mults, alu_s=None, m0_s=None, m1_s=None):
            return dict(alu_loc=alu_loc, m0_loc=mults[0][0], m1_loc=mults[1][0],
                        alu_settings=fmt(alu_s or {}), m0_settings=fmt(m0_s or {}), m1_settings=fmt(m1_s or {}))

        for i, (_, mult) in enumerate(mults):
            for setting, values, extra in mult_settings:
                def get_substs(x, i=i, setting=setting, extra=extra, substs=substs):
                    s = dict(extra, **{setting: x})
                    return substs(m0_s=s) if i == 0 else substs(m1_s=s)
                items.append((cfg, "{}.{}".format(mult, setting), values, get_substs, empty_bitfile))
        for setting, values, extra in alu_settings:
            def get_substs(x, setting=setting, extra=extra, substs=substs):
                return substs(alu_s=dict(extra, **{setting: x}))
            items.append((cfg, "{}.{}".format(alu, setting), values, get_substs, empty_bitfile))

    def per_item(item):
        cfg, name, values, get_substs, empty_bitfile = item
        nonrouting.fuzz_enum_setting(cfg, name, values, get_substs, empty_bitfile, False)

    fuzzloops.parallel_foreach(items, per_item)


if __name__ == "__main__":
    main()
