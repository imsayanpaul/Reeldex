# Search experiment

ReelDex keeps keyword and passage search in production. The optional semantic model is only used by the offline benchmark. Production builds require no model files, vector storage or extra dependencies.

## What was tested

The fixture in `scripts/benchmark_search.py` contains ten English paraphrases, two literal controls and three unrelated queries. Each positive has one expected document among twelve synthetic passages. The baseline is the existing backend passage search, including typo correction. The semantic test uses mean pooling and normalised dot products with a minimum similarity of 0.4. The threshold is provisional.

| Desktop CPU run | Result |
| --- | --- |
| Passage search, expected first result | 2 of 12 |
| Quantised MiniLM, expected first result | 12 of 12 |
| Unrelated queries rejected by MiniLM | 3 of 3 |
| Startup including imports | 0.87 s |
| Query latency, 95th percentile | 4.1 ms |
| Encoding 240 short synthetic documents | 2.18 s |
| Additional resident memory after encoding | 92.5 MiB |

A small synthetic test cannot establish quality on real multilingual saves. Render reported a 512 MiB limit and observed usage up to 272 MiB in the sample. Two workers at the measured desktop cost would leave roughly 55 MiB for additional load. Server CPU time, peak usage during media processing and database growth have not been established. Keep the model offline pending broader evaluation and a measured memory budget.

## Repeat locally

In a disposable Python environment with NumPy, ONNX Runtime, tokenizers and psutil, place the tokenizer and quantised model from `Xenova/all-MiniLM-L6-v2` together as `tokenizer.json` and `model_quantized.onnx`. Run `python scripts/benchmark_search.py PATH_TO_MODEL_DIRECTORY`. The script works offline and uses synthetic text only.
