# Cargoway ERP schema

The ERP is a Postgres database (`erp`, host port 5434). The names are the client's own and stay as they are.

## TBL_CUST (customers)

| Column | Meaning |
| --- | --- |
| `CUST_NO` | Customer number, the primary key (for example `C-1001`) |
| `NM` | Customer name (personal data) |
| `EML` | Email (personal data) |
| `PHN` | Phone (personal data) |

## TBL_SHP (shipments)

| Column | Meaning |
| --- | --- |
| `SHP_ID` | Internal row number |
| `SHP_NO` | Shipment number shown to customers (for example `CW-1001`) |
| `CUST_NO` | The owner. Foreign key to `TBL_CUST.CUST_NO` |
| `CUST_REF` | Old reference field. Do not use it |
| `STAT_CD` | Status code: `PRC` processing, `TRN` in transit, `OFD` out for delivery, `DLV` delivered |
| `PROM_DT` | Promised delivery date |
| `DLV_DT` | Real delivery date, empty until delivered |
| `FEE_CENTS` | Delivery fee in cents |

## How to join

Join key: CUST_NO

Join `TBL_SHP` to `TBL_CUST` on `CUST_NO`. `CUST_NO` is the key of a customer.

`CUST_REF` looks like a customer key, but it matches `CUST_NO` in only some rows. A join on it gives a shipment to the wrong customer.

```sql
SELECT s.SHP_NO, s.STAT_CD, c.NM
FROM TBL_SHP s
JOIN TBL_CUST c ON c.CUST_NO = s.CUST_NO
WHERE s.SHP_NO = %s AND s.CUST_NO = %s;
```

## Access

The assistant connects as `erp_reader` (see `erp/reader.sql`). The role has `SELECT` only.
