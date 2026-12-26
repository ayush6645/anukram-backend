"""Downloads the sentiment model (about 300 MB), once. Run: python get_model.py"""

from hashlib import file_digest
from pathlib import Path

from httpx2 import stream

# twitter-xlm-roberta-base-sentiment by Cardiff NLP. Always this exact version.
SOURCE = (
    "https://huggingface.co/onnx-community/twitter-xlm-roberta-base-sentiment-ONNX"
    "/resolve/3112e85dea04f0019bf01282916588e3c9dd9bc8/"
)
FILES = {
    "onnx/model_quantized.onnx": "6c7c4e804129149d58eb1d11a576129f4270f46134dd074315b8aea05d178e20",
    "tokenizer.json": "b74659c780d49afad7a7b9799868f75cbd3014fb6c34956e85a793028d38094a",
}
FOLDER = Path(__file__).parent / "models" / "sentiment"


def is_right(file: Path, checksum: str) -> bool:
    if not file.exists():
        return False
    with file.open("rb") as content:
        return file_digest(content, "sha256").hexdigest() == checksum


FOLDER.mkdir(parents=True, exist_ok=True)
for address, checksum in FILES.items():
    file = FOLDER / Path(address).name
    if is_right(file, checksum):
        continue
    with stream("GET", SOURCE + address, follow_redirects=True) as answer, file.open("wb") as target:
        answer.raise_for_status()
        for part in answer.iter_bytes():
            target.write(part)
    if not is_right(file, checksum):
        file.unlink()
        raise SystemExit(f"{file.name} is not the file we expect. It was deleted.")
print("The sentiment model is ready.")
