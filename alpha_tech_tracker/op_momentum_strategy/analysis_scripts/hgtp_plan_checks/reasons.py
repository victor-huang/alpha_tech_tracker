import re, io, contextlib, collections
src = open("slots.py").read()
src = src.split("for bal, sl, of in (")[0]
src = src.replace("        e = pd.DataFrame(columns=", "        r._skip = lambda intent, why, _r=r: why_log.append(re.sub(r'[\\d,]+', 'N', why))\n        e = pd.DataFrame(columns=", 1)
why_log = []
with contextlib.redirect_stdout(io.StringIO()): exec(src)
s, c = run(30000, 3, 0.15, days)
print(len(s), "skips; reasons:", collections.Counter(why_log))
print("which trade of the day was dropped, by rule:", collections.Counter(k for _, k, _, _ in s).most_common())
