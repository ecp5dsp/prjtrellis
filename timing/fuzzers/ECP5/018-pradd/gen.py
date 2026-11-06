import importlib.util
import os
import sys

_spec = importlib.util.spec_from_file_location(
    "alu_gen", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "016-alu", "gen.py"))
alu_gen = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(alu_gen)

bus, place, BLOCKS = alu_gen.bus, alu_gen.place, alu_gen.BLOCKS
REGS = ("INPUTA", "INPUTB", "INPUTC", "OPPRE")
SA = {"AS": "A_SHIFT", "CS": "C_SHIFT", "AC": "A_C_DYNAMIC"}
SB = {"PAR": "PARALLEL", "SH": "SHIFT", "INT": "INTERNAL"}
SYM = {"D": "DIRECT", "I": "INTERNAL"}
FB = {"S": "SHIFT", "B": "SHIFT_BYPASS"}


def variant(name):
    mode, regs = name.split("__")
    sa, sb, sf = mode.split("_")
    regs = [] if regs == "NONE" else regs.split("_")
    assert all(r in REGS for r in regs), name
    return dict(SOURCEA_MODE=SA[sa], SOURCEB_MODE=SB[sb], SYMMETRY_MODE=SYM[sf[0]], FB_MUX=FB[sf[1]]), regs


def unit(v, k, col, sria, srib, mult_srib):
    params, regs = variant(v)
    assert params["FB_MUX"] != "DISABLED", v
    if k in (0, 4):
        params["FB_MUX"] = "DISABLED"
    pn, mn = "p{}_{}".format(k, v), "m{}_{}".format(k, v)
    pw, mw = "w_" + pn, "w_" + mn
    clk = {r: "CLK0" if r in regs else "NONE" for r in REGS}
    sri = ""
    if sria:
        sri += bus("SRIA", "w_" + sria + "_sroa", 18) + ", "
    if srib:
        sri += bus("SRIB", "w_" + srib + "_srob", 18) + ", "
    uses_sria = params["SOURCEA_MODE"] in ("A_SHIFT", "C_SHIFT")
    srca = "SOURCEA" if sria or not uses_sria else "1'b0"
    s = "    wire [17:0] {pw}_po, {pw}_sroa, {pw}_srob; wire [35:0] {mw}_p; wire [17:0] {mw}_sroa, {mw}_srob;\n".format(
        pw=pw, mw=mw)
    s += """    {loc} PRADD18A #(.REG_INPUTA_CLK("{INPUTA}"), .REG_INPUTB_CLK("{INPUTB}"), .REG_INPUTC_CLK("{INPUTC}"),
        .REG_OPPRE_CLK("{OPPRE}"), .SOURCEA_MODE("{SOURCEA_MODE}"), .SOURCEB_MODE("{SOURCEB_MODE}"),
        .SYMMETRY_MODE("{SYMMETRY_MODE}"), .FB_MUX("{FB_MUX}"), .GSR("DISABLED"), .RESETMODE("SYNC")) {pn} (
        {pa}, {pb}, {c}, {sri}.SOURCEA({srca}), .OPPRE(OPPRE), .CLK0(CLK), .CE0(CE), .RST0(RST),
        {po}, {sroa}, {srob});
""".format(loc=place(13, col, "PRADD18_{}".format(k)), pn=pn, pa=bus("PA", "PA", 18), pb=bus("PB", "PB", 18),
           c=bus("C", "C", 18), sri=sri, srca=srca, po=bus("PO", pw + "_po", 18), sroa=bus("SROA", pw + "_sroa", 18),
           srob=bus("SROB", pw + "_srob", 18), **clk, **params)
    msri = bus("SRIA", "w_m{}_{}_sroa".format(k - 1, v), 18) + ", " if k in (1, 5) else ""
    msri += bus("SRIB", "w_" + mult_srib + "_srob", 18) + ", " if mult_srib else ""
    s += """    {loc} MULT18X18D #(.REG_INPUTC_CLK("{INPUTC}"), .GSR("DISABLED"), .RESETMODE("SYNC")) {mn} (
        {a}, {b}, {c}, {msri}.SIGNEDA(SIGNEDA), .SIGNEDB(SIGNEDB), .SOURCEA(1'b0), .SOURCEB(1'b0),
        .CLK0(CLK), .CE0(CE), .RST0(RST), {p}, {sroa}, {srob});
""".format(loc=place(13, col, "MULT18_{}".format(k)), mn=mn, a=bus("A", pw + "_po", 18), b=bus("B", "PB", 18),
           c=bus("C", "C", 18), msri=msri, p=bus("P", mw + "_p", 36), sroa=bus("SROA", mw + "_sroa", 18),
           srob=bus("SROB", mw + "_srob", 18), INPUTC=clk["INPUTC"])
    return s, mw + "_p"


def design(names):
    assert len(names) == len(BLOCKS)
    s = ("module top(input [17:0] PA, PB, C, input SOURCEA, OPPRE, SIGNEDA, SIGNEDB, input CLK, CE, RST,\n"
         "           output [{}:0] Q);\n").format(len(names) - 1)
    units = [(i, k) for i in range(len(BLOCKS)) for k in (0, 1, 4, 5)]
    name = lambda u, kind: "{}{}_{}".format(kind, u[1], names[u[0]])
    outs = {}
    for j, u in enumerate(units):
        i, k = u
        sria = name((i, k - 1), "p") if k in (1, 5) else None
        srib = name(units[j + 1], "p") if j + 1 < len(units) else None
        mult_srib = name(units[j - 1], "m") if j > 0 else None
        v, o = unit(names[i], k, BLOCKS[i] + k, sria, srib, mult_srib)
        s += v
        outs.setdefault(i, []).append(o)
    for i in outs:
        s += "    assign Q[{}] = ^{{{}}};\n".format(i, ", ".join(outs[i]))
    return s + "endmodule\n"


DESIGNS = {
    "none": ["AS_PAR_DS__NONE", "AS_SH_IS__NONE", "AS_INT_IB__NONE", "CS_PAR_IS__NONE", "CS_SH_IB__NONE",
             "AC_PAR_DS__NONE", "AC_INT_IS__NONE"],
    "inputa": ["AS_PAR_IS__INPUTA", "AS_PAR_DS__INPUTA", "CS_PAR_IS__INPUTA", "AC_PAR_IS__INPUTA",
               "AC_PAR_DS__INPUTA", "AS_SH_IB__INPUTA", "CS_INT_IS__INPUTA"],
    "inputb": ["AS_PAR_IS__INPUTB", "AS_SH_IS__INPUTB", "AS_INT_IS__INPUTB", "AS_SH_IB__INPUTB",
               "AC_PAR_DS__INPUTB", "CS_SH_IS__INPUTB", "AS_PAR_DB__INPUTB"],
    "oppre_c": ["AS_PAR_IS__OPPRE", "AC_PAR_DS__OPPRE", "CS_SH_IB__OPPRE", "AC_PAR_IS__INPUTC",
                "CS_PAR_IS__INPUTC", "CS_SH_IB__INPUTC", "AC_INT_IS__INPUTC"],
    "multi": ["AS_PAR_IS__INPUTA_INPUTB", "AS_SH_IS__INPUTA_OPPRE", "AC_PAR_DS__INPUTB_OPPRE",
              "AS_INT_IB__INPUTA_INPUTB_OPPRE", "AC_PAR_IS__INPUTA_INPUTC", "AC_SH_IS__INPUTA_INPUTB_INPUTC_OPPRE",
              "CS_SH_IB__INPUTB_INPUTC"],
}
STORED = ["NONE", "INPUTA", "INPUTB", "INPUTC", "OPPRE"]

if __name__ == "__main__":
    print(design(DESIGNS[sys.argv[1]]), end="")
