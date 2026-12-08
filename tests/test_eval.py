from evaluate import run, STRATEGIES


def test_eval_runs_and_shiftledger_has_no_stale_facts():
    res = run(seed=7)
    for s in STRATEGIES:
        assert res[s]
    for label, r in res["shiftledger"].items():
        assert r["stale"] == 0, label
