"""Fresh cohort experiment. Run once per admitted process."""

import sys
from pathlib import Path
from time import perf_counter

import psutil

from autoheal.core.reproducibility import file_checksum, stable_id
from autoheal.features import DEFAULT, signature

from . import xgb
from .backend import Library, calibrate, train
from .cohort import cohort
from .comparison import recipes
from .experiment import save
from .holdout import LIMIT, capacity, report, sensitivity, split
from .metrics import select
from .research import GRID, Report, boost, guard, scores, truth
from .temporal import outer
from .uncertainty import cluster_interval

PLAN = "2f309dc10cd479adbe41d2ad33b7e077207bd0ee1d768765115cfd22d9424025"


def run(seed: int, folder: Path) -> Report:
    guard()
    plan = Path("docs/cpu-v1/protocol.md")
    if seed not in range(810, 814) or file_checksum(plan) != PLAN:
        raise ValueError("protocol")
    for line in plan.read_text().splitlines():
        if len(line) > 65 and line[64:66] == "  " and file_checksum(Path(line[66:])) != line[:64]:
            raise ValueError("source drift")
    xgb.cpu()
    folder.mkdir(exist_ok=False)
    n = 2000 if seed == 810 else 4000
    data, labels, gate = cohort(n, seed, guard)
    fold = outer(data)
    if gate["status"] != "PASS" or not fold.ready():
        raise ValueError("training gate")
    early, late = split(data.rows)
    y = truth(late)
    identity = dict(
        seed=seed,
        plan=PLAN,
        schema=signature(DEFAULT),
        dataset=data.manifest["digest"],
        code=file_checksum(Path(__file__)),
        backend=file_checksum(Path(xgb.__file__)),
    )
    models: Report = {}
    result: Report = dict(
        **identity,
        run=stable_id(identity),
        events=n,
        train=len(fold.train),
        train_pos=sum(truth(fold.train)),
        selection=len(early),
        selection_pos=sum(truth(early)),
        n=len(y),
        positives=sum(y),
        models=models,
        eligible=False,
        reason="Synthetic research only. No release approval.",
    )
    predictions = {}
    for name in (
        "logistic",
        "balanced",
        "forest",
        "boost",
        "weighted_boost",
        "xgb",
        "weighted_xgb",
    ):
        guard()
        start = perf_counter()
        if name.endswith("xgb"):
            raw = xgb.fit(fold, name.startswith("weighted"))
        elif name.endswith("boost"):
            raw = boost(fold, GRID[0 if name == "boost" else 4])
        else:
            trained = train(fold, DEFAULT, recipes()[name], "sklearn")
            if not isinstance(trained, Library):
                raise ValueError("backend")
            raw = trained
        if not raw.converged:
            raise ValueError("convergence")
        fit_s = perf_counter() - start
        start = perf_counter()
        calibrated = calibrate(raw, data)
        calibration_s = perf_counter() - start
        choice = select(early, scores(calibrated, early), LIMIT)
        start = perf_counter()
        s = scores(calibrated, late)
        ms = (perf_counter() - start) * 1000
        predictions[name] = s
        original = scores(raw, late)
        model_id = stable_id([result["run"], name])
        params = raw.pipeline[-1].get_params(deep=False)
        rec: Report = dict(
            id=model_id,
            config={k: v for k, v in params.items() if v is not None and k != "missing"},
            fit_s=fit_s,
            calibration_s=calibration_s,
            ms=ms,
            rss_mib=psutil.Process().memory_info().rss / 2**20,
            raw=report(late, original, 0.5),
            fixed=report(late, s, 0.5),
            choice=choice,
            selected=report(late, s, choice["threshold"]) if choice["status"] == "OK" else None,
            capacity={str(k): capacity(y, s, k) for k in (1, 5, 10, 20)},
        )
        if name.endswith("xgb"):
            rec["artifact"] = xgb.audit(raw, late, model_id, folder / (name + ".ubj"))
        if name == "logistic":
            closest = sorted(range(len(late)), key=lambda i: abs(original[i] - 0.5))[:2]
            result["examples"] = [
                sensitivity(raw, data.rows, labels, late[i].vector.sequence) for i in closest
            ]
        models[name] = rec
        save(folder / (name + ".json"), rec)
    result["paired"] = cluster_interval(
        late, predictions["xgb"], predictions["boost"], stage="threshold", draws=300, seed=seed
    )
    return result


if __name__ == "__main__":
    target = Path(sys.argv[2])
    save(target / "study.json", run(int(sys.argv[1]), target))
