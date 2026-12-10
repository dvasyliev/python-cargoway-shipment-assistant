# Field mapping: ERP columns to the `Shipment` model

| ERP column | `Shipment` field | Notes |
| --- | --- | --- |
| `TBL_SHP.SHP_NO` | `shipment_number` | Shown to the customer |
| `TBL_SHP.CUST_NO` | `customer_id` | The owner. Never `CUST_REF` |
| `TBL_SHP.STAT_CD` | `status` | `PRC` -> `processing`, `TRN` -> `in_transit`, `OFD` -> `out_for_delivery`, `DLV` -> `delivered` |
| `TBL_SHP.PROM_DT` | `promised_date` | ISO date |
| `TBL_SHP.DLV_DT` | `delivered_date` | `None` until delivered |
| `TBL_SHP.FEE_CENTS` | `fee_cents` | Whole cents, never a float |
| the nightly carrier file | `last_event` | Not in the ERP. It is added by a later lesson, so it is empty for now |
| `TBL_CUST.NM` | `customer_name` | Personal data, masked before the model |
| `TBL_CUST.EML` | `customer_email` | Personal data, masked before the model |
| `TBL_CUST.PHN` | `customer_phone` | Personal data, masked before the model |

The last carrier event is not in the ERP. It comes from the nightly carrier file.
