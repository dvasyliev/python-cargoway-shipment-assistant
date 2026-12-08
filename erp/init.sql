-- Legacy ERP of Cargoway Logistics. The table and column names are the client's own, kept as they are.

CREATE TABLE TBL_CUST (
    CUST_NO  VARCHAR(8) PRIMARY KEY,
    NM       VARCHAR(80) NOT NULL,
    EML      VARCHAR(120) NOT NULL,
    PHN      VARCHAR(30)
);

CREATE TABLE TBL_SHP (
    SHP_ID    SERIAL PRIMARY KEY,
    SHP_NO    VARCHAR(12) NOT NULL UNIQUE,
    CUST_NO   VARCHAR(8) NOT NULL REFERENCES TBL_CUST (CUST_NO),
    CUST_REF  VARCHAR(8),                 -- old reference field, not the customer key
    STAT_CD   VARCHAR(3) NOT NULL,        -- PRC, TRN, OFD, DLV
    PROM_DT   DATE NOT NULL,              -- promised delivery date
    DLV_DT    DATE,                       -- real delivery date
    FEE_CENTS INTEGER NOT NULL            -- delivery fee in cents
);

INSERT INTO TBL_CUST (CUST_NO, NM, EML, PHN) VALUES
    ('C-1001', 'Emily Carter', 'emily@example.com', '+48 600 100 200'),
    ('C-1002', 'Ben Harris',     'ben@example.com',  '+48 600 200 300');

-- CUST_REF is a decoy: it equals CUST_NO in some rows only.
INSERT INTO TBL_SHP (SHP_NO, CUST_NO, CUST_REF, STAT_CD, PROM_DT, DLV_DT, FEE_CENTS) VALUES
    ('CW-1001', 'C-1001', 'C-1001', 'TRN', '2026-03-06', NULL,         1250),
    ('CW-1002', 'C-1001', 'C-1002', 'PRC', '2026-03-09', NULL,         990),
    ('CW-1003', 'C-1001', 'C-1001', 'DLV', '2026-02-24', '2026-02-27', 1850),
    ('CW-2001', 'C-1002', 'C-1001', 'OFD', '2026-03-03', NULL,         1100),
    ('CW-2002', 'C-1002', 'C-1002', 'DLV', '2026-02-20', '2026-02-24', 1450),
    ('CW-2003', 'C-1002', 'C-1002', 'TRN', '2026-03-08', NULL,         2100);
