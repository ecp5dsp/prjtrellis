from fuzzconfig import FuzzConfig
import pytrellis
import tiles
import dsp9

jobs = [
    ("ALU24_R13C6", "ALU24_2", "MULT9_R13C4", "MULT9_R13C5"),
    ("ALU54_R13C7", "ALU24_3", "MULT18_R13C4", "MULT18_R13C5"),
    ("ALU24_R13C10", "ALU24_6", "MULT9_R13C8", "MULT9_R13C9"),
    ("ALU54_R13C11", "ALU24_7", "MULT18_R13C8", "MULT18_R13C9"),
]


def candidates(alu54):
    out = set()
    for t in dsp9.dsp_tiles:
        db = pytrellis.get_tile_bitdata(pytrellis.TileLocator("ECP5", "LFE5U-25F", tiles.type_from_fullname(t)))
        for e in ("OUTPUT0_BYP", "OUTPUT1_BYP", "FLAG_BYP"):
            n = "{}.{}".format(alu54, e)
            if n in db.get_settings_enums():
                out |= {(t, b.frame, b.bit) for b in db.get_data_for_enum(n).options["ON"].bits}
    return sorted(out)


def main():
    pytrellis.load_database("../../../database")
    for loc, bel, ma, mb in jobs:
        alu54 = "ALU54_3" if bel in ("ALU24_2", "ALU24_3") else "ALU54_7"
        cfg = FuzzConfig(job="OUTBYP_" + bel, family="ECP5", device="LFE5U-25F", ncl="outbyp.v", tiles=dsp9.dsp_tiles)
        cfg.setup(skip_specimen=True)
        chip = pytrellis.Bitstream.read_bit(cfg.build_design(cfg.ncl, dict(loc=loc, ma=ma, mb=mb))).deserialise_chip()
        on = [(t, f, b) for t, f, b in candidates(alu54) if chip.tiles[t].cram.bit(f, b)]
        assert on, bel
        name = "{}.OUTPUT_BYP".format(bel)
        for tile in sorted({t for t, _, _ in on}):
            db = pytrellis.get_tile_bitdata(pytrellis.TileLocator("ECP5", "LFE5U-25F", tiles.type_from_fullname(tile)))
            if name in db.get_settings_enums():
                db.remove_setting_enum(name)
            esb = pytrellis.EnumSettingBits()
            esb.name = name
            esb.options["OFF"] = pytrellis.BitGroup()
            bg = pytrellis.BitGroup()
            for t, f, b in on:
                if t == tile:
                    cb = pytrellis.ConfigBit()
                    cb.frame, cb.bit, cb.inv = f, b, False
                    bg.bits.add(cb)
            esb.options["ON"] = bg
            db.add_setting_enum(esb)
            db.save()
        print("{}: {}".format(name, " ".join("{} F{}B{}".format(t, f, b) for t, f, b in on)))


if __name__ == "__main__":
    main()
