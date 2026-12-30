# Train, examine, diagnose:   zsh rpg/lab/round.sh NAME [options of learn.py]
cd "${0:A:h}/../.."; export PYTHONDONTWRITEBYTECODE=1; R=train/runs; N=$1; shift
caffeinate -i .venv/bin/python rpg/learn.py --name $N "$@" > $R/$N.log 2>&1 &&
.venv/bin/python rpg/learn.py --exam $N > $R/$N.exam 2>&1 &&
.venv/bin/python rpg/lab/diag.py $N > $R/$N.diag 2>&1
