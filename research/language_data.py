"""Install the English tagger from a pinned, JSON-only NLTK data archive."""
from hashlib import sha256
from io import BytesIO
from urllib.request import urlopen
from zipfile import ZipFile

from . import data_dir

TAGGER = "averaged_perceptron_tagger_eng"
URL = f"https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/taggers/{TAGGER}.zip"
SHA = "6025f530624335c67d6547d44757b357b4e79bae030a0383e9887a92c1718f0b"


def install(folder):
    dest = folder / "nltk" / "taggers" / TAGGER
    with urlopen(URL, timeout=45) as response:
        archive = response.read(2_000_000)
    if sha256(archive).hexdigest() != SHA:
        raise ValueError("Unexpected tagger version")
    dest.mkdir(exist_ok=True, parents=True)
    with ZipFile(BytesIO(archive)) as z:
        for key in ("weights", "tagdict", "classes"):
            name = f"{TAGGER}.{key}.json"
            (dest / name).write_bytes(z.read(f"{TAGGER}/{name}"))


if __name__ == "__main__":
    install(data_dir())
