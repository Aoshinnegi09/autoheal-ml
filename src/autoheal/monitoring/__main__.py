"""One sequential CLI worker. No network or database."""

import argparse
import json
import os
from typing import cast


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", required=True, action="store_true")
    parser.add_argument("--windows-ram-mib", required=True, type=int)
    parser.add_argument("--windows-disk-mib", required=True, type=int)
    parser.add_argument("--case", choices=[*"ABCDEF", "all"], default="all")
    parser.add_argument("--seed", type=int, default=58)
    args = parser.parse_args()
    for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[k] = "1"
    from .engine import records
    from .recovery import admit
    from .simulation import Scenario, simulate

    for case in "ABCDEF" if args.case == "all" else args.case:
        admit(args.windows_ram_mib, args.windows_disk_mib)
        service, result = simulate(
            cast(Scenario, case), args.windows_ram_mib, args.windows_disk_mib, args.seed
        )
        with service.store.transaction() as rows:
            print(
                json.dumps(
                    dict(
                        result=result,
                        **{k: records(rows, k) for k in ("evaluation", "candidate", "transition")},
                    ),
                    allow_nan=False,
                ),
                flush=True,
            )


if __name__ == "__main__":
    main()
