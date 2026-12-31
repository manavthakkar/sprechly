"""Exact versions of everything Local TTS and the noun list download.

Files are checked against their SHA-256 and the tools are installed once into
their own folder, so a new release never changes a setup that works, and
starting a tool needs no internet. Raise a version here only after testing it.
"""
import errno
import os
import hashlib
import json
import shutil
import sys
import tarfile
import tempfile
import zipfile
from functools import lru_cache
from http.client import HTTPException
from pathlib import Path
from urllib.error import ContentTooShortError, URLError
from urllib.request import Request

from sprechly.text_processing import clean_text

# OSError includes URLError, SSLError and dropped connections; HTTPException
# covers a transfer cut off midway (IncompleteRead).
DOWNLOAD_ERRORS = (OSError, HTTPException)
NETWORK_ERRORS = (URLError, HTTPException)
# Another download cannot fix these. EPERM is left out: SSLError reuses its number.
_DISK_ERRNOS = {errno.ENOSPC, errno.EDQUOT, errno.EACCES, errno.EROFS}

# The first start took 2.5 minutes on a fresh Windows, which scans every new file.
LIBRETRANSLATE_START_SECONDS = 600 if os.name == "nt" else 180

# Argos refuses Python's default client name.
DOWNLOAD_HEADERS = {"User-Agent": "local-tts-setup/1.0"}

TOOL_PYTHON = "3.12"
# Also keeps the tools' own dependencies at the tested versions.
TOOL_EXCLUDE_NEWER = "2026-12-19T00:00:00Z"
# Installed package name: (version, command).
LOCAL_TOOLS = {
    "piper-tts": ("1.9.2", "piper"),
    "libretranslate": ("1.10.0", "libretranslate"),
    "sherpa-onnx": ("2.0.4", "sherpa-onnx-cli"),
}
# Packages a tool needs beside its own dependencies.
LOCAL_TOOL_EXTRAS = {"sherpa-onnx": ("numpy==2.5.5",)}

_PIPER_VOICES_URL = (
    "https://huggingface.co/rhasspy/piper-voices/resolve/"
    "f91ed70ea42ea6cd64ed84e69e1d005dade0b9d7/de/de_DE/thorsten"
)

# Sprechly's own copies, used only when the original download fails or is no
# longer the same file. They work once the repository is public.
_BACKUP_URL = "https://github.com/manavthakkar/sprechly/releases/download/models-v1"
# Downloads installs this voice when the chosen one cannot be downloaded.
FALLBACK_VOICE = "thorsten-medium"


def _thorsten_files(quality, model_sha256, config_sha256):
    url = f"{_PIPER_VOICES_URL}/{quality}/de_DE-thorsten-{quality}.onnx"
    return {
        "model": {"url": url, "sha256": model_sha256},
        "config": {"url": f"{url}.json", "sha256": config_sha256},
    }


THORSTEN_FILES = {
    "low": _thorsten_files(
        "low",
        "9ac27fad17cec5c1a791161976a64f026f16fc058b400b1fea62565b8b2cf375",
        "df38e892ed949f62d0c40978bc666de0b341c5f7921840ae7c72f4df8e8ffa05",
    ),
    "medium": _thorsten_files(
        "medium",
        "fd270eb3d1ebf91d763f8a0f949b1b1bebdfefaea18c3aaf8577dd34536e064f",
        "e5bb7410dcbbcc0be6f4544f6bc66612b315ab5cb3099ec44bb46d860bc7cca9",
    ),
    "high": _thorsten_files(
        "high",
        "9df1c43c61149ef9b39e618e2b861fbe41e1fcea9390b2dac62e8761573ea4f1",
        "6de734444e4c3f9e33b7ebe2746dbc19b71e85f613e79c65acf623200b99a76a",
    ),
}
for _file in THORSTEN_FILES["medium"].values():
    _file["backup_url"] = f"{_BACKUP_URL}/{_file['url'].rsplit('/', 1)[-1]}"

TRANSLATION_MODEL = {
    "url": "https://argos-net.com/v1/translate-de_en-1_3.argosmodel",
    "backup_url": f"{_BACKUP_URL}/translate-de_en-1_3.argosmodel",
    "sha256": "becc2b0011f8249fcb89be9ecb75ba0d876b1fab93c28ee6ff0420936897d637",
}
# Splits German text into sentences before translation.
SENTENCE_MODEL = {
    "url": "https://github.com/LibreTranslate/MiniSBD/releases/download/v0.0.1/de.onnx",
    "sha256": "00320fe47a79269bf4a85b4e3aa9a4b367fcc2528af23aa41cbad0203b35d1e7",
}

_SHERPA_MODELS_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download"
# Archives for the sherpa-onnx tool. `files` are needed, `notices` are kept when present.
SPEECH_MODELS = {
    # Recognises 25 languages. NVIDIA, CC BY 4.0.
    "parakeet-v3": {
        "url": f"{_SHERPA_MODELS_URL}/asr-models/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8.tar.bz2",
        "sha256": "45894326b0394a80b928be7f80dad937e94275acd0ebbd8de356c95f4d539f9d",
        "files": ("encoder.int8.onnx", "encoder.int8.weights", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt"),
        "notices": ("README.md", "LICENSE"),
    },
    # German only, for slower computers. NVIDIA, CC BY 4.0.
    "german-small": {
        "url": f"{_SHERPA_MODELS_URL}/asr-models/"
               "sherpa-onnx-nemo-transducer-stt_de_fastconformer_hybrid_large_pc-int8.tar.bz2",
        "sha256": "73b3cce9f94a19fc04bc54b55abd576b622e3925a84ddd554a95e5984bc11677",
        "files": ("encoder.int8.onnx", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt"),
        "notices": ("README.md", "LICENSE"),
    },
    # Speaks with several voices. Supertone, OpenRAIL-M (only its sample code is MIT).
    "supertonic-3": {
        "url": f"{_SHERPA_MODELS_URL}/tts-models/sherpa-onnx-supertonic-3-tts-int8-2026-05-11.tar.bz2",
        "sha256": "82fa96f91c4ef8abaae3a14a3f4153facf88bed821d1f7331cec2700f432c427",
        "files": ("duration_predictor.int8.onnx", "text_encoder.int8.onnx", "vector_estimator.int8.onnx",
                  "vocoder.int8.onnx", "tts.json", "unicode_indexer.bin", "voice.bin"),
        "notices": ("README.md", "LICENSE"),
    },
}
SPEECH_MODEL_RECEIPT = "installed.json"
# Best first. The learner can switch to the small one on a slower computer.
RECOGNITION_MODELS = ("parakeet-v3", "german-small")


# Status polling and audio playback should only hash a large model when it changes.
@lru_cache(maxsize=16)
def _file_sha256(path, signature):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while chunk := source.read(256 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def file_ready(path, sha256=""):
    try:
        if not path.is_file():
            return False
        stat = path.stat()
        signature = (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)
        return stat.st_size > 0 and (not sha256 or _file_sha256(path, signature) == sha256)
    except FileNotFoundError:
        return False


def _network_call(call, *args, **kwargs):
    # Only failures opening or reading the response can warrant another download.
    try:
        return call(*args, **kwargs)
    except OSError as exc:
        if isinstance(exc, URLError) or exc.errno in _DISK_ERRNOS:
            raise
        raise URLError(exc) from exc


def download_file(url, target, *, opener, sha256="", backup_url="", progress=None):
    target = Path(target)
    if file_ready(target, sha256):
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        _download(url, target, opener, sha256, progress)
    except NETWORK_ERRORS as exc:
        if not backup_url:
            raise
        print(f"Could not download {url}: {exc}. Trying {backup_url}", file=sys.stderr)
        _download(backup_url, target, opener, sha256, progress)


def _download(url, target, opener, sha256, progress):
    if progress:
        progress(0, 0)
    else:
        print(f"Downloading {target.name}...")
    digest = hashlib.sha256()
    output = tempfile.NamedTemporaryFile("wb", delete=False, dir=target.parent,
                                         prefix=f"{target.name}.", suffix=".download")
    temp_path = Path(output.name)
    try:
        with output, _network_call(opener, Request(url, headers=DOWNLOAD_HEADERS), timeout=180) as response:
            try:
                total = int(response.headers.get("Content-Length") or 0)
            except ValueError:
                total = 0
            downloaded = 0
            while chunk := _network_call(response.read, 256 * 1024):
                output.write(chunk)
                digest.update(chunk)
                downloaded += len(chunk)
                if progress:
                    progress(downloaded, total)
            if downloaded < total:
                raise ContentTooShortError(
                    f"retrieval incomplete: got only {downloaded} out of {total} bytes", temp_path,
                )
        if sha256 and digest.hexdigest() != sha256:
            raise URLError(f"{url} is not the expected file (SHA-256 {digest.hexdigest()})")
        temp_path.replace(target)
    finally:
        temp_path.unlink(missing_ok=True)


def tool_install_command(uv, package):
    version, _command = LOCAL_TOOLS[package]
    extras = [argument for extra in LOCAL_TOOL_EXTRAS.get(package, ()) for argument in ("--with", extra)]
    return [
        uv, "tool", "install", "--force",
        "--python", TOOL_PYTHON,
        "--exclude-newer", TOOL_EXCLUDE_NEWER,
        *extras,
        f"{package}=={version}",
    ]


def tool_is_current(package, tools_dir):
    """Whether uv finished installing the pinned version into tools_dir."""
    version, _command = LOCAL_TOOLS[package]
    try:
        receipt = (Path(tools_dir) / package / "uv-receipt.toml").read_text(encoding="utf-8")
    except OSError:
        return False
    return f'specifier = "=={version}"' in receipt


def tool_command_path(package, provider_dir):
    return Path(provider_dir) / "bin" / LOCAL_TOOLS[package][1]


def tool_python_path(package, tools_dir):
    python = "Scripts/python.exe" if os.name == "nt" else "bin/python"
    return Path(tools_dir) / package / python


def speech_model_ready(folder, name):
    folder = Path(folder)
    try:
        receipt = json.loads((folder / SPEECH_MODEL_RECEIPT).read_text(encoding="utf-8"))
        sizes = receipt["files"]
        return receipt["sha256"] == SPEECH_MODELS[name]["sha256"] and all(
            (folder / file).stat().st_size == sizes[file] for file in SPEECH_MODELS[name]["files"]
        )
    except (OSError, ValueError, KeyError, TypeError):
        return False


def unpack_speech_model(archive_path, folder, name):
    folder = Path(folder)
    model = SPEECH_MODELS[name]
    wanted = {*model["files"], *model["notices"]}
    folder.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=str(folder.parent), prefix="unpack-") as staging:
        unpacked = Path(staging) / name
        unpacked.mkdir()
        sizes = {}
        with tarfile.open(archive_path, "r:bz2") as archive:
            for entry in archive:
                file = entry.name.rsplit("/", 1)[-1]
                # Only known names are written, as plain files, so no path or link in the archive matters.
                if not entry.isfile() or file not in wanted or file in sizes:
                    continue
                with archive.extractfile(entry) as source, (unpacked / file).open("wb") as target:
                    shutil.copyfileobj(source, target, 1024 * 1024)
                sizes[file] = entry.size
        missing = [file for file in model["files"] if file not in sizes]
        if missing:
            raise URLError(f"{model['url']} does not contain {', '.join(missing)}")
        (unpacked / SPEECH_MODEL_RECEIPT).write_text(
            json.dumps({"sha256": model["sha256"], "files": sizes}), encoding="utf-8",
        )
        if folder.exists():
            shutil.rmtree(folder)
        unpacked.replace(folder)


def sentence_model_path(libretranslate_dir):
    return Path(libretranslate_dir) / "argos-translate" / "minisbd" / "de.onnx"


def argos_metadata_matches_translation(metadata, source_language, target_language):
    if not isinstance(metadata, dict):
        return False
    from_codes = {clean_text(metadata.get("from_code")).lower()}
    to_codes = {clean_text(metadata.get("to_code")).lower()}
    from_codes.update(clean_text(code).lower() for code in metadata.get("from_codes", []) if clean_text(code))
    to_codes.update(clean_text(code).lower() for code in metadata.get("to_codes", []) if clean_text(code))
    return source_language in from_codes and target_language in to_codes


def installed_argos_translation_package(packages_dir, source_language="de", target_language="en"):
    package_dir = Path(packages_dir)
    if not package_dir.is_dir():
        return None
    for metadata_path in sorted(package_dir.rglob("metadata.json")):
        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if argos_metadata_matches_translation(metadata, source_language, target_language):
            folder = metadata_path.parent
            model = folder / "model"
            if not all(file_ready(model / name) for name in ("model.bin", "config.json", "shared_vocabulary.json")):
                continue
            if not (file_ready(folder / "sentencepiece.model") or file_ready(folder / "bpe.model")):
                continue
            return {
                "path": str(metadata_path.parent),
                "version": clean_text(metadata.get("package_version")),
                "from_code": clean_text(metadata.get("from_code")) or source_language,
                "to_code": clean_text(metadata.get("to_code")) or target_language,
            }
    return None


def unpack_translation_model(archive_path, packages_dir, libretranslate_dir):
    packages = Path(packages_dir)
    packages.mkdir(parents=True, exist_ok=True)
    # Unpacked aside first: a half-written model must not look installed.
    with tempfile.TemporaryDirectory(dir=str(packages.parent), prefix="unpack-") as staging:
        with zipfile.ZipFile(archive_path) as archive:
            archive.extractall(staging)
        for source in Path(staging).iterdir():
            target = packages / source.name
            if target.exists():
                shutil.rmtree(target)
            source.replace(target)
    write_empty_model_list(libretranslate_dir)


def write_empty_model_list(libretranslate_dir):
    """LibreTranslate looks for more models while fewer than two are installed.
    With an empty list it finds none and starts with the one it has."""
    index = Path(libretranslate_dir) / "argos-translate" / "index.json"
    index.parent.mkdir(parents=True, exist_ok=True)
    index.write_text("[]", encoding="utf-8")


def libretranslate_command(command_path, host, port):
    return [
        str(command_path),
        "--host", host,
        "--port", str(port),
        "--load-only", "de,en",
        "--disable-web-ui",
    ]
