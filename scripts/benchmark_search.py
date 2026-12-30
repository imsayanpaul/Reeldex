"""Offline retrieval probe using synthetic saves. No vault, network or app credentials.
Run with a local MiniLM tokenizer.json and model_quantized.onnx directory.
Requires numpy, onnxruntime, tokenizers and psutil only for this experiment.
"""
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.passages import search_hits

# Each pair is one stored passage and a paraphrase. Include literal and negative controls.
CASES = [
    ("Bake sourdough with a homemade starter.", "How do I make bread using wild yeast?"),
    ("Build strength with dumbbells at home.", "Exercises for getting stronger without a gym"),
    ("Plan a low cost vacation by train.", "Cheap railway trips"),
    ("Fix a flat bicycle tire with a patch.", "Repair a puncture on my bike"),
    ("Block distractions with focus mode on your phone.", "Stop smartphone interruptions"),
    ("Automate spreadsheet reports with formulas.", "Generate Excel summaries automatically"),
    ("Use a tripod for steady night photography.", "Avoid blurry photos in the dark"),
    ("Prepare for a job interview using practice questions.", "Rehearse answers for a hiring manager"),
    ("Save money by tracking monthly expenses.", "Budgeting and spending less"),
    ("Add subtitles and trim clips in CapCut.", "How do I edit videos and put captions on them?"),
    ("Figma components and reusable styles", "Figma components"),
    ("Clean up duplicates in Git branches", "Git branches"),
]
NEGATIVE = ["underwater coral bleaching", "ancient Roman archaeology", "lunar eclipse"]
docs = [{"id": i, "full_text": row[0]} for i, row in enumerate(CASES)]


def main(folder):
    import psutil
    proc = psutil.Process()
    base = proc.memory_info().rss
    start = time.perf_counter()
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer
    tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
    tokenizer.enable_padding()
    tokenizer.enable_truncation(max_length=128)
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 1
    model = ort.InferenceSession(str(folder / "model_quantized.onnx"), opts, providers=["CPUExecutionProvider"])

    def encode(texts):
        tokens = tokenizer.encode_batch(texts)
        ids = np.array([t.ids for t in tokens], dtype=np.int64)
        mask = np.array([t.attention_mask for t in tokens], dtype=np.int64)
        data = {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)}
        embeddings = model.run(None, {i.name: data[i.name] for i in model.get_inputs()})[0]
        pooled = (embeddings * mask[..., None]).sum(axis=1)
        return pooled / np.linalg.norm(pooled, axis=1, keepdims=True)

    print("load seconds", round(time.perf_counter()-start, 2))
    matrix = encode([text for text, _ in CASES])
    lexical = semantic = rejected = 0
    latency = []
    for i, query in enumerate([q for _, q in CASES] + NEGATIVE):
        hits = search_hits(docs, query)
        start = time.perf_counter()
        scores = matrix @ encode([query])[0]
        latency.append((time.perf_counter() - start)*1000)
        if i < len(CASES):
            lexical += int(bool(hits) and hits[0]["id"] == i)
            semantic += int(scores.argmax() == i and scores.max() >= .4)
        else:
            rejected += int(scores.max() < .4)
    print("top 1 lexical / model / total", lexical, semantic, len(CASES), "negatives rejected", rejected, len(NEGATIVE))
    print("p95 query ms", round(np.percentile(latency, 95), 1))
    start = time.perf_counter()
    for _ in range(30):
        encode([text * 8 for text, _ in CASES[:8]])
    print("240 synthetic saves seconds", round(time.perf_counter()-start, 2))
    print("additional resident MiB per process", round((proc.memory_info().rss-base)/2**20, 1))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
