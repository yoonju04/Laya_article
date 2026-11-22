"""Sanity checks: python -m experiments.laya_ft.test_at_similarity"""
from experiments.laya_ft import at_similarity as A, calib_models as C

def main():
    at = A.export_mdl(A.find_at_mdl())
    ref = A.reference()
    self_ = A.score_text(at, ref)
    assert self_["struct"] == 1.0 and self_["name"] == 1.0 and self_["exclude"], self_
    ren = A.score_text(C.at_variants(at)["AT_renamed"], ref)
    assert ren["struct"] >= A.TAU_STRUCT and ren["exclude"] and ren["name"] < A.TAU_NAME, ren   # excluded by structure alone
    for n, t in C.NEG.items():
        s = A.score_text(t, ref)
        assert s["exclude"] == (n == "atlike_composition"), (n, s)
    print("OK self", self_["struct"], "renamed", ren["struct"], "tau", A.TAU_STRUCT, A.TAU_NAME)

if __name__ == "__main__":
    main()
