TP1 EOP data (CNS) - Lecture 10-11 practice
============================================
Compact Nuclear Simulator (CNS, KAERI): Westinghouse 3-loop PWR (Kori 3, 4 type).
One CSV file = one simulator run.

Classes (file name prefix)
  LOCA   loss of coolant accident
  SGTR   steam generator tube rupture (S/G 1)
  sTRIP  simple reactor trip (no LOCA / SGTR)

Time
  KCNTOMS = time in seconds (one row is about 1 s).
  The event starts at t = 10 s. Runs last 16-40 min; operator actions may appear later in a run.

Folders
  train/  13 runs (LOCA 5, SGTR 6, sTRIP 2)
  test/    5 runs (LOCA 2, SGTR 2, sTRIP 1)  - use only for the final evaluation
  variables.csv  the 108 plant variables (tag, description, unit)

Made from the 2022 Term Project #1 data: the 35 original files contain 18 different runs
(files with identical contents were removed) and one duplicated column (ZINST5) was dropped.
