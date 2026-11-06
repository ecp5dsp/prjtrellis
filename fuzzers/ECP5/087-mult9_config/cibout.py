from fuzzconfig import FuzzConfig
import pytrellis
import tiles
import fuzzloops
import dsp9
import fuzzer

ON = {}


def mult18_on_bits():
    for t in dsp9.dsp_tiles:
        db = pytrellis.get_tile_bitdata(pytrellis.TileLocator("ECP5", "LFE5U-25F", tiles.type_from_fullname(t)))
        for x in (0, 1, 4, 5):
            n = "MULT18_{}.CIBOUT_BYP".format(x)
            if n in db.get_settings_enums():
                bits = [(b.frame, b.bit) for b in db.get_data_for_enum(n).options["ON"].bits]
                if bits:
                    ON[x] = (t, bits)


def main():
    pytrellis.load_database("../../../database")
    mult18_on_bits()

    def per_job(job):
        loc, bel = job
        x = int(bel[-1])
        cfg = FuzzConfig(job="CIBOUT_" + bel, family="ECP5", device="LFE5U-25F", ncl="cibout.v", tiles=dsp9.dsp_tiles)
        cfg.setup(skip_specimen=True)
        chip = pytrellis.Bitstream.read_bit(cfg.build_design(cfg.ncl, dict(loc=loc))).deserialise_chip()
        tile, bits = ON[x]
        on = [fb for fb in bits if chip.tiles[tile].cram.bit(*fb)]
        assert len(on) == 1, (bel, on)
        db = pytrellis.get_tile_bitdata(pytrellis.TileLocator("ECP5", "LFE5U-25F", tiles.type_from_fullname(tile)))
        name = "{}.CIBOUT_BYP".format(bel)
        if name in db.get_settings_enums():
            db.remove_setting_enum(name)
        esb = pytrellis.EnumSettingBits()
        esb.name = name
        esb.options["OFF"] = pytrellis.BitGroup()
        bg = pytrellis.BitGroup()
        cb = pytrellis.ConfigBit()
        cb.frame, cb.bit, cb.inv = on[0][0], on[0][1], False
        bg.bits.add(cb)
        esb.options["ON"] = bg
        db.add_setting_enum(esb)
        db.save()
        print("{}: {} F{}B{}".format(name, tile, *on[0]))

    for job in fuzzer.jobs:
        per_job(job)


if __name__ == "__main__":
    main()
