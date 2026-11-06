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
                 "ALU54B:::${alu_settings}:${alu_pins}";
      }
      site ${alu_loc};
   }
   comp MULT0
   {
      logical {
         cellmodel-name MULT18;
         program "MODE:MULT18X18D "
                 "MULT18X18D:::${m0_settings}:${m0_pins}";
      }
      site ${m0_loc};
   }
   comp MULT1
   {
      logical {
         cellmodel-name MULT18;
         program "MODE:MULT18X18D "
                 "MULT18X18D:::${m1_settings}:${m1_pins}";
      }
      site ${m1_loc};
   }
}
