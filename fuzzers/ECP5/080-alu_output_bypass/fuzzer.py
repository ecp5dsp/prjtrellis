from fuzzconfig import FuzzConfig
import nonrouting
import pytrellis
import fuzzloops
import tiles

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

halves = [("left", "ALU54_3"), ("right", "ALU54_7")]

registers = [("OUTPUT0", "o0clk"), ("OUTPUT1", "o1clk"), ("FLAG", "flagclk")]


def reg_clk_bits(alu, reg):
    out = []
    for tile in dsp_tiles:
        db = pytrellis.get_tile_bitdata(pytrellis.TileLocator("ECP5", "LFE5U-25F", tiles.type_from_fullname(tile)))
        for sig in ("CLK", "CE", "RST"):
            name = "{}.REG_{}_{}".format(alu, reg, sig)
            if name not in db.get_settings_enums():
                continue
            esb = db.get_data_for_enum(name)
            for opt in esb.options.values():
                for b in opt.bits:
                    out.append((tile, b.frame, b.bit))
    return out


def main():
    pytrellis.load_database("../../../database")

    items = []
    for half, alu in halves:
        cfg = FuzzConfig(job=alu, family="ECP5", device="LFE5U-25F", ncl="alu_{}.v".format(half), tiles=dsp_tiles)
        cfg.setup(skip_specimen=True)
        all_reg = dict(o0clk="CLK0", o1clk="CLK0", flagclk="CLK0")
        baseline = cfg.build_design(cfg.ncl, all_reg, "baseline_")
        for reg, param in registers:
            items.append((cfg, alu, reg, param, all_reg, baseline))

    def per_item(item):
        cfg, alu, reg, param, all_reg, baseline = item
        nonrouting.fuzz_enum_setting(cfg, "{}.{}_BYP".format(alu, reg), ["OFF", "ON"],
                                     lambda x: dict(all_reg, **{param: "NONE" if x == "ON" else "CLK0"}),
                                     baseline, False, ignore_bits=reg_clk_bits(alu, reg), skip_empty=True)

    fuzzloops.parallel_foreach(items, per_item)


if __name__ == "__main__":
    main()
