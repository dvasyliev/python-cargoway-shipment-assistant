# Field mapping: ERP to the Shipment model

The `Shipment` model is built from `TBL_SHP`, joined to `TBL_CUST` on `CUST_NO` (see [erp-schema.md](erp-schema.md)).

| Shipment field | Source | Notes |
|---|---|---|
| shipment_number | `TBL_SHP.SHP_NO` | Unique, for example `CW-1001` |
| customer_id | `TBL_SHP.CUST_NO` | Never `CUST_REF` |
| status | `TBL_SHP.STAT_CD` | Codes seen: `PRC`, `TRN`, `OFD`, `DLV`. The ERP does not say what they mean, so the code-to-label mapping needs confirming. |
| promised_date | `TBL_SHP.PROM_DT` | Date |
| delivered_date | `TBL_SHP.DLV_DT` | Date, null until delivered |
| fee_cents | `TBL_SHP.FEE_CENTS` | Integer cents, no conversion |
| last_event | Nightly carrier file | Not in the ERP. Take it from the nightly carrier file, matched on shipment number. |

## Personal data

These columns are in `TBL_CUST`. They are not part of the Shipment model and must not be passed to the model, logged, or put in prompts.

| Column | Content | Personal data |
|---|---|---|
| `TBL_CUST.NM` | Customer name | Yes |
| `TBL_CUST.EML` | Customer email | Yes |
| `TBL_CUST.PHN` | Customer phone | Yes |

## Not mapped

- `TBL_SHP.SHP_ID`: internal surrogate key.
- `TBL_SHP.CUST_REF`: not a reliable customer key (see [erp-schema.md](erp-schema.md)).
