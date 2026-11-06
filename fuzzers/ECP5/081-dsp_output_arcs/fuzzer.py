import pytrellis

tiles = ["MIB2_DSP{}".format(i) for i in range(9)]


def main():
    pytrellis.load_database("../../../database")
    for tile in tiles:
        db = pytrellis.get_tile_bitdata(pytrellis.TileLocator("ECP5", "LFE5U-25F", tile))
        byp = set()
        for name in db.get_settings_enums():
            if name.startswith("ALU54_") and name.endswith("_BYP"):
                byp |= {(b.frame, b.bit) for b in db.get_data_for_enum(name).options["ON"].bits}
        if not byp:
            continue
        nconn = narc = 0
        for sink in db.get_sinks():
            mux = db.get_mux_data_for_sink(sink)
            for src in mux.get_sources():
                arc = mux.arcs[src]
                bits = [b for b in arc.bits.bits]
                if not any((b.frame, b.bit) in byp and not b.inv for b in bits):
                    continue
                assert len(mux.get_sources()) == 1, (tile, sink)
                keep = [b for b in bits if (b.frame, b.bit) not in byp]
                db.remove_mux_arc(sink, src)
                if keep:
                    new = pytrellis.ArcData()
                    new.source, new.sink = src, sink
                    for b in keep:
                        new.bits.bits.add(b)
                    db.add_mux_arc(new)
                    narc += 1
                else:
                    fc = pytrellis.FixedConnection()
                    fc.source, fc.sink = src, sink
                    db.add_fixed_conn(fc)
                    nconn += 1
        print("{}: {} arcs -> fixed connections, {} arcs stripped".format(tile, nconn, narc))
        db.save()


if __name__ == "__main__":
    main()
