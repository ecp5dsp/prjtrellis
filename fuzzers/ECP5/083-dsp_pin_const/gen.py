def bits(port, sig, n, port_off=0):
    return ", ".join(f".{port}{i + port_off}({sig}[{i}])" for i in range(n))

def mult(name, loc, a, b):
    return f"""  (* LOC="{loc}" *)
  MULT18X18D #(.REG_INPUTA_CLK("CLK0"), .REG_INPUTB_CLK("CLK0"), .REG_PIPELINE_CLK("NONE"), .REG_OUTPUT_CLK("NONE"),
               .GSR("DISABLED"), .RESETMODE("SYNC")) {name} (
    {bits("A", a, 18)}, {bits("B", b, 18)},
    .SIGNEDA(sa), .SIGNEDB(sb), .SOURCEA(1'b0), .SOURCEB(1'b0),
    .CLK0(clk), .CE0(1'b1), .RST0(1'b0),
    {bits("P", name + "_p", 36)}, {bits("ROA", name + "_roa", 18)}, {bits("ROB", name + "_rob", 18)},
    .SIGNEDP({name}_sp));
  wire [35:0] {name}_p; wire [17:0] {name}_roa, {name}_rob; wire {name}_sp;
"""

def alu(name, loc, m0, m1, extra):
    return f"""  (* LOC="{loc}" *)
  ALU54B #(.REG_OUTPUT0_CLK("CLK0"), .REG_OUTPUT1_CLK("CLK0"), .REG_FLAG_CLK("NONE"), .GSR("DISABLED"), .RESETMODE("SYNC")) {name} (
    {bits("A", m0 + "_roa", 18)}, {bits("A", m0 + "_rob", 18, 18)},
    {bits("B", m1 + "_roa", 18)}, {bits("B", m1 + "_rob", 18, 18)},
    {bits("MA", m0 + "_p", 36)}, {bits("MB", m1 + "_p", 36)},
    {bits("OP", "op", 11)},
    .SIGNEDIA({m0}_sp), .SIGNEDIB({m1}_sp),
    .CLK0(clk), .CE0(1'b1), .RST0(1'b0),
{extra}  );
"""

def cascade_in(src, scin):
    return "    " + bits("CIN", src, 54) + f", .SIGNEDCIN({scin}),\n"

def cascade_out(dst, sr):
    return "    " + bits("R", dst, 54) + f", .SIGNEDR({sr})\n"

def block(b, alus):
    s = []
    for i, (name, extra) in enumerate(alus):
        o = 4 * i
        s.append(mult(f"{name}_m0", f"MULT18_R13C{b + o}", "aa", "ab"))
        s.append(mult(f"{name}_m1", f"MULT18_R13C{b + o + 1}", "aa", "ab"))
        s.append(alu(name, f"ALU54_R13C{b + o + 3}", f"{name}_m0", f"{name}_m1", extra) if extra is not None
                 else "${target}")
    return "".join(s)


def target(half, cascaded):
    b, o, src = (4, 4, ("c0", "s0")) if half == "right" else (13, 0, ("c1", "s1"))
    if not cascaded:
        return ""
    return alu("alu", f"ALU54_R13C{b + o + 3}", "alu_m0", "alu_m1", cascade_in(*src) + cascade_out("r", ""))


def design(half):
    s = ["module top(input clk, input sa, input sb, input [17:0] aa, input [17:0] ab, input [10:0] op, output [53:0] r);\n",
         "  wire [53:0] c0, c1; wire s0, s1;\n"]
    if half == "right":
        s.append(block(4, [("alu_l", cascade_out("c0", "s0")), ("alu", None)]))
    else:
        s.append(block(4, [("alu_a", cascade_out("c0", "s0")),
                           ("alu_b", cascade_in("c0", "s0") + cascade_out("c1", "s1"))]))
        s.append(block(13, [("alu", None)]))
    s.append("endmodule\n")
    return "".join(s)


if __name__ == "__main__":
    for half in ("left", "right"):
        open(f"signedcin_{half}.v", "w").write(design(half))
