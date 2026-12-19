#!/usr/bin/env python3
import argparse
import hashlib
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.error import ContentTooShortError, URLError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sprechly import local_downloads  # noqa: E402

PROVIDER_DIR = ROOT / ".data" / "local-providers"
def parse_args():
    parser = argparse.ArgumentParser(
        description="Run Sprechly with local LibreTranslate and Thorsten Piper TTS.",
    )
    parser.add_argument("--host", default="127.0.0.1", help="Sprechly host. Default: 127.0.0.1")
    parser.add_argument("--port", type=int, default=8025, help="Sprechly port. Default: 8025")
    parser.add_argument(
        "--libretranslate-port",
        type=int,
        default=5035,
        help="LibreTranslate port. Default: 5035",
    )
    parser.add_argument(
        "--quality",
        choices=sorted(local_downloads.THORSTEN_FILES),
        default="medium",
        help="Thorsten Piper voice quality to install and expose. Default: medium",
    )
    parser.add_argument(
        "--provider-dir",
        type=Path,
        default=PROVIDER_DIR,
        help="Directory for downloaded provider files. Default: .data/local-providers",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=None,
        help="Optional Sprechly data directory. Defaults to normal Sprechly behavior.",
    )
    return parser.parse_args()


def require_uv():
    uv = shutil.which("uv")
    if not uv:
        raise RuntimeError("uv is required. Install uv or put it on PATH before running this helper.")
    return uv


def provider_tool_env(provider_dir):
    uv_cache_dir = provider_dir / "uv-cache"
    uv_tool_dir = provider_dir / "uv-tools"
    libretranslate_dir = provider_dir / "libretranslate"
    libretranslate_models_dir = libretranslate_dir / "packages"
    libretranslate_cache_dir = libretranslate_dir / "cache"
    libretranslate_config_dir = libretranslate_dir / "config"
    for path in (
        uv_cache_dir,
        uv_tool_dir,
        libretranslate_dir,
        libretranslate_models_dir,
        libretranslate_cache_dir,
        libretranslate_config_dir,
    ):
        path.mkdir(parents=True, exist_ok=True)
    return {
        **os.environ,
        "UV_CACHE_DIR": str(uv_cache_dir),
        "UV_TOOL_DIR": str(uv_tool_dir),
        "UV_TOOL_BIN_DIR": str(provider_dir / "bin"),
        "ARGOS_PACKAGE_INDEX": "http://127.0.0.1:9/",
        "ARGOS_PACKAGES_DIR": str(libretranslate_models_dir),
        "XDG_DATA_HOME": str(libretranslate_dir),
        "XDG_CACHE_HOME": str(libretranslate_cache_dir),
        "XDG_CONFIG_HOME": str(libretranslate_config_dir),
    }


def download_if_missing(url, path, sha256="", backup_url=""):
    if path.is_file() and path.stat().st_size > 0:
        return
    if backup_url:
        try:
            return download_if_missing(url, path, sha256)
        except local_downloads.DOWNLOAD_ERRORS as exc:
            print(f"Could not download {url}: {exc}. Trying {backup_url}")
            url = backup_url
    path.parent.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {path.name}...")
    temp_path = None
    digest = hashlib.sha256()
    try:
        with tempfile.NamedTemporaryFile("wb", delete=False, dir=str(path.parent), prefix=f"{path.name}.", suffix=".download") as temp_file:
            temp_path = Path(temp_file.name)
            with urlopen(Request(url, headers=local_downloads.DOWNLOAD_HEADERS), timeout=180) as response:
                expected_header = response.headers.get("Content-Length")
                try:
                    expected_size = int(expected_header) if expected_header else None
                except ValueError:
                    expected_size = None
                downloaded = 0
                while True:
                    chunk = response.read(1024 * 256)
                    if not chunk:
                        break
                    temp_file.write(chunk)
                    digest.update(chunk)
                    downloaded += len(chunk)
                if expected_size is not None and downloaded < expected_size:
                    raise ContentTooShortError(
                        f"retrieval incomplete: got only {downloaded} out of {expected_size} bytes",
                        temp_path,
                    )
        if sha256 and digest.hexdigest() != sha256:
            raise URLError(f"{url} is not the expected file (SHA-256 {digest.hexdigest()})")
        temp_path.replace(path)
    except Exception:
        if temp_path is not None:
            try:
                temp_path.unlink()
            except FileNotFoundError:
                pass
        raise


def install_tool(package, provider_dir, uv):
    command = local_downloads.tool_command_path(package, provider_dir)
    # which() also finds the .exe that uv creates on Windows.
    if not (local_downloads.tool_is_current(package, provider_dir / "uv-tools") and shutil.which(str(command))):
        subprocess.run(
            local_downloads.tool_install_command(uv, package),
            env=provider_tool_env(provider_dir),
            check=True,
        )
    return command


def install_translation_model(provider_dir):
    libretranslate_dir = provider_dir / "libretranslate"
    sentence_model = local_downloads.SENTENCE_MODEL
    download_if_missing(
        sentence_model["url"], local_downloads.sentence_model_path(libretranslate_dir), sentence_model["sha256"],
    )
    packages_dir = libretranslate_dir / "packages"
    if any(packages_dir.glob("translate-de_en-*/metadata.json")):
        return
    archive = libretranslate_dir / "translation-model.argosmodel"
    model = local_downloads.TRANSLATION_MODEL
    download_if_missing(model["url"], archive, model["sha256"], model["backup_url"])
    local_downloads.unpack_translation_model(archive, packages_dir, libretranslate_dir)
    archive.unlink()


def wait_for_libretranslate(port, timeout_seconds=180):
    deadline = time.monotonic() + timeout_seconds
    url = f"http://127.0.0.1:{port}/languages"
    while time.monotonic() < deadline:
        try:
            with urlopen(url, timeout=2) as response:
                if response.status == 200:
                    return
        except URLError:
            time.sleep(1)
    raise RuntimeError(f"LibreTranslate did not become ready at {url}.")


def terminate_process(process, timeout_seconds=10):
    if process.poll() is None:
        process.terminate()
    try:
        process.wait(timeout=timeout_seconds)
    except subprocess.TimeoutExpired:
        process.kill()
        try:
            process.wait(timeout=timeout_seconds)
        except subprocess.TimeoutExpired:
            pass


def start_libretranslate(provider_dir, command, port):
    env = provider_tool_env(provider_dir)
    local_downloads.write_empty_model_list(provider_dir / "libretranslate")
    process = subprocess.Popen(
        local_downloads.libretranslate_command(command, "127.0.0.1", port),
        cwd=str(ROOT),
        env=env,
    )
    try:
        wait_for_libretranslate(port)
    except Exception:
        terminate_process(process)
        raise
    return process


def run_server(args, piper_bin, model_path, libretranslate_process):
    voice = f"thorsten-{args.quality}"
    env = {
        **os.environ,
        "SPRECHLY_LIBRETRANSLATE_URL": f"http://127.0.0.1:{args.libretranslate_port}",
        "SPRECHLY_THORSTEN_PIPER_BIN": str(piper_bin),
        "SPRECHLY_THORSTEN_PIPER_MODEL": str(model_path),
        f"SPRECHLY_THORSTEN_PIPER_MODEL_{args.quality.upper()}": str(model_path),
        "SPRECHLY_THORSTEN_VOICE": voice,
        "SPRECHLY_THORSTEN_VOICE_OPTIONS": voice,
    }
    if args.data_dir is not None:
        env["SPRECHLY_DATA_DIR"] = str(args.data_dir.expanduser())

    server = subprocess.Popen(
        [
            sys.executable,
            "server.py",
            "--host",
            args.host,
            "--port",
            str(args.port),
        ],
        cwd=str(ROOT),
        env=env,
    )

    def stop_children(_signum=None, _frame=None):
        for process in (server, libretranslate_process):
            if process.poll() is None:
                process.terminate()

    signal.signal(signal.SIGINT, stop_children)
    signal.signal(signal.SIGTERM, stop_children)
    print(f"Sprechly: http://{args.host}:{args.port}")
    print(f"LibreTranslate: http://127.0.0.1:{args.libretranslate_port}")
    try:
        return server.wait()
    finally:
        stop_children()
        for process in (server, libretranslate_process):
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()


def main():
    args = parse_args()
    uv = require_uv()
    provider_dir = args.provider_dir.expanduser().resolve()
    model_paths = local_downloads.THORSTEN_FILES[args.quality]
    model_path = provider_dir / "thorsten" / f"de_DE-thorsten-{args.quality}.onnx"
    config_path = provider_dir / "thorsten" / f"de_DE-thorsten-{args.quality}.onnx.json"

    for file, path in ((model_paths["model"], model_path), (model_paths["config"], config_path)):
        download_if_missing(file["url"], path, file["sha256"], file.get("backup_url", ""))
    install_translation_model(provider_dir)
    piper_bin = install_tool("piper-tts", provider_dir, uv)
    libretranslate = install_tool("libretranslate", provider_dir, uv)
    libretranslate_process = start_libretranslate(provider_dir, libretranslate, args.libretranslate_port)
    raise SystemExit(run_server(args, piper_bin, model_path, libretranslate_process))


if __name__ == "__main__":
    main()
