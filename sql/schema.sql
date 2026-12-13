-- =====================================================================
-- Supplier Quality Analytics — database schema (MySQL 8)
-- All data loaded into this schema is synthetic.
--
-- Design note: like many real ERP / QMS exports, these tables enforce
-- keys and relationships but NOT every business rule. Business rules
-- (dates in order, result consistent with the sampling plan, etc.) are
-- checked separately in sql/data_quality_checks.sql. That is on purpose:
-- the project measures how clean the data is instead of assuming it.
-- =====================================================================

DROP DATABASE IF EXISTS supplier_quality;
CREATE DATABASE supplier_quality;
USE supplier_quality;

-- ---------------------------------------------------------------------
-- Reference tables
-- ---------------------------------------------------------------------

-- Suppliers of purchased components and materials
CREATE TABLE suppliers (
    supplier_id        INT AUTO_INCREMENT PRIMARY KEY,
    supplier_code      VARCHAR(10)  NOT NULL UNIQUE,   -- e.g. SUP-001
    supplier_name      VARCHAR(100) NOT NULL,          -- fictitious names
    country            VARCHAR(50),
    material_category  VARCHAR(50),                    -- e.g. Tubing, Molded parts
    approved_since     DATE
);

-- Purchased parts; each part has one approved supplier and an AQL
CREATE TABLE parts (
    part_id            INT AUTO_INCREMENT PRIMARY KEY,
    part_number        VARCHAR(20)  NOT NULL UNIQUE,   -- e.g. PN-10042
    description        VARCHAR(150),
    supplier_id        INT          NOT NULL,
    aql                DECIMAL(4,2) NOT NULL,          -- 0.65, 1.00 or 2.50
    unit_cost          DECIMAL(10,2),                  -- for cost-of-poor-quality analysis
    FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id)
);

-- Single sampling plans, normal inspection, general inspection level II
-- (ANSI/ASQ Z1.4 structure). Values must be verified against the standard.
CREATE TABLE aql_sampling_plans (
    plan_id            INT AUTO_INCREMENT PRIMARY KEY,
    lot_size_min       INT          NOT NULL,
    lot_size_max       INT          NOT NULL,
    code_letter        CHAR(1)      NOT NULL,
    aql                DECIMAL(4,2) NOT NULL,
    sample_size        INT          NOT NULL,
    accept_number      INT          NOT NULL,          -- Ac
    reject_number      INT          NOT NULL,          -- Re
    UNIQUE (lot_size_min, aql)
);

-- Catalog of defect codes (only dimensional and documentation defects)
CREATE TABLE defect_types (
    defect_code        VARCHAR(10)  PRIMARY KEY,       -- e.g. DIM-01, DOC-02
    category           ENUM('DIMENSIONAL', 'DOCUMENTATION') NOT NULL,
    description        VARCHAR(150) NOT NULL,
    default_severity   ENUM('CRITICAL', 'MAJOR', 'MINOR') NOT NULL
);

-- ---------------------------------------------------------------------
-- Transaction tables
-- ---------------------------------------------------------------------

-- One row per received lot that went through receiving inspection
CREATE TABLE receiving_inspections (
    inspection_id      INT AUTO_INCREMENT PRIMARY KEY,
    lot_number         VARCHAR(20)  NOT NULL,          -- supplier lot
    part_id            INT          NOT NULL,
    received_date      DATE,
    inspection_date    DATE,
    lot_size           INT,
    sample_size        INT,
    accept_number      INT,                            -- Ac used for this lot
    reject_number      INT,                            -- Re used for this lot
    defects_found      INT,                            -- defective units in the sample
    result             ENUM('ACCEPT', 'REJECT'),
    inspector_code     VARCHAR(10),                    -- e.g. INS-03 (fictitious)
    FOREIGN KEY (part_id) REFERENCES parts(part_id)
);

-- Defects recorded during an inspection
CREATE TABLE defects (
    defect_id          INT AUTO_INCREMENT PRIMARY KEY,
    inspection_id      INT          NOT NULL,
    defect_code        VARCHAR(10)  NOT NULL,
    severity           ENUM('CRITICAL', 'MAJOR', 'MINOR'),
    quantity           INT,                            -- defective units with this defect
    notes              VARCHAR(255),
    FOREIGN KEY (inspection_id) REFERENCES receiving_inspections(inspection_id),
    FOREIGN KEY (defect_code)   REFERENCES defect_types(defect_code)
);

-- Corrective and preventive actions (opened when NCRs escalate)
CREATE TABLE capas (
    capa_id            INT AUTO_INCREMENT PRIMARY KEY,
    capa_number        VARCHAR(20)  NOT NULL UNIQUE,   -- e.g. CAPA-2025-004
    supplier_id        INT,
    trigger_reason     ENUM('REPEAT_NCR', 'CRITICAL_DEFECT', 'ADVERSE_TREND'),
    root_cause_category VARCHAR(50),                   -- e.g. Process, Measurement, Documentation
    opened_date        DATE,
    closed_date        DATE,
    status             ENUM('OPEN', 'CLOSED'),
    FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id)
);

-- Nonconformance reports, opened for rejected lots
CREATE TABLE ncrs (
    ncr_id             INT AUTO_INCREMENT PRIMARY KEY,
    ncr_number         VARCHAR(20)  NOT NULL UNIQUE,   -- e.g. NCR-2025-0153
    inspection_id      INT          NOT NULL,
    opened_date        DATE,
    closed_date        DATE,
    disposition        ENUM('USE_AS_IS', 'REWORK', 'RETURN_TO_VENDOR', 'SCRAP'),
    qty_affected       INT,
    status             ENUM('OPEN', 'CLOSED'),
    capa_id            INT,                            -- set when escalated to CAPA
    FOREIGN KEY (inspection_id) REFERENCES receiving_inspections(inspection_id),
    FOREIGN KEY (capa_id)       REFERENCES capas(capa_id)
);

-- Supplier corrective action requests
CREATE TABLE scars (
    scar_id                 INT AUTO_INCREMENT PRIMARY KEY,
    scar_number             VARCHAR(20) NOT NULL UNIQUE, -- e.g. SCAR-2025-021
    ncr_id                  INT         NOT NULL,
    supplier_id             INT         NOT NULL,
    issued_date             DATE,
    response_due_date       DATE,                        -- normally issued_date + 30 days
    response_received_date  DATE,
    closed_date             DATE,
    status                  ENUM('OPEN', 'AWAITING_VERIFICATION', 'CLOSED'),
    FOREIGN KEY (ncr_id)      REFERENCES ncrs(ncr_id),
    FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id)
);

-- Helpful indexes for the analysis queries
CREATE INDEX idx_insp_date   ON receiving_inspections (inspection_date);
CREATE INDEX idx_insp_part   ON receiving_inspections (part_id);
CREATE INDEX idx_defect_code ON defects (defect_code);
CREATE INDEX idx_ncr_opened  ON ncrs (opened_date);
