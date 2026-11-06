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
   ${comment} comp PRADD
   ${comment} {
   ${comment}    logical {
   ${comment}       cellmodel-name PRADD18;
   ${comment}       program "MODE:PRADD18A "
   ${comment}               "PRADD18A:::${settings}:${pins}";
   ${comment}    }
   ${comment}    site ${loc};
   ${comment} }
   comp MULT
   {
      logical {
         cellmodel-name MULT18;
         program "MODE:MULT18X18D "
                 "MULT18X18D:::${mult_settings}:CLK0=#SIG,CLK1=#SIG,CLK2=#SIG,CLK3=#SIG,CE0=#INV,CE1=#INV,CE2=#INV,CE3=#INV,RST0=#INV,RST1=#INV,RST2=#INV,RST3=#INV";
      }
      site ${mult_loc};
   }
}
