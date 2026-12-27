"""Admitted, one-shot release lab worker."""

import argparse
import json
import os


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", required=True, action="store_true")
    parser.add_argument("--windows-ram-mib", required=True, type=int)
    parser.add_argument("--windows-disk-mib", required=True, type=int)
    parser.add_argument("--case", choices=[*"GHIJKLM", "all"], default="all")
    parser.add_argument("--seed", type=int, default=60)
    args = parser.parse_args()
    for var in (
        "OPENBLAS_NUM_THREADS",
        "OMP_NUM_THREADS",
        "MKL_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
    ):
        os.environ[var] = "1"
    from .lab import simulate

    for case in "GHIJKLM" if args.case == "all" else args.case:
        _, report = simulate(case, args.windows_ram_mib, args.windows_disk_mib, args.seed)
        print(json.dumps(report, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
