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
         "ALU54B:::REG_OUTPUT0_CLK=CLK0,REG_OUTPUT1_CLK=CLK0,REG_FLAG_CLK=CLK0,\"
         "LEGACY=ENABLED,GSR=DISABLED,RESETMODE=ASYNC";
      }
      site ALU54_R13C11;
   }

   comp MULT0
   {
      logical {
         cellmodel-name MULT18;
         program "MODE:MULT18X18D "
         "MULT18X18D:::REG_INPUTA_CLK=NONE,REG_INPUTB_CLK=NONE,REG_INPUTC_CLK=NONE,\"
         "REG_PIPELINE_CLK=NONE,REG_OUTPUT_CLK=CLK0,MULT_BYPASS=DISABLED,\"
         "GSR=DISABLED,RESETMODE=ASYNC";
      }
      site MULT18_R13C8;
   }

   comp MULT1
   {
      logical {
         cellmodel-name MULT18;
         program "MODE:MULT18X18D "
         "MULT18X18D:::REG_INPUTA_CLK=NONE,REG_INPUTB_CLK=NONE,REG_INPUTC_CLK=NONE,\"
         "REG_PIPELINE_CLK=NONE,REG_OUTPUT_CLK=CLK0,MULT_BYPASS=ENABLED,\"
         "GSR=DISABLED,RESETMODE=ASYNC";
      }
      site MULT18_R13C9;
   }

   comp SLICE_0
      [,,,,A0,B0,D0,C0,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,]
   {
      logical
      {
         cellmodel-name SLICE;
         program "MODE:LOGIC "
                 "K0::H0=0 "
                 "F0:F ";
         primitive K0 i3_4_lut;
      }
      site R2C2A;
   }

    signal q_c
   {
      signal-pins
         (SLICE_0, F0),
         (SLICE_0, B0);
      ${route}
   }
}
