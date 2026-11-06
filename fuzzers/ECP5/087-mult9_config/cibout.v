module top(input [8:0] A, B, input CLK, output [17:0] P);
    (* LOC="${loc}" *) MULT9X9D #(.REG_INPUTA_CLK("NONE"), .REG_INPUTB_CLK("NONE"), .REG_PIPELINE_CLK("NONE"),
        .REG_OUTPUT_CLK("NONE"), .GSR("DISABLED")) m (.A0(A[0]), .A1(A[1]), .A2(A[2]), .A3(A[3]), .A4(A[4]),
        .A5(A[5]), .A6(A[6]), .A7(A[7]), .A8(A[8]), .B0(B[0]), .B1(B[1]), .B2(B[2]), .B3(B[3]), .B4(B[4]),
        .B5(B[5]), .B6(B[6]), .B7(B[7]), .B8(B[8]), .P0(P[0]), .P1(P[1]), .P2(P[2]), .P3(P[3]), .P4(P[4]),
        .P5(P[5]), .P6(P[6]), .P7(P[7]), .P8(P[8]), .P9(P[9]), .P10(P[10]), .P11(P[11]), .P12(P[12]),
        .P13(P[13]), .P14(P[14]), .P15(P[15]), .P16(P[16]), .P17(P[17]), .SIGNEDA(1'b0), .SIGNEDB(1'b0),
        .SOURCEA(1'b0), .SOURCEB(1'b0), .CLK0(CLK));
endmodule
