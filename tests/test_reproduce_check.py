"""Pytest verification that independent reproduction matches all saved evaluation outputs."""

from evaluation.reproduce_check import TOL, verify_all


def test_reproduce_check_matches_saved_outputs():
    """Every headline metric recomputed directly from data/*.csv matches results/*.csv within 0.001."""
    results = verify_all(tol=TOL, verbose=False)
    failures = [
        f"{name}: repro={repro:.6f} vs saved={saved:.6f} (diff={abs(repro - saved):.6f})"
        for name, repro, saved, ok in results
        if not ok
    ]
    assert not failures, "Reproduction mismatches found:\n" + "\n".join(failures)
