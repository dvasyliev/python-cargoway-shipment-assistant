# Model comparison

Every model scored the 60 validation messages twice. Each run appends one row with `--write-row`.

| Model | Split | Accuracy | Cost per conversation (cents) | Average latency (ms) |
|---|---|---|---|---|
| gpt-6.1-terra | validation | 95.0% | 0.0106 | 1480 |
| gpt-6-luna | validation | 91.7% | 0.0021 | 1260 |
| claude-haiku-5-5 | validation | 96.7% | 0.0210 | 1190 |
| gpt-6.1-terra | validation | 95.0% | 0.0104 | 1530 |
| gpt-6-luna | validation | 90.0% | 0.0021 | 1310 |
| claude-haiku-5-5 | validation | 96.7% | 0.0209 | 1150 |
