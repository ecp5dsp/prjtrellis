import pytrellis


def main():
    pytrellis.load_database("../../../database")
    db = pytrellis.get_tile_bitdata(pytrellis.TileLocator("ECP5", "LFE5U-25F", "DSP_CMUX_UL"))
    for i in range(18):
        for src in ("MULT18", "MULT9"):
            for dst in ("MULT18", "MULT9"):
                fc = pytrellis.FixedConnection()
                fc.source = "W4_JSROB{}_{}".format(i, src)
                fc.sink = "E2_JSRIB{}_{}".format(i, dst)
                db.add_fixed_conn(fc)
    db.save()


if __name__ == "__main__":
    main()
