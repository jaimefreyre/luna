"""Install verified Vosk models from Alpha Cephei or a local ZIP directory."""
from pathlib import Path
import hashlib
import shutil
import sys
import tempfile
import urllib.request
import zipfile

MODELS = {
    "vosk-model-small-es-0.42": ("vosk.zip", "09b239888f633ef2f0b4e09736e3d9936acfd810bc65d53fad45261762c6511f"),
    "vosk-model-small-en-us-0.15": ("vosk-en.zip", "30f26242c4eb449f948e42cb302dd7a686cb29a3423a8367f99ff41780942498"),
}


def install(folder, source=None):
    folder.mkdir(exist_ok=True)
    for name, (filename, digest) in MODELS.items():
        target = folder / name
        if target.exists():
            print("Ya existe", target)
            continue
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            archive = Path(tmp) / filename
            if source:
                shutil.copyfile(source / filename, archive)
            else:
                urllib.request.urlretrieve(
                    f"https://alphacephei.com/vosk/models/{name}.zip", archive
                )
            with archive.open("rb") as data:
                if hashlib.file_digest(data, "sha256").hexdigest() != digest:
                    raise ValueError(f"SHA-256 incorrecto para {name}")
            with zipfile.ZipFile(archive) as z:
                z.extractall(tmp)
            (Path(tmp) / name).rename(target)
            print("Instalado", name)


if __name__ == "__main__":
    install(Path(__file__).resolve().parent / ".models",
            Path(sys.argv[1]) if len(sys.argv) > 1 else None)
