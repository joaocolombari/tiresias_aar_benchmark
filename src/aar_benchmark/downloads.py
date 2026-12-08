from __future__ import annotations

import json
import logging
import sys
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from .models import BenchmarkConfig


LOGGER = logging.getLogger("aar_benchmark.downloads")
DownloadScope = Literal["smoke", "full"]

EARS_RELEASE = "https://github.com/facebookresearch/ears_dataset/releases/download/dataset"
EARS_REPOSITORY = "https://raw.githubusercontent.com/facebookresearch/ears_dataset/main"
MMHR_RECORD = "https://zenodo.org/records/3767044/files"
SMOKE_SPEAKERS = ("p001", "p002", "p100", "p101", "p102", "p103")
FULL_SPEAKERS = tuple(f"p{index:03d}" for index in range(1, 108))
SHORT_MMHR_FILES = ("KEMAR_s.sofa", "Head_s.sofa", "DADEC_s.sofa", "BKwHA_s.sofa")


@dataclass(frozen=True)
class DownloadAsset:
    name: str
    url: str
    destination: Path
    archive: bool = False


def _has_audio(path: Path) -> bool:
    return path.is_dir() and any(
        item.suffix.lower() in {".wav", ".flac"} for item in path.rglob("*") if item.is_file()
    )


def download_plan(config: BenchmarkConfig, scope: DownloadScope) -> list[DownloadAsset]:
    speakers = SMOKE_SPEAKERS if scope == "smoke" else FULL_SPEAKERS
    assets = [
        DownloadAsset(
            name=speaker,
            url=f"{EARS_RELEASE}/{speaker}.zip",
            destination=config.ears_root / ".downloads" / f"{speaker}.zip",
            archive=True,
        )
        for speaker in speakers
    ]
    assets.extend(
        [
            DownloadAsset(
                "speaker_statistics.json",
                f"{EARS_REPOSITORY}/speaker_statistics.json",
                config.ears_root / "speaker_statistics.json",
            ),
            DownloadAsset(
                "transcripts.json",
                f"{EARS_REPOSITORY}/transcripts.json",
                config.ears_root / "transcripts.json",
            ),
        ]
    )
    requested_sofa = config.mmhr_sofa.name
    if requested_sofa not in SHORT_MMHR_FILES:
        supported = ", ".join(SHORT_MMHR_FILES)
        raise ValueError(
            f"automatic MMHR-HRIR download requires one of: {supported}; "
            f"configured: {requested_sofa}"
        )
    # Smoke scope fetches the primary SOFA plus every SOFA the configured
    # HATS/microphone conditions use, so a multi-HATS run needs no manual copy.
    configured = [requested_sofa] + [
        hrir.sofa_path.name for hrir in config.spatial_envelope.hrir_configurations
        if hrir.sofa_path.name in SHORT_MMHR_FILES]
    sofa_names = tuple(dict.fromkeys(configured)) if scope == "smoke" else SHORT_MMHR_FILES
    for name in sofa_names:
        destination = config.mmhr_sofa.parent / name
        assets.append(
            DownloadAsset(
                name,
                f"{MMHR_RECORD}/{name}?download=1",
                destination,
            )
        )
    return assets


def _download_file(asset: DownloadAsset, overwrite: bool) -> Literal["downloaded", "skipped"]:
    destination = asset.destination
    if destination.is_file() and destination.stat().st_size > 0 and not overwrite:
        LOGGER.info("already present: %s", destination)
        return "skipped"

    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(f"{destination.name}.part")
    existing = partial.stat().st_size if partial.exists() and not overwrite else 0
    if overwrite:
        partial.unlink(missing_ok=True)
    headers = {"User-Agent": "tiresias-aar-benchmark/0.1"}
    if existing:
        headers["Range"] = f"bytes={existing}-"
    request = urllib.request.Request(asset.url, headers=headers)
    try:
        response = urllib.request.urlopen(request, timeout=60)
    except urllib.error.HTTPError as error:
        if existing and error.code == 416:
            partial.replace(destination)
            return "downloaded"
        raise RuntimeError(f"download failed for {asset.name}: HTTP {error.code}") from error
    except urllib.error.URLError as error:
        raise RuntimeError(f"download failed for {asset.name}: {error.reason}") from error
    with response:
        append = existing > 0 and getattr(response, "status", None) == 206
        if not append:
            existing = 0
        content_length = int(response.headers.get("Content-Length", "0"))
        total = existing + content_length if content_length else 0
        mode = "ab" if append else "wb"
        written = existing
        next_report = 0
        with partial.open(mode) as handle:
            while chunk := response.read(1024 * 1024):
                handle.write(chunk)
                written += len(chunk)
                if total:
                    percentage = int(100 * written / total)
                    if percentage >= next_report:
                        LOGGER.info("%s: %d%%", asset.name, min(percentage, 100))
                        next_report = percentage + 10
    partial.replace(destination)
    return "downloaded"


def _safe_extract(archive: Path, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    root = destination.resolve()
    with zipfile.ZipFile(archive) as handle:
        invalid = [
            member.filename
            for member in handle.infolist()
            if root not in (destination / member.filename).resolve().parents
        ]
        if invalid:
            raise ValueError(f"unsafe paths in {archive}: {invalid[:3]}")
        handle.extractall(destination)


def download_datasets(
    config: BenchmarkConfig,
    scope: DownloadScope,
    overwrite: bool = False,
) -> dict[str, object]:
    if scope not in {"smoke", "full"}:
        raise ValueError(f"unsupported download scope: {scope}")
    downloaded: list[str] = []
    skipped: list[str] = []
    config.ears_root.mkdir(parents=True, exist_ok=True)
    config.mmhr_sofa.parent.mkdir(parents=True, exist_ok=True)

    for asset in download_plan(config, scope):
        if asset.archive:
            speaker_dir = config.ears_root / asset.name
            if _has_audio(speaker_dir) and not overwrite:
                LOGGER.info("speaker already present: %s", speaker_dir)
                skipped.append(asset.name)
                continue
        status = _download_file(asset, overwrite)
        if asset.archive:
            _safe_extract(asset.destination, config.ears_root)
            if not _has_audio(config.ears_root / asset.name):
                raise RuntimeError(f"downloaded archive did not produce {asset.name}")
            asset.destination.unlink(missing_ok=True)
        (downloaded if status == "downloaded" else skipped).append(asset.name)

    downloads_dir = config.ears_root / ".downloads"
    if downloads_dir.is_dir() and not any(downloads_dir.iterdir()):
        downloads_dir.rmdir()
    summary: dict[str, object] = {
        "scope": scope,
        "ears_root": str(config.ears_root),
        "mmhr_directory": str(config.mmhr_sofa.parent),
        "downloaded": downloaded,
        "skipped": skipped,
    }
    LOGGER.info("dataset download complete: %s", json.dumps(summary, sort_keys=True))
    return summary


def offer_download(config: BenchmarkConfig, errors: list[str]) -> bool:
    missing_data = [error for error in errors if error.startswith(("EARS ", "MMHR-HRIR "))]
    if not missing_data:
        return False
    if not sys.stdin.isatty():
        return False
    print("\nRequired benchmark data are missing or incomplete:")
    for error in missing_data:
        print(f"  - {error}")
    print("\nDownload [s]moke data, [f]ull study data, or [n]othing?")
    print("  smoke: 6 EARS speakers + KEMAR_s.sofa")
    print("  full: 107 EARS speakers + four short MMHR-HRIR SOFA files (large download)")
    try:
        choice = input("Choice [s/f/n]: ").strip().lower()
    except EOFError:
        return False
    if choice in {"s", "smoke"}:
        download_datasets(config, "smoke")
        return True
    if choice in {"f", "full"}:
        confirmation = input("The full EARS corpus requires substantial disk space. Continue [y/N]? ").strip().lower()
        if confirmation in {"y", "yes"}:
            download_datasets(config, "full")
            return True
    return False
