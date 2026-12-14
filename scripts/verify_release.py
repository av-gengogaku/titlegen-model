import argparse
import hashlib
import json
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import time
from urllib.error import URLError
from urllib.request import Request, urlopen
import zipfile


def download_release(repo, release_id, directory):
    endpoint = f"repos/{repo}/releases/{release_id}"
    response = subprocess.check_output(["gh", "api", endpoint])
    release = json.loads(response)
    assets = {asset["name"]: asset["id"] for asset in release["assets"]}

    def download(name):
        path = directory / name
        with path.open("wb") as output:
            subprocess.run(
                ["gh", "api", "-H", "Accept: application/octet-stream",
                 f"repos/{repo}/releases/assets/{assets[name]}"],
                stdout=output, check=True,
            )
        print(f"Downloaded {name} ({path.stat().st_size:,} bytes)", flush=True)

    download("manifest.json")
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    if release["tag_name"] != f"v{manifest['model_version']}":
        raise ValueError("Release and manifest versions differ")
    for entry in manifest["parts"]:
        download(entry["name"])
    download(manifest["runtime"]["file_name"])


def verify_file(path, size, sha256):
    if path.stat().st_size != size:
        raise ValueError(f"Size mismatch: {path.name}")
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != sha256:
        raise ValueError(f"SHA-256 mismatch: {path.name}")
    print(f"Verified {path.name}: {digest}", flush=True)


def verify_server(executable, model, directory):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    base_url = f"http://127.0.0.1:{port}"
    arguments = [
        str(executable), "--model", str(model), "--host", "127.0.0.1",
        "--port", str(port), "--n-gpu-layers", "0", "--ctx-size", "256",
        "--threads", "2",
    ]
    log_path = directory / "llama-server.log"
    try:
        with log_path.open("wb") as log, subprocess.Popen(
            arguments, cwd=executable.parent, stdout=log, stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW,
        ) as server:
            try:
                deadline = time.monotonic() + 180
                while time.monotonic() < deadline:
                    if server.poll() is not None:
                        raise RuntimeError(f"llama-server exited with code {server.returncode}")
                    try:
                        with urlopen(f"{base_url}/health", timeout=3) as response:
                            if json.load(response)["status"] == "ok":
                                break
                    except (URLError, TimeoutError):
                        time.sleep(1)
                else:
                    raise TimeoutError("llama-server did not become ready")
                print("llama-server /health: OK", flush=True)
                payload = json.dumps({
                    "prompt": "ジャンル: 指定なし / 長さ: 40字まで\nタイトル:",
                    "temperature": 0.9,
                    "top_p": 0.95,
                    "n_predict": 120,
                    "seed": 42,
                }).encode("utf-8")
                request = Request(f"{base_url}/completion", data=payload,
                                  headers={"Content-Type": "application/json"})
                with urlopen(request, timeout=90) as response:
                    if not json.load(response)["content"].strip():
                        raise ValueError("llama-server returned an empty completion")
                print("llama-server /completion: OK", flush=True)
            finally:
                if server.poll() is None:
                    server.terminate()
                server.wait(timeout=15)
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                raise RuntimeError("llama-server port is still open after shutdown")
        print("llama-server process exited and the port was closed", flush=True)
    except Exception:
        print(log_path.read_text(encoding="utf-8", errors="replace"))
        raise


def verify_release(assets, directory):
    manifest = json.loads((assets / "manifest.json").read_text(encoding="utf-8"))
    join_and_extract_bytes = manifest["total_size"] + manifest["runtime"]["unpacked_size"]
    if shutil.disk_usage(directory).free < join_and_extract_bytes:
        raise RuntimeError("Insufficient free space to join the model and extract the runtime")
    model = directory / manifest["file_name"]
    with model.open("xb") as joined:
        for part in manifest["parts"]:
            path = assets / part["name"]
            verify_file(path, part["size"], part["sha256"])
            with path.open("rb") as stream:
                shutil.copyfileobj(stream, joined, length=8 * 1024 * 1024)
    verify_file(model, manifest["total_size"], manifest["total_sha256"])
    runtime = manifest["runtime"]
    archive_path = assets / runtime["file_name"]
    verify_file(archive_path, runtime["size"], runtime["sha256"])
    runtime_directory = directory / "runtime"
    with zipfile.ZipFile(archive_path) as archive:
        archive.extractall(runtime_directory)
    verify_server(runtime_directory / runtime["entry_point"], model, directory)


def main():
    parser = argparse.ArgumentParser()
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--assets", type=Path)
    source.add_argument("--release-id", type=int)
    parser.add_argument("--repo")
    args = parser.parse_args()
    if args.release_id is not None and not args.repo:
        parser.error("--repo is required with --release-id")
    with tempfile.TemporaryDirectory(prefix="titlegen-release-") as temporary:
        directory = Path(temporary)
        assets = args.assets
        if assets is None:
            if shutil.disk_usage(directory).free < 8 * 1024**3:
                raise RuntimeError("At least 8 GiB of free disk space is required")
            assets = directory / "downloads"
            assets.mkdir()
            download_release(args.repo, args.release_id, assets)
        verify_release(assets, directory)


if __name__ == "__main__":
    main()
