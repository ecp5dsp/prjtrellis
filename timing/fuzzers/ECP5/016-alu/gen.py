import sys

OP0 = ["OPCODEOP0_0", "OPCODEOP1_0", "OPCODEIN_0"]
OP1 = ["OPCODEOP0_1", "OPCODEOP1_1", "OPCODEIN_1"]
C = ["INPUTC0", "INPUTC1"]
OUT = ["OUTPUT0", "OUTPUT1"]
FLAG = ["FLAG"]

VARIANTS = {
    "NONE": [],
    "OUTPUT": OUT,
    "FLAG": FLAG,
    "OUTPUT_FLAG": OUT + FLAG,
    "INPUTC": C,
    "OPIN": OP0,
    "OPPIPE": OP1,
    "OPIN_OPPIPE": OP0 + OP1,
    "INPUTC_OPIN": C + OP0,
    "INPUTC_OUTPUT_FLAG": C + OUT + FLAG,
    "OPIN_OUTPUT_FLAG": OP0 + OUT + FLAG,
    "ALL": C + OP0 + OP1 + OUT + FLAG,
    "OUTPUT0": ["OUTPUT0"],
    "INPUTC0": ["INPUTC0"],
    "OPCODEIN_0": ["OPCODEIN_0"],
}

BLOCKS = (4, 13, 22, 33, 42, 51, 60)
HALVES = [(13, c + o, c + o + 3, o) for c in BLOCKS for o in (0, 4)]
PER_DESIGN = (len(HALVES) - 1) // 2

FLAGS = ["EQZ", "EQZM", "EQOM", "EQPAT", "EQPATB", "OVER", "UNDER", "OVERUNDER"]


def bus(pin, sig, n, offset=0):
    return ", ".join(".{}{}({}[{}])".format(pin, i, sig, i + offset) for i in range(n))


def place(row, col, bel):
    return '(* LOC="{}_R{}C{}", BEL="X{}/Y{}/{}" *)'.format(bel.split("_")[0], row, col, col, row, bel)


def mult(name, loc, a, b, w, k, mregs=()):
    clk = {r: "CLK0" if r in mregs else "NONE" for r in ("INPUTA", "INPUTB", "PIPELINE", "OUTPUT")}
    return """    {loc} MULT18X18D #(.REG_INPUTA_CLK("{INPUTA}"), .REG_INPUTB_CLK("{INPUTB}"),
        .REG_PIPELINE_CLK("{PIPELINE}"), .REG_OUTPUT_CLK("{OUTPUT}"), .GSR("DISABLED"), .RESETMODE("SYNC")) {name} (
        {a}, {b}, .SIGNEDA(SIGNEDA), .SIGNEDB(SIGNEDB),
        {ctrl}{p}, {roa}, {rob}, .SIGNEDP({w}_sp{k}));
""".format(name=name, loc=loc, ctrl=".CLK0(CLK), .CE0(CE), .RST0(RST), " if mregs else "", **clk, a=bus("A", a, 18), b=bus("B", b, 18), p=bus("P", "{}_p{}".format(w, k), 36),
           roa=bus("ROA", "{}_roa{}".format(w, k), 18), rob=bus("ROB", "{}_rob{}".format(w, k), 18), w=w, k=k)


def variant(i, name, regs, flavour, half, prev, mregs=()):
    assert flavour in ("r", "co")
    name = flavour + "_" + name
    w = "v_" + name
    cfb = flavour == "co" and not any(r in regs for r in C)
    row, mcol, acol, z = half
    params = ['.REG_{}_CLK("{}")'.format(r, "CLK0" if r in regs else "NONE") for r in C + OP0 + OP1 + OUT + FLAG]
    params += ['.REG_INPUTCFB_CLK("{}")'.format("CLK0" if cfb else "NONE"), '.GSR("DISABLED")',
               '.RESETMODE("SYNC")', '.LEGACY("DISABLED")', '.MASK01("0x00000000FFFFFF")']
    s = "    wire [35:0] {w}_p0, {w}_p1; wire [17:0] {w}_roa0, {w}_rob0, {w}_roa1, {w}_rob1;\n".format(w=w)
    s += "    wire {w}_sp0, {w}_sp1, {w}_sr; wire [53:0] {w}_r, {w}_co; wire [7:0] {w}_f;\n".format(w=w)
    s += mult("m0_" + name, place(row, mcol, "MULT18_{}".format(z)), "A", "B", w, 0, mregs)
    s += mult("m1_" + name, place(row, mcol + 1, "MULT18_{}".format(z + 1)), "B", "A", w, 1, mregs)
    s += "    {} ALU54B #({}) alu_{} (\n".format(place(row, acol, "ALU54_{}".format(z + 3)), ", ".join(params), name)
    s += "        " + ", ".join(".A{}({}_{}[{}])".format(j, w, "roa0" if j < 18 else "rob0", j % 18) for j in range(36)) + ",\n"
    s += "        " + ", ".join(".B{}({}_{}[{}])".format(j, w, "roa1" if j < 18 else "rob1", j % 18) for j in range(36)) + ",\n"
    s += "        " + bus("MA", w + "_p0", 36) + ",\n"
    s += "        " + bus("MB", w + "_p1", 36) + ",\n"
    s += "        " + bus("C", "C", 54) + ",\n"
    if cfb:
        s += "        " + bus("CFB", w + "_r", 54) + ",\n"
    if prev is not None:
        s += "        " + bus("CIN", prev + "_r", 54) + ", .SIGNEDCIN({}_sr),\n".format(prev)
    s += "        " + bus("OP", "OP", 11) + ",\n"
    s += "        .SIGNEDIA({w}_sp0), .SIGNEDIB({w}_sp1), .CLK0(CLK), .CE0(CE), .RST0(RST),\n".format(w=w)
    s += "        " + bus("R", w + "_r", 54) + ", .SIGNEDR({}_sr),\n".format(w)
    if flavour == "co":
        s += "        " + bus("CO", w + "_co", 54) + ",\n"
    s += "        " + ", ".join(".{}({}_f[{}])".format(f, w, j) for j, f in enumerate(FLAGS)) + ");\n"
    s += "    assign Q[{i}] = ^{{{w}_{o}, {w}_f}};\n".format(i=i, w=w, o="co" if flavour == "co" else "r")
    return s, w


def design(names, flavours=("r", "co")):
    assert len(names) <= PER_DESIGN * 2 // len(flavours)
    cells = [("lead", flavours[0])] + [(n, f) for n in names for f in flavours]
    s = "module top(input [17:0] A, B, input [53:0] C, input [10:0] OP, input SIGNEDA, SIGNEDB,\n"
    s += "           input CLK, CE, RST, output [{}:0] Q);\n".format(len(cells) - 1)
    prev = None
    for i, (n, f) in enumerate(cells):
        v, prev = variant(i, n, VARIANTS.get(n, []), f, HALVES[i], prev)
        s += v
    s += "endmodule\n"
    return s


if __name__ == "__main__":
    print(design(sys.argv[1:]), end="")
