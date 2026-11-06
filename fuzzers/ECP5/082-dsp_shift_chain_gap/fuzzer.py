import pytrellis


def main():
    pytrellis.load_database("../../../database")
    db = pytrellis.get_tile_bitdata(pytrellis.TileLocator("ECP5", "LFE5U-25F", "DSP_CMUX_UL"))
    for i in range(18):
        fc = pytrellis.FixedConnection()
        fc.source = "W4_JSROB{}_MULT18".format(i)
        fc.sink = "E2_JSRIB{}_MULT18".format(i)
        db.add_fixed_conn(fc)
    db.save()


if __name__ == "__main__":
    main()
