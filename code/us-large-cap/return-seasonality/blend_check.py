"""Return-level check: does the seasonal earnings-month sleeve add to the deployed 4-sleeve blend?
Equal-risk weights from IS (2011-2017) vol only, blend levered to 10 % IS vol."""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); U = os.path.join(HERE, "..")
sl = pd.read_parquet(os.path.join(U, "large-cap-sleeve-blend", "nets_0_sleeves.parquet"))
new = pd.read_parquet(os.path.join(HERE, sys.argv[1] if len(sys.argv) > 1 else "nets_s3_comp_earn_lin.parquet")).iloc[:, 0].rename("NEW")
J = pd.concat([sl, new], axis=1).loc["2011-01-01":"2026-09-15"].fillna(0.0)
def sh(x): return x.mean() / x.std() * np.sqrt(252)
def blend(cols):
    v = J.loc[:"2017", cols].std()
    w = (1 / v); b = (J[cols] * w).sum(axis=1)
    b = b * (0.10 / (b.loc[:"2017"].std() * np.sqrt(252)))
    return b
for cols in [["RM", "QVC", "TXT", "REC"], ["RM", "QVC", "TXT", "REC", "NEW"]]:
    b = blend(cols)
    print(cols, "full %.2f IS %.2f OOS %.2f" % (sh(b), sh(b.loc[:"2017"]), sh(b.loc["2018":])))
print("corr:", J.corr()["NEW"].round(3).to_dict())
