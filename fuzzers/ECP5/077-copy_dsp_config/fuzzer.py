import dbcopy
import pytrellis

DSP_PREFIXES = ("MULT18_", "MULT9", "ALU54_", "ALU24_", "PRADD", "DSP_")


def main():
    pytrellis.load_database("../../../database")
    copy_rules = {
        "MIB_DSP8": ["DSP_SPINE_UL0", "DSP_SPINE_UR0", "DSP_SPINE_UR1"],
    }
    for src, dest_tiles in sorted(copy_rules.items()):
        for dest in dest_tiles:
            dstdb = pytrellis.get_tile_bitdata(pytrellis.TileLocator("ECP5", "LFE5U-25F", dest))
            for e in dstdb.get_settings_enums():
                if e.startswith(DSP_PREFIXES):
                    dstdb.remove_setting_enum(e)
            for w in dstdb.get_settings_words():
                if w.startswith(DSP_PREFIXES):
                    dstdb.remove_setting_word(w)
            dbcopy.dbcopy("ECP5", "LFE5U-25F", src, dest, copy_conns=True, copy_muxes=True, copy_enums=True,
                          copy_words=True)
            dstdb.save()


if __name__ == "__main__":
    main()
