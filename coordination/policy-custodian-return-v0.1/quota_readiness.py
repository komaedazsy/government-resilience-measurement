"""Compute optional allocation envelopes without consuming test labels or assigning groups."""
from collections import defaultdict, Counter
from math import sqrt

from attachments import DIRECTORY, HERE, pre
from isolation import PROTOCOL


def ideal_wilson_halfwidth(n):
    z = 1.959963984540054
    return z * sqrt(0.25 / n + z*z/(4*n*n)) / (1 + z*z/n)


def main():
    custody = pre.private_directory(DIRECTORY)
    census = pre.read(HERE / "attachment_summary.json")
    isolation = pre.read(HERE / "isolation_receipt.json")
    if isolation["protocol_sha256"] != PROTOCOL:
        raise ValueError("Unexpected receipt protocol")
    pools = census["capacity"]["pools"]
    known_candidates = isolation["candidate_pool_after_combined_historical_review"]
    eligible = known_candidates["cleared_independent"]
    if eligible != pools["unproven_independent_capacity_ceiling"]:
        raise ValueError("Allocation scenarios require freshly reconciled strata")
    scope = census["capacity"]["evidence_scope_by_pool"]["unproven_independent_capacity_ceiling"]
    remaining = {p: r for r in pre.lines(custody / "post_attachment_components.jsonl") for p in r["members"]}
    development = pre.lines(pre.CUSTODY / "development_dimensions.jsonl")
    example = defaultdict(lambda: defaultdict(set))
    for row in development:
        component = remaining[row["policy"]]
        if component["state"] != "development_capacity_ceiling":
            continue
        for k in "RCAE":
            example[k][component["purpose_block"]].add(row["dimensions"][k]["label"])
    summarise = lambda grouped: Counter("positive" if 1 in grades else "negative" if grades == {0} else "pending"
                                         for grades in grouped.values())
    paired = {k: dict(summarise(v)) for k, v in example.items()}
    fixed_dev_example = len(example["R"])
    capacity = pools["development_capacity_ceiling"]
    ideal_n = next(i for i in range(2, 200) if ideal_wilson_halfwidth(i) <= .15)
    reserve = {"calibration": 8, "challenge_test": 4}
    scenarios = []
    for scope_label, pool in (("includes_restricted_verified_text_scopes", eligible),
                              ("at_least_one_full_scope_work_per_unit", scope["at_least_one_full_scope_work"])):
        rep = max(0, pool - sum(reserve.values()))
        scenarios.append({"scope": scope_label, "train": capacity - fixed_dev_example, "dev": fixed_dev_example,
                          "calibration": reserve["calibration"], "representative_test": rep,
                          "challenge_test": reserve["challenge_test"],
                          "representative_max_denom_ideal_wilson_halfwidth_at_50pct": round(ideal_wilson_halfwidth(rep), 6)})
    out = {
        "version": "POLICY-STUDY-QUOTA-READINESS/0.1", "protocol_sha256": PROTOCOL,
        "isolation_receipt_sha256": pre.filehash(HERE / "isolation_receipt.json"),
        "attachment_summary_sha256": pre.filehash(HERE / "attachment_summary.json"),
        "blind_historical_isolation_clear_at_verified_source_scope": eligible,
        "formal_quotas_approved": False, "formal_assignments": census["capacity"]["actual_allocations"],
        "independent_pool_scope": scope,
        "representative_and_challenge_reference_labels_opened": False,
        "development_diagnostic_groups": fixed_dev_example,
        "development_dimensions_by_purpose_unit": paired,
        "ideal_binomial_at_50pct_minimum_effective_denom_for_0_15_halfwidth": ideal_n,
        "illustrative_allocations_for_astra": scenarios,
        "interpretation": "These are count-only proposals. The ideal Wilson yardstick assumes one independent Bernoulli observation per denominator unit and no weighting. The observed nonrandom development data are used for a sparsity warning, not for estimating test positives or guaranteeing calibration support.",
        "unresolved": "Propose only conditional structural allocations. Astra must approve the scope, sampling rules, realized calibration feasibility and quotas before any data roles are assigned or packages are locked."
    }
    pre.dump(HERE / "quota_readiness.json", out)
    print(out["development_dimensions_by_purpose_unit"], out["illustrative_allocations_for_astra"])


if __name__ == "__main__":
    main()
