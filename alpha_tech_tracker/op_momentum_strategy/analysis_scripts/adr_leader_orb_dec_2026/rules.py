"""Pre-specified intraday rule family. Each rule returns (direction array, entry, stop)."""
import numpy as np


def sgn(x):
    return np.sign(np.nan_to_num(x)).astype(int)


def R(s):
    m0, m15, m30, gap = s.m0.values, s.m15.values, s.m30.values, s.gap.values
    q15, q30 = s.q_m15.values, s.q_m30.values
    one = np.ones(len(s), int)
    d0, d15, d30 = sgn(m0), sgn(m15), sgn(m30)
    rules = {
        "long_0935": (one, "e0935"),
        "long_1000": (one, "e1000"),
        "drive": (d0, "e0935"),
        "drive_L": (np.where(d0 > 0, 1, 0), "e0935"),
        "drive_big": (np.where(np.abs(m0) > 0.05, d0, 0), "e0935"),
        "f30": (d30, "e1000"),
        "f30_L": (np.where(d30 > 0, 1, 0), "e1000"),
        "f30_gap": (np.where(gap * d30 > 0.16, d30, 0), "e1000"),
        "f30_gap_L": (np.where((gap * d30 > 0.16) & (d30 > 0), 1, 0), "e1000"),
        "f30_big": (np.where(np.abs(m30) > 0.4, d30, 0), "e1000"),
        "f30_big_L": (np.where(m30 > 0.4, 1, 0), "e1000"),
        "f60_big": (np.where(np.abs(s.m60.values) > 0.5, sgn(s.m60.values), 0), "e1030"),
        "q45_agree": (np.where(d15 * sgn(q15) > 0, d15, 0), "e0945"),
        "q45_agree_L": (np.where((d15 > 0) & (q15 > 0), 1, 0), "e0945"),
        "q10_dir": (sgn(q30), "e1000"),
        "q10_dir_L": (np.where(q30 > 0, 1, 0), "e1000"),
        "fade30_big": (np.where(np.abs(m30) > 0.4, -d30, 0), "e1000"),
        "gapfade": (np.where(np.abs(gap) > 0.3, -sgn(gap), 0), "e0935"),
        "dip30_L": (np.where((m30 < -0.3) & (s.pma50.values > 0), 1, 0), "e1000"),
        "vw10_L": (np.where((s.vw10.values > 0) & (m30 > 0), 1, 0), "e1000"),
    }
    return rules
