import os
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from threading import Lock

from config import ROOT

MODEL = ROOT / "models" / "sentiment"  # get_model.py puts it there
FEELINGS = ("negative", "neutral", "positive")  # in the order of the model
LONGEST = 512  # the model cannot read more; the rest is cut

one_at_a_time = Lock()


def judge(comment: str) -> str:
    """Runs the model in a process of its own. It needs 800 MB for some seconds, and gives all of it back."""
    with one_at_a_time, ProcessPoolExecutor(1, mp_context=get_context("spawn")) as process:
        return process.submit(run_model, comment).result()


def run_model(comment: str) -> str:
    os.environ["ORT_DISABLE_TELEMETRY"] = "1"  # onnxruntime sends nothing to Microsoft
    # Imported here, so that only the short process loads them.
    import numpy
    from onnxruntime import InferenceSession
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(MODEL / "tokenizer.json"))
    tokenizer.enable_truncation(LONGEST)
    words = numpy.array([tokenizer.encode(comment).ids], dtype=numpy.int64)
    model = InferenceSession(MODEL / "model_quantized.onnx", providers=["CPUExecutionProvider"])
    [scores] = model.run(None, {"input_ids": words, "attention_mask": numpy.ones_like(words)})
    return FEELINGS[scores[0].argmax()]
