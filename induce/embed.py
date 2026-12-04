"""Local sentence embeddings for H8: BAAI/bge-small-en-v1.5 (ONNX, CPU), pinned revision.

Only onnxruntime, tokenizers and numpy are needed (no PyTorch). Model files are
downloaded once into data/raw/models/; their SHA-256 prefixes are returned by
_fetch() so a results file can record exactly which weights were used.
Identical answers (after induce.data.norm_text) are embedded once.

Pooling follows the model card: CLS token, then L2 normalisation, so cosine
similarity is a dot product.
"""
import hashlib, os, urllib.request
import numpy as np

from .data import ROOT, CACHE, DATASET, norm_text

MODEL = "BAAI/bge-small-en-v1.5"
REVISION = "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"
FILES = ("onnx/model.onnx", "tokenizer.json")
MODEL_DIR = os.path.join(ROOT, "data", "raw", "models", "bge-small-en-v1.5", REVISION)
MAX_LEN = 64 if DATASET == "bes" else 256   # NHS and ANES   # BES: median 1 word, p95 5 words; NHS: p90 28 words, long tail
DIM = 384


def _fetch():
    os.makedirs(os.path.join(MODEL_DIR, "onnx"), exist_ok=True)
    for f in FILES:
        dst = os.path.join(MODEL_DIR, f)
        if not os.path.exists(dst):
            url = f"https://huggingface.co/{MODEL}/resolve/{REVISION}/{f}"
            urllib.request.urlretrieve(url, dst + ".part")
            os.replace(dst + ".part", dst)
    return {f: hashlib.sha256(open(os.path.join(MODEL_DIR, f), "rb").read()).hexdigest()[:16] for f in FILES}


class Embedder:
    def __init__(self):
        import onnxruntime as ort
        from tokenizers import Tokenizer
        self.hashes = _fetch()
        self.tok = Tokenizer.from_file(os.path.join(MODEL_DIR, "tokenizer.json"))
        self.tok.enable_truncation(MAX_LEN)
        self.tok.enable_padding(pad_id=0, pad_token="[PAD]")
        so = ort.SessionOptions()
        so.intra_op_num_threads = os.cpu_count() or 1
        self.sess = ort.InferenceSession(os.path.join(MODEL_DIR, "onnx", "model.onnx"), so,
                                         providers=["CPUExecutionProvider"])
        self.inputs = {i.name for i in self.sess.get_inputs()}

    def encode(self, texts, batch=256):
        out = np.empty((len(texts), DIM), dtype=np.float32)
        for s in range(0, len(texts), batch):
            enc = self.tok.encode_batch(texts[s:s + batch])
            feed = {"input_ids": np.array([e.ids for e in enc], dtype=np.int64),
                    "attention_mask": np.array([e.attention_mask for e in enc], dtype=np.int64)}
            if "token_type_ids" in self.inputs:
                feed["token_type_ids"] = np.zeros_like(feed["input_ids"])
            h = self.sess.run(None, feed)[0][:, 0, :]          # CLS
            out[s:s + batch] = h / np.linalg.norm(h, axis=1, keepdims=True)
        return out


def embed_answers(texts):
    """Embeddings for a list of answers, aligned to the input order. Unique normalised
    texts are embedded once and cached in data/raw/induce/emb_<revision>.npz."""
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, f"emb_{REVISION[:8]}.npz")
    keys = [norm_text(t) for t in texts]
    cache = {}
    if os.path.exists(path):
        z = np.load(path, allow_pickle=False)
        cache = dict(zip(z["keys"].tolist(), z["vecs"]))
    todo = sorted(set(keys) - set(cache))
    if todo:
        vecs = Embedder().encode(todo)
        cache.update(zip(todo, vecs))
        ks = sorted(cache)
        np.savez(path, keys=np.array(ks), vecs=np.stack([cache[k] for k in ks]))
    return np.stack([cache[k] for k in keys])
