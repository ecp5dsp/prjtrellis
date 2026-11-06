dsp_tiles = [
    "MIB_R13C{}:{}DSP{}".format(4 + i, m, i) for i in range(9) for m in ["MIB_", "MIB2_"]
]

CTL = "CLK0=#SIG,CLK1=#SIG,CLK2=#SIG,CLK3=#SIG,CE0=#INV,CE1=#INV,CE2=#INV,CE3=#INV,RST0=#INV,RST1=#INV,RST2=#INV,RST3=#INV"

CELLMODEL = {"MULT9X9D": "MULT9", "MULT18X18D": "MULT18", "ALU24B": "ALU24", "ALU54B": "ALU54", "PRADD9A": "PRADD9",
             "PRADD18A": "PRADD18"}


def fmt(settings):
    return ",".join("{}={}".format(k, v) for k, v in settings.items())


def comp(name, mode, site, settings=None, pins=""):
    pins = ",".join(p for p in (CTL, pins) if p)
    return """   comp {name}
   {{
      logical {{
         cellmodel-name {cm};
         program "MODE:{mode} "
                 "{mode}:::{settings}:{pins}";
      }}
      site {site};
   }}""".format(name=name, cm=CELLMODEL[mode], mode=mode, settings=fmt(settings or {}), pins=pins, site=site)


def substs(comps):
    return dict(comps="\n".join(comp("C{}".format(i), *c) for i, c in enumerate(comps)))
