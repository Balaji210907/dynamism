"""CES unit rules: units, dates, statuses, classification and deterministic support."""

from __future__ import annotations

from types import SimpleNamespace

from dynamism.services.ces import service, types, units


def test_same_quantity_in_different_units_normalises_equal() -> None:
    gigabytes = units.quantities_in_text("Storage was 12.5 GB per node.")[0]
    megabytes = units.quantities_in_text("Storage was 12800 MB per node.")[0]
    assert gigabytes.original_unit == "GB"
    assert gigabytes.raw_text == "12.5 GB"
    assert gigabytes.normalised_unit == "B"
    assert megabytes.normalised_unit == "B"
    assert gigabytes.normalised_value == megabytes.normalised_value
    assert gigabytes.subject_key == megabytes.subject_key


def test_unknown_unit_keeps_original_and_has_no_normalised_value() -> None:
    value = units.quantities_in_text("Latency was 12 furlongs.")[0]
    assert value.raw_text == "12 furlongs"
    assert value.original_unit is None
    assert value.normalised_value == 12.0
    assert value.normalised_unit is None


def test_time_and_percent_units_normalise() -> None:
    minutes = units.quantities_in_text("Downtime lasted 5 minutes.")[0]
    assert minutes.normalised_value == 300.0
    assert minutes.normalised_unit == "s"
    percent = units.quantities_in_text("Uptime was 99.9%.")[0]
    assert percent.normalised_unit == "%"
    assert percent.precision == "decimal"


def test_approximate_values_stay_flagged() -> None:
    value = units.quantities_in_text("Approx. 40 units were shipped.")[0]
    assert value.value_status == "uncertain"


def test_dates_are_not_read_as_numbers() -> None:
    assert units.quantities_in_text("Closed on 2026-03-12.") == []
    assert units.quantities_in_text("Reported in March 2026.") == []
    values = units.quantities_in_text("Closed on 2026-03-12 after 120 units shipped.")
    assert [item.original_value for item in values] == ["120"]
    assert units.quantities_in_text("The year 2026 was difficult.") == []


def test_dates_keep_precision_and_certainty() -> None:
    exact = units.temporals_in_text("Breach reported on 12 March 2026.")[0]
    assert exact.normalised == "2026-03-12"
    assert exact.precision == "day"
    assert exact.certainty == "stated"
    month = units.temporals_in_text("Reported in March 2026.")[0]
    assert month.normalised == "2026-03"
    assert month.precision == "month"
    assert month.certainty == "uncertain"
    iso = units.temporals_in_text("Patch released 2026-03-12.")[0]
    assert iso.normalised == "2026-03-12"


def test_initial_status_never_promotes_ai_claims() -> None:
    assert types.claim_status_for_origin("source_derived") == "unverified"
    assert types.claim_status_for_origin("ai_inferred") == "awaiting_review"
    assert types.claim_status_for_origin("ai_extracted") == "awaiting_review"


def test_ai_claim_cannot_be_supported_by_the_deterministic_rule() -> None:
    claim = SimpleNamespace(origin="ai_inferred", text="Revenue grew twelve percent.")
    link = SimpleNamespace(role="PRIMARY", evidence_id="evd_1")
    evidence = {"evd_1": SimpleNamespace(text="Revenue grew twelve percent.")}
    status, basis = service._deterministic_status(claim, [link], evidence)
    assert status == "awaiting_review"
    assert basis == "pending_human_review"


def test_source_derived_claim_needs_a_matching_span() -> None:
    claim = SimpleNamespace(origin="source_derived", text="Revenue grew twelve percent.")
    link = SimpleNamespace(role="PRIMARY", evidence_id="evd_1")
    matching = {"evd_1": SimpleNamespace(text="In the quarter, revenue grew twelve percent.")}
    assert service._deterministic_status(claim, [link], matching)[0] == "supported"
    unrelated = {"evd_1": SimpleNamespace(text="Unrelated boilerplate about fonts.")}
    assert service._deterministic_status(claim, [link], unrelated)[0] == "insufficient_evidence"
    assert service._deterministic_status(claim, [], {})[0] == "insufficient_evidence"


def test_contradicting_evidence_wins_over_support() -> None:
    claim = SimpleNamespace(origin="source_derived", text="Revenue grew twelve percent.")
    links = [
        SimpleNamespace(role="PRIMARY", evidence_id="evd_1"),
        SimpleNamespace(role="CONTRADICTING", evidence_id="evd_2"),
    ]
    evidence = {
        "evd_1": SimpleNamespace(text="Revenue grew twelve percent."),
        "evd_2": SimpleNamespace(text="Revenue fell."),
    }
    assert service._deterministic_status(claim, links, evidence)[0] == "contradicted"


def test_status_transitions_are_closed() -> None:
    assert types.can_transition("awaiting_review", "supported")
    assert not types.can_transition("superseded", "supported")
    assert not types.can_transition("rejected", "supported")


def test_classification_is_inherited_as_a_maximum() -> None:
    assert types.max_classification("PUBLIC", "INTERNAL") == "INTERNAL"
    assert types.max_classification("INTERNAL", "RESTRICTED", "CONFIDENTIAL") == "RESTRICTED"
    assert types.classification_from_metadata('{"classification": "confidential"}') == (
        "CONFIDENTIAL",
        "source",
    )
    assert types.classification_from_metadata("{}") == ("INTERNAL", "default")
    assert types.classification_from_metadata("not json") == ("INTERNAL", "default")
