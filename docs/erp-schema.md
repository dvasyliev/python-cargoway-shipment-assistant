# ERP schema

Read from the `erp` database (schema `PUBLIC`) with the read-only user `erp_reader`. The legacy system uses abbreviated names, written in capital letters here.

## Tables

| Legacy table | Meaning |
|---|---|
| TBL_SHP | Shipments (6 rows when checked) |
| TBL_CUST | Customers (2 rows when checked) |

### TBL_SHP (shipments)

| Column | Type | Notes |
|---|---|---|
| SHP_ID | INTEGER | Primary key (`TBL_SHP_PKEY`) |
| SHP_NO | CHARACTER VARYING | Shipment number, unique (`TBL_SHP_SHP_NO_KEY`), for example `CW-1001` |
| CUST_NO | CHARACTER VARYING | Customer number, foreign key to `TBL_CUST.CUST_NO` (`TBL_SHP_CUST_NO_FKEY`) |
| CUST_REF | CHARACTER VARYING | Looks like a customer key, but is not (see below) |
| STAT_CD | CHARACTER VARYING | Status code: `PRC`, `TRN`, `OFD`, `DLV` |
| PROM_DT | DATE | Promised delivery date |
| DLV_DT | DATE | Delivered date, empty until delivered |
| FEE_CENTS | INTEGER | Fee in cents |

### TBL_CUST (customers)

| Column | Type | Notes |
|---|---|---|
| CUST_NO | CHARACTER VARYING | Primary key (`TBL_CUST_PKEY`), for example `C-1001` |
| NM | CHARACTER VARYING | Customer name (personal data) |
| EML | CHARACTER VARYING | Email (personal data) |
| PHN | CHARACTER VARYING | Phone (personal data) |

## Join

Join key: CUST_NO

`TBL_SHP.CUST_NO = TBL_CUST.CUST_NO`. This is the only declared foreign key between the two tables.

## Column that must not be used for the join

`TBL_SHP.CUST_REF` holds values in the same format as a customer number (`C-1001`, `C-1002`), and every value matches a row in `TBL_CUST`. It is not the foreign key, and it disagrees with `CUST_NO` on some shipments:

- CW-1002: `CUST_NO` = C-1001, `CUST_REF` = C-1002
- CW-2001: `CUST_NO` = C-1002, `CUST_REF` = C-1001

Joining on `CUST_REF` returns the same number of rows, so the mistake does not show up as a row count. It attaches those shipments to the wrong customer, which in this assistant means showing one customer another customer's shipment. The schema does not say what `CUST_REF` means (probably a reference supplied by the customer, a billing or an order contact), so do not use it as a customer key.
