from scripts.export_model_v2_challenger_comparison import build_comparison


def _state(role="nested_challenger_selection_research"):
    return {
        "last_success_at": "2026-11-29T11:44:58",
        "modes": {
            "t1": {
                "status": "trained",
                "rows": 100,
                "calibration": {"holdout_auc": 0.49, "ece": 0.08},
                "experiment": {
                    "experiment_id": "experiment-1",
                    "training_frame_sha256": "a" * 64,
                    "random_seed": 42,
                },
                "walk_forward": {
                    "evidence_role": role,
                    "completed_folds": 1,
                    "total_oos_trades": 0,
                    "zero_trade_folds": 1,
                    "abstention_reasons": {"all_probabilities_below_threshold": 1},
                    "promotion_eligible": True,
                    "folds": [
                        {
                            "fold": 1,
                            "selected_model": "logreg_balanced_full",
                            "locked_threshold": 0.52,
                            "holdout_auc": 0.48,
                            "holdout_ece": 0.09,
                            "test_probability": {"selected_rows": 0},
                            "abstention_reason": "all_probabilities_below_threshold",
                            "metrics": {"Trades": 0},
                        }
                    ],
                },
            }
        },
    }


def test_export_is_machine_readable_and_never_promotion_evidence():
    report = build_comparison(_state())

    assert report["evidence_role"] == "nested_challenger_selection_research"
    assert report["promotion_eligible"] is False
    assert report["final_execution_eligible"] is False
    assert report["runtime_mode"] == "EXECUTION_DISABLED"
    assert report["modes"]["t1"]["promotion_eligible"] is False
    assert report["modes"]["t1"]["folds"][0]["metrics"]["Trades"] == 0


def test_export_rejects_non_research_evidence_role():
    try:
        build_comparison(_state("promotion_evidence"))
    except ValueError as exc:
        assert "evidence role" in str(exc)
    else:
        raise AssertionError("non-research role must fail closed")
