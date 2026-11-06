::FROM-WRITER;
design top
{
   device
   {
      architecture sa5p00;
      device LFE5U-25F;
      package CABGA381;
      performance "8";
   }
   comp ALU
   {
      logical {
         cellmodel-name ALU54;
         program "MODE:ALU54B "
                 "ALU54B:::${alu_settings}:CLK0=#SIG,CLK1=#SIG,CLK2=#SIG,CLK3=#SIG,CE0=#INV,CE1=#INV,CE2=#INV,CE3=#INV,RST0=#INV,RST1=#INV,RST2=#INV,RST3=#INV";
      }
      site ${alu_loc};
   }
   comp MULT0
   {
      logical {
         cellmodel-name MULT18;
         program "MODE:MULT18X18D "
                 "MULT18X18D:::${m0_settings}:CLK0=#SIG,CLK1=#SIG,CLK2=#SIG,CLK3=#SIG,CE0=#INV,CE1=#INV,CE2=#INV,CE3=#INV,RST0=#INV,RST1=#INV,RST2=#INV,RST3=#INV";
      }
      site ${m0_loc};
   }
   comp MULT1
   {
      logical {
         cellmodel-name MULT18;
         program "MODE:MULT18X18D "
                 "MULT18X18D:::${m1_settings}:CLK0=#SIG,CLK1=#SIG,CLK2=#SIG,CLK3=#SIG,CE0=#INV,CE1=#INV,CE2=#INV,CE3=#INV,RST0=#INV,RST1=#INV,RST2=#INV,RST3=#INV";
      }
      site ${m1_loc};
   }
}
