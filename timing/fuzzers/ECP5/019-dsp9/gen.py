import importlib.util
import os
import sys

_spec = importlib.util.spec_from_file_location(
    "pre_gen", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "018-pradd", "gen.py"))
pre_gen = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pre_gen)

BLOCKS = pre_gen.BLOCKS
HALVES = [(c + o, o) for c in BLOCKS for o in (0, 4)]


def bus(pin, sig, n, offset=0):
    return ", ".join(".{}{}({}[{}])".format(pin, i, sig, i + offset) for i in range(n))


def place(kind, h, col, k):
    hi = h == "h"
    site = {"MULT9": ("MULT9", "MULT18"), "PRADD9": ("PRADD9", "PRADD18"), "ALU24": ("ALU24", "ALU54")}[kind][hi]
    bel = "ALU24_{}".format(k) if kind == "ALU24" else "{}{}_{}".format(kind, "H" if hi else "L", k)
    return '(* LOC="{}_R13C{}", BEL="X{}/Y13/{}" *)'.format(site, col, col, bel)


MREGS = ("INPUTA", "INPUTB", "INPUTC", "PIPELINE", "OUTPUT")


def mult9(name, loc, mode, regs, a, b, c, sria, srib, srca, srcb, p, sroa, srob, signedp=None):
    clk = {r: "CLK0" if r in regs else "NONE" for r in MREGS}
    sri = (bus("SRIA", sria, 9) + ", " if sria else "") + (bus("SRIB", srib, 9) + ", " if srib else "")
    sp = ", .SIGNEDP({})".format(signedp) if signedp else ""
    return """    {loc} MULT9X9D #(.REG_INPUTA_CLK("{INPUTA}"), .REG_INPUTB_CLK("{INPUTB}"),
        .REG_INPUTC_CLK("{INPUTC}"), .REG_PIPELINE_CLK("{PIPELINE}"), .REG_OUTPUT_CLK("{OUTPUT}"),
        .SOURCEB_MODE("{mode}"), .GSR("DISABLED"), .RESETMODE("SYNC")) {name} (
        {a}, {b}, {c}, {sri}.SIGNEDA(SIGNEDA), .SIGNEDB(SIGNEDB), .SOURCEA({srca}), .SOURCEB({srcb}),
        .CLK0(CLK), .CE0(CE), .RST0(RST), {p}, {sroa}, {srob}{sp});
""".format(loc=loc, mode=mode, name=name, a=bus("A", a, 9), b=bus("B", b, 9), c=bus("C", c, 9), sri=sri,
           srca=srca, srcb=srcb, p=bus("P", p, 18), sroa=bus("SROA", sroa, 9), srob=bus("SROB", srob, 9), sp=sp,
           **clk)


MODES = {"BS": "B_SHIFT", "CS": "C_SHIFT", "BC": "B_C_DYNAMIC"}
IN = ["INPUTA", "INPUTB", "INPUTC"]
M_REGS = {
    "NONE": [],
    "INPUT": IN,
    "PIPELINE": ["PIPELINE"],
    "OUTPUT": ["OUTPUT"],
    "ALL": IN + ["PIPELINE", "OUTPUT"],
    "INPUTA_PIPELINE": ["INPUTA", "PIPELINE"],
    "INPUTC_OUTPUT": ["INPUTC", "OUTPUT"],
    "INPUT_OUTPUT": IN + ["OUTPUT"],
}
M_DESIGNS = {
    "m9_0": ["BS__NONE", "BS__INPUT", "BS__PIPELINE", "BS__OUTPUT", "CS__NONE", "CS__INPUT", "CS__PIPELINE"],
    "m9_1": ["CS__OUTPUT", "BS__ALL", "CS__ALL", "BS__INPUTA_PIPELINE", "CS__INPUTC_OUTPUT", "BS__INPUT_OUTPUT"],
}
for _r in ("NONE", "INPUT", "PIPELINE", "OUTPUT", "ALL"):
    M_DESIGNS["m9_bc_" + _r.lower()] = ["BC__" + _r]
M_STORED = ["NONE", "INPUT", "PIPELINE", "OUTPUT"]


def m_variant(name):
    mode, regs = name.split("__")
    return MODES[mode], M_REGS[regs]


def m9_design(names):
    s = ("module top(input [8:0] A, B, C, input SIGNEDA, SIGNEDB, SOURCEA, SOURCEB, input CLK, CE, RST,\n"
         "           output [{}:0] Q);\n").format(len(names) - 1)
    prev_b = {"l": None, "h": None}
    for i, n in enumerate(names):
        mode, regs = m_variant(n)
        outs = []
        for k in (0, 1, 4, 5) if mode != "B_C_DYNAMIC" else (0,):
            for h in "lh":
                name = "m{}{}_{}".format(k, h, n)
                w = "w_" + name
                s += "    wire [17:0] {w}_p; wire [8:0] {w}_sroa, {w}_srob;\n".format(w=w)
                sria = "w_m{}{}_{}_sroa".format(k - 1, h, n) if k in (1, 5) else None
                srib = prev_b[h]
                srcb = "SOURCEB" if srib or mode == "B_C_DYNAMIC" else "1'b0"
                s += mult9(name, place("MULT9", h, BLOCKS[i] + k, k), mode, regs, "A", "B", "C", sria, srib,
                           "SOURCEA" if sria else "1'b0", srcb, w + "_p", w + "_sroa", w + "_srob")
                outs.append(w + "_p")
                prev_b[h] = w + "_srob"
        s += "    assign Q[{}] = ^{{{}}};\n".format(i, ", ".join(outs))
    return s + "endmodule\n"


OP0, OP1 = ["OPCODE_0"], ["OPCODE_1"]
A_REGS = {
    "NONE": [],
    "OUTPUT": ["OUTPUT"],
    "OPIN": OP0,
    "OPPIPE": OP1,
    "OPIN_OPPIPE": OP0 + OP1,
    "OPIN_OUTPUT": OP0 + ["OUTPUT"],
    "ALL": OP0 + OP1 + ["OUTPUT"],
}
A_DESIGNS = {
    "a24_0": ["NONE", "OUTPUT", "OPIN", "OPPIPE", "OPIN_OPPIPE", "OPIN_OUTPUT"],
    "a24_1": ["ALL", "NONE", "OUTPUT", "OPIN", "OPPIPE", "OPIN_OPPIPE"],
}
A_STORED = ["NONE", "OUTPUT", "OPIN", "OPPIPE"]


def a24_design(names, flavours=("r", "co")):
    cells = [("lead", "r")] + [(n, f) for n in names for f in flavours]
    assert len(cells) <= len(HALVES)
    s = "module top(input [8:0] A, B, C, input OP, SIGNEDA, SIGNEDB, input CLK, CE, RST, output [{}:0] Q);\n".format(
        len(cells) - 1)
    prev_b = {"l": None, "h": None}
    prev_r = {"l": None, "h": None}
    for i, (n, f) in enumerate(cells):
        col, z = HALVES[i]
        name = "{}_{}".format(f, n)
        regs = A_REGS.get(n, [])
        cfb = f == "co"
        outs = []
        for h in "lh":
            mp = []
            for j, k in enumerate((z, z + 1)):
                mname = "m{}{}_{}".format(k, h, name)
                w = "w_" + mname
                s += "    wire [17:0] {w}_p; wire [8:0] {w}_sroa, {w}_srob; wire {w}_sp;\n".format(w=w)
                sria = "w_m{}{}_{}_sroa".format(k - 1, h, name) if j == 1 else None
                s += mult9(mname, place("MULT9", h, col + j, k), "B_SHIFT", [], "A", "B", "C", sria, prev_b[h],
                           "1'b0", "1'b0", w + "_p", w + "_sroa", w + "_srob", w + "_sp")
                prev_b[h] = w + "_srob"
                mp.append(w)
            aname = "a{}_{}".format(h, name)
            aw = "w_" + aname
            s += "    wire [23:0] {aw}_r, {aw}_co;\n".format(aw=aw)
            clk = {r: "CLK0" if r in regs else "NONE" for r in ("OUTPUT", "OPCODE_0", "OPCODE_1")}
            params = ('.REG_OUTPUT_CLK("{OUTPUT}"), .REG_OPCODE_0_CLK("{OPCODE_0}"), .REG_OPCODE_1_CLK("{OPCODE_1}"), '
                      .format(**clk))
            params += '.REG_INPUTCFB_CLK("{}"), .GSR("DISABLED"), .RESETMODE("SYNC")'.format("CLK0" if cfb else "NONE")
            conns = [bus("MA", mp[0] + "_p", 18), bus("MB", mp[1] + "_p", 18),
                     ".SIGNEDIA({}_sp), .SIGNEDIB({}_sp)".format(mp[0], mp[1]), ".OPADDNSUB(OP)",
                     ".OPCINSEL(1'b{})".format(1 if prev_r[h] else 0), ".CLK0(CLK), .CE0(CE), .RST0(RST)"]
            if prev_r[h]:
                conns.append(bus("CIN", prev_r[h], 24))
            if cfb:
                conns.append(bus("CFB", aw + "_r", 24))
            conns.append(bus("R", aw + "_r", 24))
            if cfb:
                conns.append(bus("CO", aw + "_co", 24))
            alu_col = col + 2 + (h == "h")
            s += "    {} ALU24B #({}) {} (\n        {});\n".format(place("ALU24", h, alu_col, z + 2 + (h == "h")), params,
                                                              aname, ",\n        ".join(conns))
            outs.append(aw + ("_co" if cfb else "_r"))
            prev_r[h] = aw + "_r"
        s += "    assign Q[{}] = ^{{{}}};\n".format(i, ", ".join(outs))
    return s + "endmodule\n"


P_DESIGNS = {"p9_" + k: v for k, v in pre_gen.DESIGNS.items()}
P_STORED = pre_gen.STORED


def p9_unit(v, k, h, col, sria, srib, mult_srib, mult_sria):
    params, regs = pre_gen.variant(v)
    assert params["FB_MUX"] != "DISABLED", v
    if k in (0, 4):
        params["FB_MUX"] = "DISABLED"
    pn, mn = "p{}{}_{}".format(k, h, v), "m{}{}_{}".format(k, h, v)
    pw, mw = "w_" + pn, "w_" + mn
    clk = {r: "CLK0" if r in regs else "NONE" for r in pre_gen.REGS}
    sri = (bus("SRIA", "w_" + sria + "_sroa", 9) + ", " if sria else "") + \
          (bus("SRIB", "w_" + srib + "_srob", 9) + ", " if srib else "")
    uses_sria = params["SOURCEA_MODE"] in ("A_SHIFT", "C_SHIFT")
    srca = "SOURCEA" if sria or not uses_sria else "1'b0"
    s = "    wire [8:0] {pw}_po, {pw}_sroa, {pw}_srob; wire [17:0] {mw}_p; wire [8:0] {mw}_sroa, {mw}_srob;\n".format(
        pw=pw, mw=mw)
    s += """    {loc} PRADD9A #(.REG_INPUTA_CLK("{INPUTA}"), .REG_INPUTB_CLK("{INPUTB}"), .REG_INPUTC_CLK("{INPUTC}"),
        .REG_OPPRE_CLK("{OPPRE}"), .SOURCEA_MODE("{SOURCEA_MODE}"), .SOURCEB_MODE("{SOURCEB_MODE}"),
        .SYMMETRY_MODE("{SYMMETRY_MODE}"), .FB_MUX("{FB_MUX}"), .GSR("DISABLED"), .RESETMODE("SYNC")) {pn} (
        {pa}, {pb}, {c}, {sri}.SOURCEA({srca}), .OPPRE(OPPRE), .CLK0(CLK), .CE0(CE), .RST0(RST),
        {po}, {sroa}, {srob});
""".format(loc=place("PRADD9", h, col, k), pn=pn, pa=bus("PA", "PA", 9), pb=bus("PB", "PB", 9), c=bus("C", "C", 9),
           sri=sri, srca=srca, po=bus("PO", pw + "_po", 9), sroa=bus("SROA", pw + "_sroa", 9),
           srob=bus("SROB", pw + "_srob", 9), **clk, **params)
    s += mult9(mn, place("MULT9", h, col, k), "B_SHIFT", ["INPUTC"] if "INPUTC" in regs else [], pw + "_po", "PB",
               "C", "w_" + mult_sria + "_sroa" if mult_sria else None, "w_" + mult_srib + "_srob" if mult_srib else None,
               "1'b0", "1'b0", mw + "_p", mw + "_sroa", mw + "_srob")
    return s, mw + "_p"


def p9_design(names):
    assert len(names) == len(BLOCKS)
    s = ("module top(input [8:0] PA, PB, C, input SOURCEA, OPPRE, SIGNEDA, SIGNEDB, input CLK, CE, RST,\n"
         "           output [{}:0] Q);\n").format(len(names) - 1)
    outs = {}
    for h in "lh":
        units = [(i, k) for i in range(len(BLOCKS)) for k in (0, 1, 4, 5)]
        name = lambda u, kind: "{}{}{}_{}".format(kind, u[1], h, names[u[0]])
        for j, u in enumerate(units):
            i, k = u
            sria = name((i, k - 1), "p") if k in (1, 5) else None
            srib = name(units[j + 1], "p") if j + 1 < len(units) else None
            mult_srib = name(units[j - 1], "m") if j > 0 else None
            mult_sria = name((i, k - 1), "m") if k in (1, 5) else None
            v, o = p9_unit(names[i], k, h, BLOCKS[i] + k, sria, srib, mult_srib, mult_sria)
            s += v
            outs.setdefault(i, []).append(o)
    for i in outs:
        s += "    assign Q[{}] = ^{{{}}};\n".format(i, ", ".join(outs[i]))
    return s + "endmodule\n"


DESIGNS = {}
DESIGNS.update({k: (m9_design, v) for k, v in M_DESIGNS.items()})
DESIGNS.update({k: (a24_design, v) for k, v in A_DESIGNS.items()})
DESIGNS.update({k: (p9_design, v) for k, v in P_DESIGNS.items()})

if __name__ == "__main__":
    f, v = DESIGNS[sys.argv[1]]
    print(f(v), end="")
