import glob
import sys
import pandas as pd
D = sys.argv[1]
for src in ("main", "hist"):
    parts = [pd.read_pickle(p) for p in sorted(glob.glob(f"{D}/stopcash_parts/{src}_*.pkl"))]
    if not parts:
        continue
    df = parts[0][[c for c in parts[0].columns if not (c.startswith("book_") or c.startswith("default_"))]].copy()
    counts = {}
    for p in parts:
        for c in p.columns:
            if c.startswith("book_") or c.startswith("default_"):
                df[c] = p[c]
        counts.update(p.attrs.get("exits_per_year", {}))
    df.attrs["exits_per_year"] = counts
    df.to_pickle(f"{D}/stopcash_{src}.pkl")
    print(src, len(parts), "parts", sorted(counts))
