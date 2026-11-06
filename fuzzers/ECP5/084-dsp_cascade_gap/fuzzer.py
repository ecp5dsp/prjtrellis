import pytrellis


def main():
    pytrellis.load_database("../../../database")
    db = pytrellis.get_tile_bitdata(pytrellis.TileLocator("ECP5", "LFE5U-25F", "DSP_CMUX_UL"))
    conns = [("W2_JR{}_ALU54".format(i), "E5_JCIN{}_ALU54".format(i)) for i in range(54)]
    conns.append(("W2_JSIGNEDR_ALU54", "E5_JSIGNEDCIN_ALU54"))
    conns += [("W3_JR{}_ALU24".format(i), "E4_JCIN{}_ALU24".format(i)) for i in range(24)]
    for src, sink in conns:
        fc = pytrellis.FixedConnection()
        fc.source = src
        fc.sink = sink
        db.add_fixed_conn(fc)
    db.save()


if __name__ == "__main__":
    main()
