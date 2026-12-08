#!/bin/bash
# $1 = main|hist, $2 = exit name
D=$(cd "$(dirname "$0")/.." && pwd)
S=$D/scripts
PY=~/.pyenv/versions/alpha_tech_tracker/bin/python
if [ "$1" = main ]; then
  cd /Users/victorhuang/work/alpha_tech_tracker && PYTHONPATH=$PWD $PY $S/stopcash_test.py $D/stopcash_parts/main_$2.pkl $2 > $D/stopcash_parts/main_$2.log 2>&1
else
  cd /Users/victorhuang/work/alpha_tech_tracker_hist && PYTHONPATH=$PWD $PY -m alpha_tech_tracker.research.historical.run_top_n $S/stopcash_hist.py $D/stopcash_parts/hist_$2.pkl $2 > $D/stopcash_parts/hist_$2.log 2>&1
fi
echo "$1 $2 exit=$? $(grep -c '^done' $D/stopcash_parts/$1_$2.log) books"
