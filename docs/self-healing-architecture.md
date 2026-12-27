# When should the system intervene?

[Monitoring](monitoring.md) freezes a reference. The demo policy checks at least 50 mature examples, five per class, 90% coverage and freshness. PSI and distribution tests support investigation. A retraining request needs two non-overlapping breaches with both an AP drop of at least the larger of 0.15 and 20% of baseline and a cost increase of at least 50 paise per event.

[Recovery](../src/autoheal/monitoring/recovery.py) claims a bounded attempt, fits on 128 mature observations, validates on 50 later events and compares on 100 independent events. The paired comparison includes both benefit and safety gates. A failed gate preserves the parent. A distinct post-decision cohort checks actual recovery.

The [release lab](releases.md) extends this sequence with shadow scores, sticky canary traffic and protected restoration. A failed child freezes routing during rollback. A failed parent integrity check requires intervention. Interrupted operations reconcile against the journal. These are in-process demonstrations. No HTTP grant authorizes a production transition.

[Decision diagrams](architecture.md) · [Scenarios](failure-scenarios.md) · [Measurements](self-healing-results.md)
