import importlib.util
import os
import sys

_spec = importlib.util.spec_from_file_location(
    "alu_gen", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "016-alu", "gen.py"))
alu_gen = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(alu_gen)

IN = ["INPUTA", "INPUTB"]
PIPE = ["PIPELINE"]
OUT = ["OUTPUT"]

CHAIN = {
    "NONE": [],
    "INPUTA": ["INPUTA"],
    "INPUTB": ["INPUTB"],
    "INPUT": IN,
    "PIPELINE": PIPE,
    "INPUT_PIPELINE": IN + PIPE,
    "INPUTA_PIPELINE": ["INPUTA"] + PIPE,
}
STANDALONE = {
    "NONE": [],
    "INPUT": IN,
    "PIPELINE": PIPE,
    "OUTPUT": OUT,
    "INPUT_PIPELINE": IN + PIPE,
    "INPUT_OUTPUT": IN + OUT,
    "PIPELINE_OUTPUT": PIPE + OUT,
    "ALL": IN + PIPE + OUT,
    "INPUTA_OUTPUT": ["INPUTA"] + OUT,
}
VARIANTS = dict(CHAIN, **STANDALONE)

HEADER = """module top(input [17:0] A, B, input [53:0] C, input [10:0] OP, input SIGNEDA, SIGNEDB,
           input CLK, CE, RST, output [{}:0] Q);
"""


def chain_design():
    names = list(CHAIN)
    assert len(names) < len(alu_gen.HALVES)
    s = HEADER.format(len(names))
    prev = None
    for i, n in enumerate(["lead"] + names):
        v, prev = alu_gen.variant(i, n, [], "r", alu_gen.HALVES[i], prev, CHAIN.get(n, []))
        s += v
    return s + "endmodule\n"


def standalone_design():
    names = list(STANDALONE)
    sites = [(13, c + o, o) for c in alu_gen.BLOCKS for o in (0, 1, 4, 5)]
    s = HEADER.format(len(names) - 1)
    for i, n in enumerate(names):
        row, col, z = sites[i]
        w = "s_" + n
        s += "    wire [35:0] {w}_p0; wire [17:0] {w}_roa0, {w}_rob0; wire {w}_sp0;\n".format(w=w)
        s += alu_gen.mult("ms_" + n, alu_gen.place(row, col, "MULT18_{}".format(z)), "A", "B", w, 0, STANDALONE[n])
        s += "    assign Q[{}] = ^{{{}_p0}};\n".format(i, w)
    return s + "endmodule\n"


MODES = {"BS": "B_SHIFT", "CS": "C_SHIFT", "BC": "B_C_DYNAMIC"}
INC = ["INPUTA", "INPUTB", "INPUTC"]
SHIFT_REGS = {
    "NONE": [],
    "INPUT": INC,
    "PIPELINE": PIPE,
    "OUTPUT": OUT,
    "ALL": INC + PIPE + OUT,
    "INPUTA_PIPELINE": ["INPUTA"] + PIPE,
    "INPUTC_OUTPUT": ["INPUTC"] + OUT,
}
SHIFT_DESIGNS = {
    "shift_0": ["BS__NONE", "BS__INPUT", "BS__PIPELINE", "BS__OUTPUT", "CS__NONE", "CS__INPUT", "CS__PIPELINE"],
    "shift_1": ["CS__OUTPUT", "BS__ALL", "CS__ALL", "BS__INPUTA_PIPELINE", "CS__INPUTC_OUTPUT"],
}
for _r in ("NONE", "INPUT", "PIPELINE", "OUTPUT", "ALL"):
    SHIFT_DESIGNS["bc_" + _r.lower()] = ["BC__" + _r]


def shift_variant(name):
    mode, regs = name.split("__")
    return MODES[mode], SHIFT_REGS[regs]


def shift_mult(name, loc, mode, regs, sria, srib):
    clk = {r: "CLK0" if r in regs else "NONE" for r in ("INPUTA", "INPUTB", "INPUTC", "PIPELINE", "OUTPUT")}
    w = "w_" + name
    s = "    wire [35:0] {w}_p; wire [17:0] {w}_sroa, {w}_srob;\n".format(w=w)
    sri = ""
    if sria:
        sri += alu_gen.bus("SRIA", "w_" + sria + "_sroa", 18) + ", "
    if srib:
        sri += alu_gen.bus("SRIB", "w_" + srib + "_srob", 18) + ", "
    s += """    {loc} MULT18X18D #(.REG_INPUTA_CLK("{INPUTA}"), .REG_INPUTB_CLK("{INPUTB}"),
        .REG_INPUTC_CLK("{INPUTC}"), .REG_PIPELINE_CLK("{PIPELINE}"), .REG_OUTPUT_CLK("{OUTPUT}"),
        .SOURCEB_MODE("{mode}"), .GSR("DISABLED"), .RESETMODE("SYNC")) {name} (
        {a}, {b}, {c}, {sri}.SIGNEDA(SIGNEDA), .SIGNEDB(SIGNEDB), .SOURCEA({srca}), .SOURCEB({srcb}),
        .CLK0(CLK), .CE0(CE), .RST0(RST), {p}, {sroa}, {srob});
""".format(loc=loc, mode=mode, name=name, a=alu_gen.bus("A", "A", 18), b=alu_gen.bus("B", "B", 18),
           c=alu_gen.bus("C", "C", 18), sri=sri,
           srca="SOURCEA" if sria else "1'b0", srcb="SOURCEB" if srib or mode == "B_C_DYNAMIC" else "1'b0", p=alu_gen.bus("P", w + "_p", 36),
           sroa=alu_gen.bus("SROA", w + "_sroa", 18), srob=alu_gen.bus("SROB", w + "_srob", 18), **clk)
    return s, w + "_p"


def shift_design(names):
    assert len(names) <= len(alu_gen.BLOCKS)
    assert all(shift_variant(n)[0] != "B_C_DYNAMIC" for n in names) or len(names) == 1
    s = ("module top(input [17:0] A, B, C, input SIGNEDA, SIGNEDB, SOURCEA, SOURCEB, input CLK, CE, RST,\n"
         "           output [{}:0] Q);\n").format(len(names) - 1)
    prev_b = None
    for i, n in enumerate(names):
        mode, regs = shift_variant(n)
        outs = []
        for k in (0, 1, 4, 5) if mode != "B_C_DYNAMIC" else (0,):
            name = "mc{}_{}".format(k, n)
            sria = "mc{}_{}".format(k - 1, n) if k in (1, 5) else None
            v, o = shift_mult(name, alu_gen.place(13, alu_gen.BLOCKS[i] + k, "MULT18_{}".format(k)), mode, regs,
                              sria, prev_b)
            s += v
            outs.append(o)
            prev_b = name
        s += "    assign Q[{}] = ^{{{}}};\n".format(i, ", ".join(outs))
    return s + "endmodule\n"


if __name__ == "__main__":
    if sys.argv[1] in SHIFT_DESIGNS:
        print(shift_design(SHIFT_DESIGNS[sys.argv[1]]), end="")
    else:
        print(chain_design() if sys.argv[1] == "chain" else standalone_design(), end="")
