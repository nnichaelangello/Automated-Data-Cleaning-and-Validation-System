import argparse
import csv
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

import yaml

from src.profiling.metadata import DEFAULT_CONFIG, extract_metadata, load_config


def write_report(path, report):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", dir=path.parent, encoding="utf-8", delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(report, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        temporary.replace(path)
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description="Ekstraksi metadata kolom CSV.")
    parser.add_argument("--input", type=Path, required=True, help="Lokasi dataset CSV")
    parser.add_argument("--output", type=Path, default=Path("outputs"), help="Folder laporan")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="Konfigurasi YAML")
    parser.add_argument("--delimiter", default=",", help="Pemisah kolom CSV")
    args = parser.parse_args()
    target = args.output / "metadata_report.json"
    try:
        if target.resolve() in (args.input.resolve(), args.config.resolve()):
            raise ValueError("Lokasi laporan bertabrakan dengan file masukan.")
        report = extract_metadata(args.input, load_config(args.config), args.delimiter)
        write_report(target, report)
    except (OSError, ValueError, csv.Error, yaml.YAMLError) as error:
        parser.exit(2, f"Gagal: {error}\n")
    print(target)


if __name__ == "__main__":
    main()
