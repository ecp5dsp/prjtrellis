from fuzzconfig import FuzzConfig
import interconnect
import pytrellis

dsp_tiles = [
    "MIB_R13C4:MIB_DSP0",  "MIB_R13C4:MIB2_DSP0",
    "MIB_R13C5:MIB_DSP1",  "MIB_R13C5:MIB2_DSP1",
    "MIB_R13C6:MIB_DSP2",  "MIB_R13C6:MIB2_DSP2",
    "MIB_R13C7:MIB_DSP3",  "MIB_R13C7:MIB2_DSP3",
    "MIB_R13C8:MIB_DSP4",  "MIB_R13C8:MIB2_DSP4",
    "MIB_R13C9:MIB_DSP5",  "MIB_R13C9:MIB2_DSP5",
    "MIB_R13C10:MIB_DSP6", "MIB_R13C10:MIB2_DSP6",
    "MIB_R13C11:MIB_DSP7", "MIB_R13C11:MIB2_DSP7",
    "MIB_R13C12:MIB_DSP8", "MIB_R13C12:MIB2_DSP8",
]


def get_tiles(first):
    return [first] + [_ for _ in dsp_tiles if _ != first]


def make_jobs(prefix, ncl, col_range):
    return [((13, col),
             FuzzConfig(job="%s%d" % (prefix, col), family="ECP5", device="LFE5U-25F",
                        ncl=ncl,
                        tiles=get_tiles("MIB_R13C%d:MIB_DSP%d" % (col, col - 4))))
            for col in col_range]


jobs  = make_jobs("FLAGROUTE_L", "dsproute.ncl",       range(4, 8))
jobs += make_jobs("FLAGROUTE_R", "dsproute_right.ncl",  range(8, 13))

jobs += make_jobs("CLKROUTE_L",  "dsproute_clk.ncl",       range(4, 8))
jobs += make_jobs("CLKROUTE_R",  "dsproute_right_clk.ncl",  range(8, 13))


def main():
    pytrellis.load_database("../../../database")
    for loc, cfg in jobs:
        cfg.setup()

        def nn_filter(net, netnames):
            return any(k in net for k in ("EQZ", "EQPAT", "EQOM", "OVER", "UNDER", "ALU", "JR", "JQ", "JF", "MULT",
                                          "DSP", "JP", "JMUI", "JSRO", "JNEXTR", "JCFB", "JPSR", "JMSR", "JCO",
                                          "JSOURCE", "ADD", "JCIN", "JCLK", "JCE", "JRST"))

        interconnect.fuzz_interconnect(config=cfg, location=loc,
                                       netname_predicate=nn_filter,
                                       netname_filter_union=False,
                                       func_cib=True)


if __name__ == "__main__":
    main()
