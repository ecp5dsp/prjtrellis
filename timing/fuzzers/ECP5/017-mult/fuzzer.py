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
DESIGNS = ["chain", "standalone"] + list(gen.SHIFT_DESIGNS)
STORED = ["NONE", "INPUT", "PIPELINE", "OUTPUT"]


def rewrite_pin(pin):
    if type(pin) is list:
        return [pin[0], rewrite_pin(pin[1])]
    m = re.match(r'(A|B|C|P|ROA|ROB|ROC|SRIA|SRIB|SROA|SROB)\d+$', pin)
    return m.group(1) if m else pin


def cell_variant(celltype):
    m = re.match(r'(m0_r|m1_r|ms)_(.*)$', celltype)
    if m:
        return None if m.group(2) == "lead" else m.groups()
    m = re.match(r'(mc\d_[A-Z]+)__(.*)$', celltype)
    return m.groups() if m else None


def cell_regs(celltype):
    kind, v = cell_variant(celltype)
    return gen.SHIFT_REGS[v] if kind.startswith("mc") else gen.VARIANTS[v]


def designs():
    os.makedirs("work", exist_ok=True)
    files = []
    for d in DESIGNS:
        f = path.join("work", "mult_{}.v".format(d))
        with open(f, "w") as of:
            if d in gen.SHIFT_DESIGNS:
                of.write(gen.shift_design(gen.SHIFT_DESIGNS[d]))
            else:
                of.write(gen.chain_design() if d == "chain" else gen.standalone_design())
        files.append(f)
    return files


def entry_key(e):
    return tuple((k, cell_timings.tupleise(e[k])) for k in sorted(e) if k not in ("rising", "falling", "setup",
                                                                                  "hold", "width"))


def add_sdf(db, sdffile):
    for cell in parse_sdf.parse_sdf_file(sdffile).cells.values():
        cv = cell_variant(cell.type)
        if cv is None or cv[1] not in STORED:
            continue
        entries = db.setdefault("MULT18X18D:REGS={}".format(cv[1]), {})
        for e in cell.entries:
            if type(e) is parse_sdf.IOPath:
                d = dict(type="IOPath", from_pin=rewrite_pin(e.from_pin), to_pin=rewrite_pin(e.to_pin),
                         rising=cell_timings.delay_tuple(e.rising), falling=cell_timings.delay_tuple(e.falling))
            elif type(e) is parse_sdf.SetupHoldCheck:
                d = dict(type="SetupHold", pin=rewrite_pin(e.pin), clock=rewrite_pin(e.clock),
                         setup=cell_timings.delay_tuple(e.setup), hold=cell_timings.delay_tuple(e.hold))
            elif type(e) is parse_sdf.WidthCheck:
                d = dict(type="Width", clock=rewrite_pin(e.clock), width=cell_timings.delay_tuple(e.width))
            else:
                assert False
            key = entry_key(d)
            if key in entries:
                assert entries[key] == d, "{}: {} differs between bits or designs: {} {}".format(
                    cell.type, key, entries[key], d)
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
        mult = {}
        files = [path.join("work", "mult_{}_{}".format(d, grade), "design.sdf") for d in DESIGNS]
        assert all(path.exists(f) for f in files), "missing SDFs for speed {}".format(grade)
        for f in files:
            add_sdf(mult, f)
        assert sorted(mult.keys()) == sorted("MULT18X18D:REGS=" + v for v in STORED)
        dbfile = timing_dbs.cells_db_path(FAMILY, grade)
        db = cell_timings.load_database(dbfile)
        for celltype in list(db.keys()):
            if celltype.startswith("MULT18X18D:"):
                del db[celltype]
        for celltype, entries in mult.items():
            db[celltype] = set(cell_timings.tupleise(d) for d in entries.values())
        cell_timings.save_database(dbfile, db)


def main(argv):
    if "--no-build" not in argv:
        build()
    update_db()


if __name__ == "__main__":
    main(sys.argv[1:])
