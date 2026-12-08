-- Read-only role of the assistant on the pilot database in Amazon RDS.
-- The ERP tables live in the schema erp there. Run it with: psql -v pw="$ERP_READER_PASSWORD" -f -
-- The RDS instance is new each time, so the role does not exist yet. A plain CREATE ROLE is used outside a DO
-- block, because psql does not replace :'pw' inside a $$ string.
CREATE ROLE erp_reader LOGIN PASSWORD :'pw';
GRANT USAGE ON SCHEMA erp TO erp_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA erp TO erp_reader;
ALTER ROLE erp_reader SET search_path = erp;
