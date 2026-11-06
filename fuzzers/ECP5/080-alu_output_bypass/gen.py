def bits(port, sig, n, port_off=0):
    return ", ".join(f".{port}{i + port_off}({sig}[{i}])" for i in range(n))

def mult(name, loc, a, b):
    return f"""  (* LOC="{loc}" *)
  MULT18X18D #(.REG_INPUTA_CLK("CLK0"), .REG_INPUTB_CLK("CLK0"), .REG_PIPELINE_CLK("NONE"), .REG_OUTPUT_CLK("NONE"),
               .GSR("DISABLED"), .RESETMODE("SYNC")) {name} (
    {bits("A", a, 18)}, {bits("B", b, 18)},
    .SIGNEDA(1'b0), .SIGNEDB(1'b0), .SOURCEA(1'b0), .SOURCEB(1'b0),
    .CLK0(clk), .CE0(1'b1), .RST0(1'b0),
    {bits("P", name + "_p", 36)}, {bits("ROA", name + "_roa", 18)}, {bits("ROB", name + "_rob", 18)},
    .SIGNEDP({name}_sp));
  wire [35:0] {name}_p; wire [17:0] {name}_roa, {name}_rob; wire {name}_sp;
"""

def alu(name, loc, m0, m1, op, params, extra):
    return f"""  (* LOC="{loc}" *)
  ALU54B #({params}, .GSR("DISABLED"), .RESETMODE("SYNC")) {name} (
    {bits("A", m0 + "_roa", 18)}, {bits("A", m0 + "_rob", 18, 18)},
    {bits("B", m1 + "_roa", 18)}, {bits("B", m1 + "_rob", 18, 18)},
    {bits("MA", m0 + "_p", 36)}, {bits("MB", m1 + "_p", 36)},
    {bits("OP", op, 11)},
    .SIGNEDIA({m0}_sp), .SIGNEDIB({m1}_sp),
    .CLK0(clk), .CE0(1'b1), .RST0(1'b0),
{extra}  );
"""

TARGET = '.REG_OUTPUT0_CLK("${o0clk}"), .REG_OUTPUT1_CLK("${o1clk}"), .REG_FLAG_CLK("${flagclk}")'
FIXED = '.REG_OUTPUT0_CLK("CLK0"), .REG_OUTPUT1_CLK("CLK0"), .REG_FLAG_CLK("CLK0")'
OUTS = "    " + bits("R", "r", 54) + ",\n    .EQZ(f[0]), .EQZM(f[1]), .EQOM(f[2]), .EQPAT(f[3]), .EQPATB(f[4]), .OVER(f[5]), .UNDER(f[6])\n"

def design(half):
    b = 4
    s = ["module top(input clk, input [17:0] aa, input [17:0] ab, input [10:0] op, output [53:0] r, output [6:0] f);\n",
         "  wire [17:0] z = 18'd0;\n"]
    s.append(mult("m0", f"MULT18_R13C{b}", "aa", "ab"))
    s.append(mult("m1", f"MULT18_R13C{b + 1}", "z", "z"))
    if half == "left":
        s.append(alu("alu", f"ALU54_R13C{b + 3}", "m0", "m1", "op", TARGET, OUTS))
    else:
        s.append(alu("alu_l", f"ALU54_R13C{b + 3}", "m0", "m1", "op", FIXED,
                     "    " + bits("R", "co", 54) + ", .SIGNEDR(sr)\n"))
        s.append("  wire [53:0] co; wire sr;\n")
        s.append(mult("m4", f"MULT18_R13C{b + 4}", "aa", "ab"))
        s.append(mult("m5", f"MULT18_R13C{b + 5}", "z", "z"))
        s.append(alu("alu", f"ALU54_R13C{b + 7}", "m4", "m5", "op", TARGET,
                     "    " + bits("CIN", "co", 54) + ", .SIGNEDCIN(sr),\n" + OUTS))
    s.append("endmodule\n")
    return "".join(s)

for half in ("left", "right"):
    open(f"alu_{half}.v", "w").write(design(half))
