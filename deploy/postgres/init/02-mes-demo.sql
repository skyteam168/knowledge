-- Demo MES/ERP tables for Ontology Studio federated try-run / SQL preview.
CREATE DATABASE mes_demo;

\connect mes_demo

CREATE TABLE IF NOT EXISTS mes_output (
    id SERIAL PRIMARY KEY,
    factory_external_id VARCHAR(64) NOT NULL,
    work_order_id VARCHAR(64),
    actual_qty NUMERIC(18, 2) NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS erp_mo_hdr (
    id SERIAL PRIMARY KEY,
    factory_external_id VARCHAR(64) NOT NULL,
    work_order_id VARCHAR(64),
    planned_qty NUMERIC(18, 2) NOT NULL DEFAULT 0
);

INSERT INTO mes_output (factory_external_id, work_order_id, actual_qty)
VALUES
    ('FAC-01', 'WO-100', 100.0),
    ('FAC-01', 'WO-101', 50.0),
    ('FAC-02', 'WO-200', 80.0);

INSERT INTO erp_mo_hdr (factory_external_id, work_order_id, planned_qty)
VALUES
    ('FAC-01', 'WO-100', 125.0),
    ('FAC-01', 'WO-101', 50.0),
    ('FAC-02', 'WO-200', 100.0);
