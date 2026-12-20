from canopy.analyst_guard import card_priority, enforce_priority


def card(**k):
    c = {"top_prediction": {"species": "x", "common_name": "X", "calibrated_confidence": 0.9}, "prediction_set_90": ["x"],
         "unfamiliarity_z": 0.1, "unfamiliarity_threshold": 2.0, "noise_score": 0.05, "geo_prior": 0.6,
         "field_context": {"camera_status": "battery dead"}}
    c.update(k)
    return c


def test_routine_audio_only_is_low_despite_context():
    assert card_priority(card(modality="fused", image=None)) == "Low."


def test_over_escalation_rewritten():
    t = "Identified as X.\nPriority: High: confident detection of an unexpected species.\nNext step: Verify."
    out = enforce_priority(t, card())
    assert "Priority: Low." in out and "Next step: Verify." in out and "Identified as X." in out


def test_matching_level_untouched():
    t = "A.\nPriority: Low.\nNext step: n."
    assert enforce_priority(t, card()) == t


def test_real_escalations_kept():
    assert card_priority(card(geo_prior=0.01)).startswith("High")
    assert card_priority(card(conflict=True)).startswith("High")
    assert card_priority(card(prediction_set_90=["x", "y"])) == "Medium."


def test_missing_line_appended():
    assert enforce_priority("Only text.", card()).endswith("Priority: Low.")
