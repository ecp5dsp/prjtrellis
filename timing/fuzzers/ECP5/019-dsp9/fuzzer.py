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
CELLS = {"m": ("MULT9X9D", gen.M_STORED), "a": ("ALU24B", gen.A_STORED), "p": ("PRADD9A", gen.P_STORED)}


def rewrite_pin(pin):
    if type(pin) is list:
        return [pin[0], rewrite_pin(pin[1])]
    if pin == "OP7":
        return "OPADDNSUB"
    m = re.match(r'(A|B|C|P|SRIA|SRIB|SROA|SROB|PA|PB|PO|MA|MB|CIN|CFB|R|CO)\d+$', pin)
    return m.group(1) if m else pin


def cell_variant(celltype, design):
    m = re.match(r'([mpa])(\d?)([lh])_(.*)$', celltype)
    if not m:
        return None
    kind, k, _, v = m.groups()
    fam = design.split("_")[0]
    if fam == "m9" and kind == "m":
        return "MULT9X9D", v.split("__")[1]
    if fam == "a24" and kind == "a":
        f, regs = v.split("_", 1)
        return None if regs == "lead" else ("ALU24B", regs)
    if fam == "p9" and kind == "p":
        return "PRADD9A", v.split("__")[1]
    return None


def designs():
    os.makedirs("work", exist_ok=True)
    files = []
    for d, (f, names) in gen.DESIGNS.items():
        fn = path.join("work", "{}.v".format(d))
        with open(fn, "w") as of:
            of.write(f(names))
        files.append(fn)
    return files


def entry_key(e):
    return tuple((k, cell_timings.tupleise(e[k])) for k in sorted(e) if k not in ("rising", "falling", "setup",
                                                                                  "hold", "width"))


def add_sdf(db, sdffile, design):
    for cell in parse_sdf.parse_sdf_file(sdffile).cells.values():
        cv = cell_variant(cell.type, design)
        if cv is None:
            continue
        ctype, regs = cv
        if regs not in dict((c, s) for c, s in CELLS.values())[ctype]:
            continue
        left_pre = ctype == "PRADD9A" and cell.type[1] in "04"
        entries = db.setdefault("{}:REGS={}".format(ctype, regs), {})
        for e in cell.entries:
            if type(e) is parse_sdf.IOPath:
                d = dict(type="IOPath", from_pin=rewrite_pin(e.from_pin), to_pin=rewrite_pin(e.to_pin),
                         rising=cell_timings.delay_tuple(e.rising), falling=cell_timings.delay_tuple(e.falling))
                if left_pre and (d["from_pin"], d["to_pin"]) == ("SRIB", "SROB"):
                    assert max(d["rising"] + d["falling"]) == 0, "{}: SRIB -> SROB {}".format(cell.type, d)
                    continue
            elif type(e) is parse_sdf.SetupHoldCheck:
                d = dict(type="SetupHold", pin=rewrite_pin(e.pin), clock=rewrite_pin(e.clock),
                         setup=cell_timings.delay_tuple(e.setup), hold=cell_timings.delay_tuple(e.hold))
            elif type(e) is parse_sdf.WidthCheck:
                d = dict(type="Width", clock=rewrite_pin(e.clock), width=cell_timings.delay_tuple(e.width))
            else:
                assert False
            key = entry_key(d)
            if key in entries:
                assert entries[key] == d, "{} ({}): {} differs between cells or designs: {} {}".format(
                    cell.type, design, key, entries[key], d)
            entries[key] = d


ALU24_ALU54_PIN = {"CIN": "CIN", "OPADDNSUB": "OP7", "SIGNEDIA": "SIGNEDIA", "SIGNEDIB": "SIGNEDIB"}


def fix_alu24_holds(cells, db):
    alu54 = {}
    for dtype, dat in db["ALU54B:REGS=OUTPUT"]:
        e = dict(dat)
        if e["type"] == "SetupHold":
            alu54[e["pin"]] = e
    for key, e in cells["ALU24B:REGS=OUTPUT"].items():
        if e["type"] != "SetupHold" or e["pin"] not in ALU24_ALU54_PIN:
            continue
        ref = alu54[ALU24_ALU54_PIN[e["pin"]]]
        assert tuple(ref["setup"]) == tuple(e["setup"]) and tuple(ref["hold"]) == (0, 0, 0), (e, ref)
        e["hold"] = tuple(ref["hold"])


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
    stored = sorted("{}:REGS={}".format(c, v) for c, vs in CELLS.values() for v in vs)
    for grade in GRADES:
        cells = {}
        for d in gen.DESIGNS:
            f = path.join("work", "{}_{}".format(d, grade), "design.sdf")
            assert path.exists(f), "missing SDF " + f
            add_sdf(cells, f, d)
        assert sorted(cells.keys()) == stored, sorted(cells.keys())
        dbfile = timing_dbs.cells_db_path(FAMILY, grade)
        db = cell_timings.load_database(dbfile)
        fix_alu24_holds(cells, db)
        for celltype in list(db.keys()):
            if celltype.split(":")[0] in ("MULT9X9D", "ALU24B", "PRADD9A"):
                del db[celltype]
        for celltype, entries in cells.items():
            db[celltype] = set(cell_timings.tupleise(d) for d in entries.values())
        cell_timings.save_database(dbfile, db)


def main(argv):
    if "--no-build" not in argv:
        build()
    update_db()


if __name__ == "__main__":
    main(sys.argv[1:])
