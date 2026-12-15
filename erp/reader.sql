-- A read-only role for the assistant. It can read the ERP and can never change it.
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'erp_reader') THEN
        CREATE ROLE erp_reader LOGIN PASSWORD 'erp_reader';
    END IF;
END
$$;
GRANT CONNECT ON DATABASE erp TO erp_reader;
GRANT USAGE ON SCHEMA public TO erp_reader;
GRANT SELECT ON TBL_SHP, TBL_CUST TO erp_reader;
