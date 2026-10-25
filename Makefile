PY ?= python3

.PHONY: install all phaseA phaseB phaseC phaseD phaseE deliverables test clean

install:
	$(PY) -m pip install -r requirements.txt

all: phaseA phaseB phaseC phaseD phaseE deliverables

phaseA:
	$(PY) -m src.run_all --phase A
phaseB:
	$(PY) -m src.run_all --phase B
phaseC:
	$(PY) -m src.run_all --phase C
phaseD:
	$(PY) -m src.run_all --phase D
phaseE:
	$(PY) -m src.run_all --phase E
deliverables:
	$(PY) -m src.run_all --phase F

test:
	$(PY) -m pytest

clean:
	rm -rf outputs/charts/* outputs/tables/* outputs/models/* outputs/reports/* outputs/evidence/* data/processed/*
