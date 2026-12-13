# Data Model — Supplier Quality Analytics

All data is synthetic. Supplier names, part numbers, lots, and people are invented.

## Entity-relationship diagram

```mermaid
erDiagram
    suppliers ||--o{ parts : supplies
    parts ||--o{ receiving_inspections : "received as lots"
    aql_sampling_plans }o..o{ receiving_inspections : "lookup by lot size + AQL"
    receiving_inspections ||--o{ defects : records
    defect_types ||--o{ defects : classifies
    receiving_inspections ||--o| ncrs : "rejected lot opens"
    ncrs ||--o{ scars : "may issue"
    suppliers ||--o{ scars : receives
    capas |o--o{ ncrs : "escalated into"
    suppliers ||--o{ capas : "subject of"
```

## Tables

| Table | One row = | Approx. rows |
|-------|-----------|--------------|
| `suppliers` | an approved supplier | 15 |
| `parts` | a purchased part (one supplier, one AQL) | 60 |
| `aql_sampling_plans` | a sampling plan for a lot-size range and AQL | 27 |
| `defect_types` | a defect code (dimensional or documentation) | 8 |
| `receiving_inspections` | a received lot that was inspected | 2,505 (Jan 2025 – Nov 2026) |
| `defects` | a defect found in an inspection | 479 |
| `ncrs` | a nonconformance report for a rejected lot | 65 |
| `scars` | a corrective action request sent to a supplier | 24 |
| `capas` | a CAPA opened from escalated NCRs | 3 |

## Business rules used to generate the data

1. **Sampling (ANSI/ASQ Z1.4, normal, level II):** sample size, Ac, and Re come from `aql_sampling_plans` using the lot size and the part's AQL. Where the standard shows an arrow, the table stores the plan the arrow points to. If the sample size is larger than the lot, the whole lot is inspected.
2. **Lot decision:** `REJECT` if `defects_found >= reject_number`, if the lot has a documentation defect, or if any critical defect is found. Otherwise `ACCEPT`.
3. **NCR:** every rejected lot opens one NCR. Disposition is one of use-as-is, rework, return to vendor, or scrap.
4. **SCAR:** issued to the supplier for return-to-vendor or scrap dispositions, and for any critical defect. Response is due 30 days after issue.
5. **CAPA escalation:** a CAPA opens when the same supplier has 3 or more NCRs with the same defect code within 90 days, or when a critical defect is found. While a supplier has an open CAPA, new NCRs are linked to it instead of opening another one.
6. **Supplier personalities:** most suppliers are good. Three hide patterns for the analysis to find: one with a process drift that gets worse during 2026, one with chronic documentation errors, and one with a single critical defect event.

## Planned data quality issues (seeded on purpose)

The generator inserts 45 realistic errors and lists every one in `data/answer_key/seeded_issues.csv`. The goal of `sql/data_quality_checks.sql` is to find all of them with no false positives:

| # | Issue | Rule broken |
|---|-------|-------------|
| 1 | Duplicate inspection rows for the same lot (5) | One inspection per lot and part |
| 2 | Inspection date before received date (6) | Dates in order |
| 3 | Result says ACCEPT but defects exceed Ac (4) | Rule 2 |
| 4 | Sample size does not match the sampling plan (6) | Rule 1 |
| 5 | NCR closed before it was opened (3) | Dates in order |
| 6 | Rejected lot with no NCR (4) | Rule 3 |
| 7 | Closed NCR with no disposition (4) | Required field |
| 8 | SCAR more than 30 days past due, no response, still OPEN (3) | Rule 4 (overdue tracking) |
| 9 | Inspector codes in lowercase, with extra spaces, or missing the hyphen (10) | Standard format `INS-00` |

## How to rebuild the data

```bash
python scripts/generate_data.py          # same data every time (seed 42)
mysql -u root < sql/schema.sql
mysql -u root < data/seed_data.sql
```
