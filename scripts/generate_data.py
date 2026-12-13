"""
Synthetic data generator — Supplier Quality Analytics

Creates two years of fictitious receiving-inspection data for a medical
device manufacturer: suppliers, parts, AQL sampling plans, inspections,
defects, NCRs, SCARs and CAPAs. A small number of data quality problems
are inserted on purpose, and an answer key lists every one of them.

All names, part numbers, lots and people are invented. No real company
data is used.

Usage:
    python scripts/generate_data.py            # default seed 42
    python scripts/generate_data.py --seed 7   # different random data

Outputs:
    data/csv/<table>.csv                 one CSV per table (for Power BI)
    data/seed_data.sql                   INSERT statements for MySQL
    data/answer_key/seeded_issues.csv    every data quality issue inserted

Only the Python standard library is used.
"""

import argparse
import csv
import random
from datetime import date, timedelta
from pathlib import Path

# ---------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------
START_DATE = date(2025, 1, 1)
END_DATE = date(2026, 11, 30)
N_INSPECTIONS = 2500
ROOT = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------------
# Reference data
# ---------------------------------------------------------------------

# Fictitious suppliers. Any resemblance to a real company is coincidental.
# "profile" controls how each supplier behaves in the simulation.
SUPPLIERS = [
    # code,     name,                           country,         category,           profile
    ("SUP-001", "Bluecrest Polymer Labs",       "United States", "Tubing",           "good"),
    ("SUP-002", "Kestrelline Molding Co.",      "United States", "Molded parts",     "good"),
    ("SUP-003", "Arbelo Precision Metals",      "Mexico",        "Machined metal",   "good"),
    ("SUP-004", "Quarrystone Extrusions",       "United States", "Tubing",           "dimensional_drift"),
    ("SUP-005", "Velmora Medical Films",        "Ireland",       "Films and pouches","good"),
    ("SUP-006", "Tidewell Components",          "Costa Rica",    "Molded parts",     "good"),
    ("SUP-007", "Orrin & Hale Springs",         "United States", "Springs and wire", "good"),
    ("SUP-008", "Cindral Adhesive Systems",     "Germany",       "Adhesives",        "good"),
    ("SUP-009", "Pellanor Supply Group",        "China",         "Machined metal",   "documentation"),
    ("SUP-010", "Marrowgate Silicone Works",    "United States", "Silicone parts",   "good"),
    ("SUP-011", "Hollisbrook Packaging",        "Canada",        "Packaging",        "good"),
    ("SUP-012", "Zenthari Micro Components",    "Malaysia",      "Molded parts",     "critical_event"),
    ("SUP-013", "Larkspur Fluid Fittings",      "United States", "Fittings",         "good"),
    ("SUP-014", "Brennick Coatings Inc.",       "United States", "Coatings",         "good"),
    ("SUP-015", "Ostrava Wire Technologies",    "Czech Republic","Springs and wire", "good"),
]

PART_NAMES = {
    "Tubing":            ["Multi-lumen tube", "Single-lumen tube", "Braided shaft", "Tapered tube"],
    "Molded parts":      ["Luer hub", "Strain relief", "Handle housing", "Valve body"],
    "Machined metal":    ["Stainless mandrel", "Hypotube", "Marker band", "Tip electrode"],
    "Films and pouches": ["Sterile pouch", "Header bag", "Barrier film", "Peel lid"],
    "Springs and wire":  ["Compression spring", "Coil wire", "Guide wire core", "Pull wire"],
    "Adhesives":         ["UV-cure adhesive", "Cyanoacrylate", "Epoxy kit", "Primer"],
    "Silicone parts":    ["Silicone gasket", "Balloon blank", "Seal ring", "Septum"],
    "Packaging":         ["Shipper box", "Tray insert", "Label stock", "IFU insert"],
    "Fittings":          ["Stopcock", "Y-connector", "Check valve", "Adapter"],
    "Coatings":          ["Hydrophilic coating", "PTFE liner", "Lubricious coat", "Primer coat"],
}

# Defect catalog approved for this project
DEFECT_TYPES = [
    ("DIM-01", "DIMENSIONAL",   "Outer diameter out of tolerance",               "MAJOR"),
    ("DIM-02", "DIMENSIONAL",   "Length out of tolerance",                       "MAJOR"),
    ("DIM-03", "DIMENSIONAL",   "Wall thickness below minimum",                  "CRITICAL"),
    ("DIM-04", "DIMENSIONAL",   "Feature position out of tolerance",             "MINOR"),
    ("DOC-01", "DOCUMENTATION", "Certificate of Conformance missing",            "MAJOR"),
    ("DOC-02", "DOCUMENTATION", "CoC lot number does not match shipment",        "MAJOR"),
    ("DOC-03", "DOCUMENTATION", "Material certification missing or incomplete",  "MAJOR"),
    ("DOC-04", "DOCUMENTATION", "Wrong drawing revision referenced",             "MAJOR"),
]
DEFECT_SEVERITY = {code: sev for code, _, _, sev in DEFECT_TYPES}

# Single sampling, normal inspection, general inspection level II,
# following the structure of ANSI/ASQ Z1.4 Table I and Table II-A.
# Where the standard shows an arrow, the plan the arrow points to is
# stored here (that is why some code letters share a sample size).
# VERIFY these values against your copy of the standard.
#   (lot_min, lot_max, letter, {aql: (sample_size, Ac, Re)})
AQL_PLANS = [
    (26,    50,    "D", {0.65: (20, 0, 1),  1.00: (13, 0, 1),  2.50: (5, 0, 1)}),
    (51,    90,    "E", {0.65: (20, 0, 1),  1.00: (13, 0, 1),  2.50: (20, 1, 2)}),
    (91,    150,   "F", {0.65: (20, 0, 1),  1.00: (13, 0, 1),  2.50: (20, 1, 2)}),
    (151,   280,   "G", {0.65: (20, 0, 1),  1.00: (50, 1, 2),  2.50: (32, 2, 3)}),
    (281,   500,   "H", {0.65: (80, 1, 2),  1.00: (50, 1, 2),  2.50: (50, 3, 4)}),
    (501,   1200,  "J", {0.65: (80, 1, 2),  1.00: (80, 2, 3),  2.50: (80, 5, 6)}),
    (1201,  3200,  "K", {0.65: (125, 2, 3), 1.00: (125, 3, 4), 2.50: (125, 7, 8)}),
    (3201,  10000, "L", {0.65: (200, 3, 4), 1.00: (200, 5, 6), 2.50: (200, 10, 11)}),
    (10001, 35000, "M", {0.65: (315, 5, 6), 1.00: (315, 7, 8), 2.50: (315, 14, 15)}),
]

INSPECTORS = ["INS-01", "INS-02", "INS-03", "INS-04", "INS-05", "INS-06"]
ROOT_CAUSES = ["Process", "Measurement", "Material", "Documentation", "Training", "Tooling"]


def find_plan(lot_size, aql):
    for lot_min, lot_max, letter, plans in AQL_PLANS:
        if lot_min <= lot_size <= lot_max:
            n, ac, re = plans[aql]
            # If the sample is larger than the lot, inspect 100%
            return letter, min(n, lot_size), ac, re
    raise ValueError(f"No sampling plan for lot size {lot_size}")


def rand_date(rng, start, end):
    return start + timedelta(days=rng.randint(0, (end - start).days))


def binomial(rng, n, p):
    return sum(1 for _ in range(n) if rng.random() < p)


# ---------------------------------------------------------------------
# Supplier behavior
# ---------------------------------------------------------------------
def unit_defect_rate(profile, d):
    """Probability that one sampled unit is dimensionally defective."""
    if profile == "dimensional_drift":
        # Starts fine, gets worse every month in 2026 (process drift)
        months_into_2026 = max(0, (d.year - 2026) * 12 + d.month - 1) if d.year >= 2026 else 0
        return 0.002 + 0.0025 * months_into_2026
    if profile == "critical_event":
        return 0.002
    return 0.0015


def doc_issue_rate(profile):
    """Probability that a lot arrives with a documentation problem."""
    return 0.14 if profile == "documentation" else 0.012


# ---------------------------------------------------------------------
# Generator
# ---------------------------------------------------------------------
def generate(seed):
    rng = random.Random(seed)
    answer_key = []

    # Suppliers ---------------------------------------------------------
    suppliers = []
    for i, (code, name, country, category, profile) in enumerate(SUPPLIERS, start=1):
        suppliers.append({
            "supplier_id": i, "supplier_code": code, "supplier_name": name,
            "country": country, "material_category": category,
            "approved_since": rand_date(rng, date(2015, 1, 1), date(2023, 12, 31)),
            "_profile": profile,
        })

    # Parts: 4 per supplier ---------------------------------------------
    parts, pn = [], 10001
    for s in suppliers:
        for name in PART_NAMES[s["material_category"]]:
            parts.append({
                "part_id": len(parts) + 1,
                "part_number": f"PN-{pn}",
                "description": name,
                "supplier_id": s["supplier_id"],
                "aql": rng.choice([0.65, 1.00, 1.00, 2.50]),
                "unit_cost": round(rng.uniform(0.40, 85.0), 2),
            })
            pn += rng.randint(3, 40)
    supplier_by_id = {s["supplier_id"]: s for s in suppliers}

    # Sampling plan reference table ---------------------------------------
    aql_rows = []
    for lot_min, lot_max, letter, plans in AQL_PLANS:
        for aql, (n, ac, re) in plans.items():
            aql_rows.append({
                "plan_id": len(aql_rows) + 1, "lot_size_min": lot_min,
                "lot_size_max": lot_max, "code_letter": letter, "aql": aql,
                "sample_size": n, "accept_number": ac, "reject_number": re,
            })

    defect_types = [
        {"defect_code": c, "category": cat, "description": d, "default_severity": sev}
        for c, cat, d, sev in DEFECT_TYPES
    ]

    # Inspections and defects --------------------------------------------
    inspections, defects = [], []
    used_lots = set()
    critical_event_date = date(2026, 3, 10)  # SUP-012 critical defect
    critical_done = False

    for _ in range(N_INSPECTIONS):
        part = rng.choice(parts)
        s = supplier_by_id[part["supplier_id"]]
        received = rand_date(rng, START_DATE, END_DATE)
        inspected = received + timedelta(days=rng.choice([0, 0, 1, 1, 1, 2, 3, 5]))
        lot_size = int(rng.choice([rng.randint(30, 280), rng.randint(281, 1200),
                                   rng.randint(1201, 3200), rng.randint(3201, 10000)]))
        _, n, ac, re = find_plan(lot_size, part["aql"])

        dim_defects = binomial(rng, n, unit_defect_rate(s["_profile"], received))
        insp_id = len(inspections) + 1
        insp_defects = []

        # Dimensional defects found in the sample
        if dim_defects:
            if s["_profile"] == "dimensional_drift":
                weights = [0.55, 0.35, 0.0, 0.10]
            else:
                weights = [0.35, 0.30, 0.0, 0.35]
            codes = rng.choices(["DIM-01", "DIM-02", "DIM-03", "DIM-04"], weights, k=dim_defects)
            for code in sorted(set(codes)):
                insp_defects.append((code, DEFECT_SEVERITY[code], codes.count(code)))

        # One-time critical defect at SUP-012
        if (s["_profile"] == "critical_event" and not critical_done
                and received >= critical_event_date):
            insp_defects.append(("DIM-03", "CRITICAL", 2))
            dim_defects += 2
            critical_done = True

        # Documentation problems (lot level)
        doc_problem = rng.random() < doc_issue_rate(s["_profile"])
        if doc_problem:
            if s["_profile"] == "documentation":
                code = rng.choices(["DOC-01", "DOC-02", "DOC-03", "DOC-04"], [0.35, 0.40, 0.15, 0.10])[0]
            else:
                code = rng.choice(["DOC-01", "DOC-02", "DOC-03", "DOC-04"])
            insp_defects.append((code, DEFECT_SEVERITY[code], 1))

        has_critical = any(sev == "CRITICAL" for _, sev, _ in insp_defects)
        result = "REJECT" if (dim_defects >= re or doc_problem or has_critical) else "ACCEPT"

        lot_number = f"L{received:%y%m}-{rng.randint(1000, 9999)}"
        while lot_number in used_lots:  # lot numbers are unique in clean data
            lot_number = f"L{received:%y%m}-{rng.randint(1000, 9999)}"
        used_lots.add(lot_number)

        inspections.append({
            "inspection_id": insp_id,
            "lot_number": lot_number,
            "part_id": part["part_id"], "received_date": received,
            "inspection_date": inspected, "lot_size": lot_size, "sample_size": n,
            "accept_number": ac, "reject_number": re, "defects_found": dim_defects,
            "result": result, "inspector_code": rng.choice(INSPECTORS),
        })
        for code, sev, qty in insp_defects:
            defects.append({
                "defect_id": len(defects) + 1, "inspection_id": insp_id,
                "defect_code": code, "severity": sev, "quantity": qty, "notes": "",
            })

    # Sort inspections by date and renumber, so IDs follow time order
    inspections.sort(key=lambda r: (r["inspection_date"], r["inspection_id"]))
    remap = {}
    for new_id, row in enumerate(inspections, start=1):
        remap[row["inspection_id"]] = new_id
        row["inspection_id"] = new_id
    for d in defects:
        d["inspection_id"] = remap[d["inspection_id"]]
    defects.sort(key=lambda r: (r["inspection_id"], r["defect_code"]))
    for i, d in enumerate(defects, start=1):
        d["defect_id"] = i

    insp_by_id = {r["inspection_id"]: r for r in inspections}
    part_by_id = {p["part_id"]: p for p in parts}
    defects_by_insp = {}
    for d in defects:
        defects_by_insp.setdefault(d["inspection_id"], []).append(d)

    # ---------------------------------------------------------------
    # Seeded issue 6: rejected lots with no NCR (pick before NCRs exist)
    # ---------------------------------------------------------------
    rejected_ids = [r["inspection_id"] for r in inspections if r["result"] == "REJECT"]
    used = set()  # inspection IDs already used by a seeded issue

    def pick(pool, k):
        choices = [x for x in pool if x not in used]
        chosen = rng.sample(choices, k)
        used.update(chosen)
        return chosen

    no_ncr = set(pick(rejected_ids, 4))
    for i in no_ncr:
        answer_key.append(("06_rejected_lot_without_ncr", "receiving_inspections", i))

    # NCRs ------------------------------------------------------------
    ncrs = []
    for r in inspections:
        if r["result"] != "REJECT" or r["inspection_id"] in no_ncr:
            continue
        ds = defects_by_insp.get(r["inspection_id"], [])
        only_docs = ds and all(d["defect_code"].startswith("DOC") for d in ds)
        if only_docs:
            disp = rng.choices(["USE_AS_IS", "RETURN_TO_VENDOR"], [0.85, 0.15])[0]
        else:
            disp = rng.choices(["RETURN_TO_VENDOR", "SCRAP", "REWORK", "USE_AS_IS"],
                               [0.50, 0.15, 0.10, 0.25])[0]
        opened = r["inspection_date"] + timedelta(days=rng.choice([0, 0, 1]))
        closed = opened + timedelta(days=rng.randint(4, 45))
        status = "CLOSED"
        if closed > END_DATE:
            closed, status = None, "OPEN"
        ncrs.append({
            "ncr_id": len(ncrs) + 1,
            "ncr_number": f"NCR-{opened.year}-{len(ncrs) + 1:04d}",
            "inspection_id": r["inspection_id"], "opened_date": opened,
            "closed_date": closed, "disposition": disp if status == "CLOSED" or rng.random() < 0.5 else None,
            "qty_affected": r["lot_size"], "status": status, "capa_id": None,
            "_supplier_id": part_by_id[r["part_id"]]["supplier_id"],
            "_codes": [d["defect_code"] for d in ds],
            "_critical": any(d["severity"] == "CRITICAL" for d in ds),
        })

    # CAPAs: 3+ NCRs, same supplier and defect code, within 90 days ----
    capas = []

    def open_capa(supplier_id, trigger, opened, cause):
        closed = opened + timedelta(days=rng.randint(60, 150))
        status = "CLOSED"
        if closed > END_DATE:
            closed, status = None, "OPEN"
        capas.append({
            "capa_id": len(capas) + 1,
            "capa_number": f"CAPA-{opened.year}-{len(capas) + 1:03d}",
            "supplier_id": supplier_id, "trigger_reason": trigger,
            "root_cause_category": cause, "opened_date": opened,
            "closed_date": closed, "status": status,
        })
        return capas[-1]

    # Critical defects always open a CAPA
    active_capa = {}  # supplier_id -> latest CAPA opened for that supplier
    for n_ in ncrs:
        if n_["_critical"]:
            c = open_capa(n_["_supplier_id"], "CRITICAL_DEFECT",
                          n_["opened_date"] + timedelta(days=2), "Process")
            n_["capa_id"] = c["capa_id"]
            active_capa[n_["_supplier_id"]] = c

    # Repeat NCRs: walk NCRs in date order. While a supplier already has an
    # open CAPA, new NCRs from that supplier are linked to it instead of
    # opening another one.
    for n_ in sorted(ncrs, key=lambda x: x["opened_date"]):
        sup_id = n_["_supplier_id"]
        current = active_capa.get(sup_id)
        if current and current["opened_date"] - timedelta(days=3) <= n_["opened_date"] <= (current["closed_date"] or END_DATE):
            if n_["capa_id"] is None:
                n_["capa_id"] = current["capa_id"]
            continue
        for code in set(n_["_codes"]):
            window = [x for x in ncrs
                      if x["_supplier_id"] == sup_id and code in x["_codes"]
                      and 0 <= (n_["opened_date"] - x["opened_date"]).days <= 90]
            if len(window) >= 3:
                cause = "Documentation" if code.startswith("DOC") else rng.choice(["Process", "Tooling", "Measurement"])
                c = open_capa(sup_id, "REPEAT_NCR", n_["opened_date"] + timedelta(days=3), cause)
                for x in window:
                    if x["capa_id"] is None:
                        x["capa_id"] = c["capa_id"]
                active_capa[sup_id] = c
                break

    capas.sort(key=lambda c: c["opened_date"])
    capa_remap = {}
    for new_id, c in enumerate(capas, start=1):
        capa_remap[c["capa_id"]] = new_id
        c["capa_id"] = new_id
        c["capa_number"] = f"CAPA-{c['opened_date'].year}-{new_id:03d}"
    for n_ in ncrs:
        if n_["capa_id"]:
            n_["capa_id"] = capa_remap[n_["capa_id"]]

    # SCARs: return-to-vendor, scrap, or critical ------------------------
    scars = []
    for n_ in ncrs:
        if n_["disposition"] in ("RETURN_TO_VENDOR", "SCRAP") or n_["_critical"]:
            issued = n_["opened_date"] + timedelta(days=rng.randint(1, 5))
            due = issued + timedelta(days=30)
            resp = issued + timedelta(days=rng.randint(10, 45))
            closed = resp + timedelta(days=rng.randint(5, 20))
            status = "CLOSED"
            if resp > END_DATE:
                resp, closed, status = None, None, "OPEN"
            elif closed > END_DATE:
                closed, status = None, "AWAITING_VERIFICATION"
            scars.append({
                "scar_id": len(scars) + 1,
                "scar_number": f"SCAR-{issued.year}-{len(scars) + 1:03d}",
                "ncr_id": n_["ncr_id"], "supplier_id": n_["_supplier_id"],
                "issued_date": issued, "response_due_date": due,
                "response_received_date": resp, "closed_date": closed, "status": status,
            })

    # ---------------------------------------------------------------
    # Seed the remaining data quality issues
    # ---------------------------------------------------------------
    accepted_ids = [r["inspection_id"] for r in inspections if r["result"] == "ACCEPT"]

    # 2. Inspection date before received date
    for i in pick(accepted_ids, 6):
        r = insp_by_id[i]
        r["inspection_date"] = r["received_date"] - timedelta(days=rng.randint(1, 4))
        answer_key.append(("02_inspection_before_receipt", "receiving_inspections", i))

    # 3. ACCEPT although defects exceed Ac
    for i in pick([x for x in accepted_ids if insp_by_id[x]["sample_size"] >= 13], 4):
        r = insp_by_id[i]
        r["defects_found"] = r["accept_number"] + 1
        answer_key.append(("03_accepted_above_ac", "receiving_inspections", i))

    # 4. Sample size does not match the sampling plan
    for i in pick([x for x in accepted_ids if insp_by_id[x]["sample_size"] >= 20], 6):
        r = insp_by_id[i]
        r["sample_size"] = r["sample_size"] - rng.randint(3, 10)
        answer_key.append(("04_sample_size_mismatch", "receiving_inspections", i))

    # 9. Inconsistent inspector code formats
    for i in pick(accepted_ids, 10):
        r = insp_by_id[i]
        r["inspector_code"] = rng.choice([r["inspector_code"].lower(),
                                          " " + r["inspector_code"],
                                          r["inspector_code"].replace("-", "")])
        answer_key.append(("09_inspector_code_format", "receiving_inspections", i))

    # 1. Duplicate inspection rows (same lot entered twice)
    for i in pick(accepted_ids, 5):
        dup = dict(insp_by_id[i])
        dup["inspection_id"] = len(inspections) + 1
        inspections.append(dup)
        answer_key.append(("01_duplicate_inspection", "receiving_inspections", dup["inspection_id"]))

    # 5. NCR closed before it was opened
    closed_ncrs = [n_ for n_ in ncrs if n_["status"] == "CLOSED"]
    seeded_ncrs = rng.sample(closed_ncrs, 7)
    for n_ in seeded_ncrs[:3]:
        n_["closed_date"] = n_["opened_date"] - timedelta(days=rng.randint(1, 10))
        answer_key.append(("05_ncr_closed_before_opened", "ncrs", n_["ncr_id"]))

    # 7. Closed NCR with no disposition
    for n_ in seeded_ncrs[3:]:
        n_["disposition"] = None
        answer_key.append(("07_closed_ncr_without_disposition", "ncrs", n_["ncr_id"]))

    # 8. SCAR overdue, no response, still OPEN (old ones = clearly overdue)
    old_closed = [s for s in scars if s["status"] == "CLOSED" and s["issued_date"] < date(2026, 6, 1)]
    for s in rng.sample(old_closed, 3):
        s["response_received_date"] = None
        s["closed_date"] = None
        s["status"] = "OPEN"
        answer_key.append(("08_overdue_scar_no_response", "scars", s["scar_id"]))

    tables = {
        "suppliers": suppliers, "parts": parts, "aql_sampling_plans": aql_rows,
        "defect_types": defect_types, "receiving_inspections": inspections,
        "defects": defects, "capas": capas, "ncrs": ncrs, "scars": scars,
    }
    return tables, sorted(answer_key)


# ---------------------------------------------------------------------
# Writers
# ---------------------------------------------------------------------
def clean(row):
    return {k: v for k, v in row.items() if not k.startswith("_")}


def sql_value(v):
    if v is None or v == "":
        return "NULL"
    if isinstance(v, (int, float)):
        return str(v)
    return "'" + str(v).replace("\\", "\\\\").replace("'", "''") + "'"


def write_outputs(tables, answer_key):
    csv_dir = ROOT / "data" / "csv"
    key_dir = ROOT / "data" / "answer_key"
    csv_dir.mkdir(parents=True, exist_ok=True)
    key_dir.mkdir(parents=True, exist_ok=True)

    order = ["suppliers", "parts", "aql_sampling_plans", "defect_types",
             "receiving_inspections", "defects", "capas", "ncrs", "scars"]

    with open(ROOT / "data" / "seed_data.sql", "w", encoding="utf-8") as sql:
        sql.write("-- Synthetic data for Supplier Quality Analytics. Generated by scripts/generate_data.py\n")
        sql.write("USE supplier_quality;\nSET FOREIGN_KEY_CHECKS = 0;\n\n")
        for name in order:
            rows = [clean(r) for r in tables[name]]
            cols = list(rows[0].keys())
            with open(csv_dir / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
                w.writeheader()
                w.writerows(rows)
            for start in range(0, len(rows), 500):
                chunk = rows[start:start + 500]
                values = ",\n".join("(" + ", ".join(sql_value(r[c]) for c in cols) + ")" for r in chunk)
                sql.write(f"INSERT INTO {name} ({', '.join(cols)}) VALUES\n{values};\n\n")
        sql.write("SET FOREIGN_KEY_CHECKS = 1;\n")

    with open(key_dir / "seeded_issues.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["issue_type", "table_name", "record_id"])
        w.writerows(answer_key)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seed", type=int, default=42, help="random seed (default 42)")
    args = parser.parse_args()
    tables, answer_key = generate(args.seed)
    write_outputs(tables, answer_key)
    for name, rows in tables.items():
        print(f"{name:<24}{len(rows):>6} rows")
    print(f"{'seeded issues':<24}{len(answer_key):>6}")


if __name__ == "__main__":
    main()
