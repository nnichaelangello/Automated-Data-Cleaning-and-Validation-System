import argparse
import csv
from pathlib import Path

import yaml

from src.orchestrator.runner import run_pipeline
from src.profiling.metadata import DEFAULT_CONFIG


def main():
    parser = argparse.ArgumentParser(
        description="Profiling, cleaning dan validasi dataset CSV."
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--input", type=Path, help="Lokasi dataset CSV")
    mode.add_argument("--studio", action="store_true", help="Jalankan antarmuka lokal")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument(
        "--output", type=Path, default=Path("outputs"), help="Folder hasil"
    )
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--delimiter", default=",")
    parser.add_argument(
        "--imputation", choices=("median", "mean", "most_frequent", "knn", "iterative")
    )
    parser.add_argument(
        "--baseline", type=Path, help="Profil sebelumnya untuk deteksi drift"
    )
    parser.add_argument("--with-llm-summary", action="store_true")
    args = parser.parse_args()
    try:
        if args.studio:
            from src.orchestrator.studio import serve

            serve(args.port, args.config)
            return
        run_pipeline(
            args.input,
            args.output,
            args.config,
            args.delimiter,
            args.imputation,
            args.with_llm_summary,
            args.baseline,
        )
    except (OSError, ValueError, csv.Error, yaml.YAMLError) as error:
        parser.exit(2, f"Gagal: {error}\n")
    print(args.output / "validation_report.json")


if __name__ == "__main__":
    main()
