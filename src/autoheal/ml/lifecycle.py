"""Evidence-only lifecycle. No deployment or routing authority."""

from enum import StrEnum

from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from autoheal.core.reproducibility import stable_id
from autoheal.db.ingest import now
from autoheal.db.ledger import DatasetRow, TransitionRow
from autoheal.ingestion import Contract


class State(StrEnum):
    TRAINED = "TRAINED"
    EVALUATED = "EVALUATED"
    REJECTED = "REJECTED"
    CANDIDATE = "CANDIDATE"
    APPROVED = "APPROVED"
    DEPLOYED = "DEPLOYED"
    RETIRED = "RETIRED"
    ROLLED_BACK = "ROLLED_BACK"


NEXT = {
    State.TRAINED: {State.EVALUATED, State.REJECTED},
    State.EVALUATED: {State.CANDIDATE, State.REJECTED},
    State.CANDIDATE: {State.APPROVED, State.REJECTED},
    State.APPROVED: {State.DEPLOYED, State.REJECTED},
    State.DEPLOYED: {State.ROLLED_BACK, State.RETIRED},
    State.ROLLED_BACK: {State.RETIRED},
}


class Evidence(Contract):
    samples: int = Field(default=0, ge=0)
    positives: int = Field(default=0, ge=0)
    converged: bool = False
    leakage_free: bool = False
    checksum_valid: bool = False
    schema_compatible: bool = False
    quality_passed: bool = False
    cost_acceptable: bool = False
    calibration_supported: bool = False
    independent_passed: bool = False
    approval: bool = False

    def reasons(self) -> list[str]:
        checks = dict(
            insufficient_support=self.samples >= 100 and self.samples - self.positives >= 5,
            insufficient_positives=self.positives >= 5,
            nonconvergence=self.converged,
            leakage=self.leakage_free,
            invalid_checksum=self.checksum_valid,
            incompatible_schema=self.schema_compatible,
            quality=self.quality_passed,
            cost=self.cost_acceptable,
            calibration=self.calibration_supported,
            independent_evaluation=self.independent_passed,
            missing_approval=self.approval,
        )
        return [k for k, v in checks.items() if not v]


def transition(current: State, target: State, evidence: Evidence) -> None:
    if target not in NEXT.get(current, set()):
        raise ValueError("invalid transition")
    if target in (State.APPROVED, State.DEPLOYED):
        raise ValueError("external release authority required")
    if target == State.CANDIDATE and set(evidence.reasons()) - {"missing_approval"}:
        raise ValueError("insufficient evidence")


def record(
    s: Session, dataset: str, experiment: str, artifact: str, target: State, evidence: Evidence
) -> str:
    import re

    if not all(re.fullmatch("[a-f0-9]{64}", x) for x in (experiment, artifact)):
        raise ValueError("invalid digest")
    data = s.get_one(DatasetRow, dataset, with_for_update=True)
    key = stable_id([dataset, experiment, artifact])
    prior = s.scalar(
        select(TransitionRow)
        .where(TransitionRow.model_id == key)
        .order_by(TransitionRow.sequence.desc())
        .limit(1)
    )
    if prior:
        transition(State(prior.state), target, evidence)
    elif target != State.TRAINED:
        raise ValueError("initial state")
    if (
        target not in {State.TRAINED, State.EVALUATED, State.REJECTED}
        or data.status != "features_only"
    ):
        raise ValueError("development only")
    s.add(
        TransitionRow(
            model_id=key,
            sequence=prior.sequence + 1 if prior else 1,
            dataset_id=dataset,
            experiment=experiment,
            artifact=artifact,
            state=target.value,
            evidence=dict(checks=evidence.model_dump(), reasons=evidence.reasons()),
            recorded=now(s),
        )
    )
    s.flush()
    return key
