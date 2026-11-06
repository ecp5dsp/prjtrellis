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
   ${comment} comp MULT
   ${comment} {
   ${comment}    logical {
   ${comment}       cellmodel-name ALU54;
   ${comment}       program "MODE:${mode} "
   ${comment}               "${mode}:::${settings}";
   ${comment}    }
   ${comment}    site ${loc};
   ${comment} }

   comp MULT0
   {
      logical {
         cellmodel-name MULT18;
         program "MODE:MULT18X18D ";
      }
      site ${mult0_loc};
   }
   comp MULT1
   {
      logical {
         cellmodel-name MULT18;
         program "MODE:MULT18X18D ";
      }
      site ${mult1_loc};
   }
}
