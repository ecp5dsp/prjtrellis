import glob
import os
import re
import sys
from os import path

import cell_fuzzers
import cell_timings
import fuzzloops
import parse_sdf
import timing_dbs

import gen

DENSITY = "25"
FAMILY = "ECP5"
GRADES = ["6", "7", "8", "8_5G"]
STORED = ["NONE", "OUTPUT", "FLAG", "INPUTC", "OPIN", "OPPIPE"]


def rewrite_pin(pin):
    if type(pin) is list:
        return [pin[0], rewrite_pin(pin[1])]
    m = re.match(r'(A|B|MA|MB|C|CIN|CFB|R|CO)\d+$', pin)
    return m.group(1) if m else pin


def designs():
    names = list(gen.VARIANTS.keys())
    os.makedirs("work", exist_ok=True)
    files = []
    for k in range(0, len(names), gen.PER_DESIGN):
        f = path.join("work", "alu_{}.v".format(k // gen.PER_DESIGN))
        with open(f, "w") as of:
            of.write(gen.design(names[k:k + gen.PER_DESIGN]))
        files.append(f)
    return files


def entry_key(e):
    return tuple((k, cell_timings.tupleise(e[k])) for k in sorted(e) if k not in ("rising", "falling", "setup",
                                                                                  "hold", "width"))


def add_sdf(db, sdffile):
    sdf = parse_sdf.parse_sdf_file(sdffile)
    for cell in sdf.cells.values():
        m = re.match(r'alu_(r|co)_(.*)$', cell.type)
        if not m or m.group(2) == "lead":
            continue
        flavour, variant = m.groups()
        if variant not in STORED:
            continue
        celltype = "ALU54B:REGS={}".format(variant)
        entries = db.setdefault(celltype, {})
        for e in cell.entries:
            if type(e) is parse_sdf.IOPath:
                d = dict(type="IOPath", from_pin=rewrite_pin(e.from_pin), to_pin=rewrite_pin(e.to_pin),
                         rising=cell_timings.delay_tuple(e.rising), falling=cell_timings.delay_tuple(e.falling))
            elif type(e) is parse_sdf.SetupHoldCheck:
                pin = rewrite_pin(e.pin)
                if flavour == "co" and re.match(r'(CE|RST)\d$', pin):
                    continue
                d = dict(type="SetupHold", pin=pin, clock=rewrite_pin(e.clock),
                         setup=cell_timings.delay_tuple(e.setup), hold=cell_timings.delay_tuple(e.hold))
            elif type(e) is parse_sdf.WidthCheck:
                d = dict(type="Width", clock=rewrite_pin(e.clock), width=cell_timings.delay_tuple(e.width))
            else:
                assert False
            key = entry_key(d)
            if key in entries:
                assert entries[key] == d, "{}: {} differs between bits or flavours: {} {}".format(
                    celltype, key, entries[key], d)
            entries[key] = d


def build():
    jobs = []
    for f in designs():
        jobs += cell_fuzzers.timing_configs(path.basename(f).replace(".v", ""), f, DENSITY, FAMILY)

    def per_job(job):
        grade, cfg = job
        cfg.setup(skip_specimen=True)
        cfg.build_design(cfg.ncl, {}, backanno=True, substitute=False)

    fuzzloops.parallel_foreach(jobs, per_job)


def update_db():
    for grade in GRADES:
        alu = {}
        files = sorted(glob.glob(path.join("work", "alu_*_{}".format(grade), "design.sdf")))
        assert len(files) == len(designs()), "missing SDFs for speed {}".format(grade)
        for f in files:
            add_sdf(alu, f)
        assert sorted(alu.keys()) == sorted("ALU54B:REGS=" + v for v in STORED)
        dbfile = timing_dbs.cells_db_path(FAMILY, grade)
        db = cell_timings.load_database(dbfile)
        for celltype in list(db.keys()):
            if celltype.startswith("ALU54B:"):
                del db[celltype]
        for celltype, entries in alu.items():
            db[celltype] = set(cell_timings.tupleise(d) for d in entries.values())
        cell_timings.save_database(dbfile, db)


def main(argv):
    if "--no-build" not in argv:
        build()
    update_db()


if __name__ == "__main__":
    main(sys.argv[1:])
