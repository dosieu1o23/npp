L15 CNS data - Lecture 15 robustness practice
==================================================
Compact Nuclear Simulator (CNS, KAERI): Westinghouse 3-loop PWR (Kori 3, 4 type).
One CSV file = one simulator run: 300 rows, one row = 1 s, 27 plant variables (no time column).
The event starts at the beginning of the run (t = 0). NORMAL runs are 300 s pieces of normal operation.

Classes (file name prefix)
  NORMAL     normal operation
  LOCA_HL    loss of coolant accident, hot leg
  LOCA_CL    loss of coolant accident, cold leg
  LOCA_RCP   loss of coolant accident at the reactor coolant pump
  SGTR       steam generator tube rupture (loop 1, 2 or 3)
  ESDE_in    excess steam demand event (steam line break) inside the containment
  ESDE_out   excess steam demand event outside the containment

File name: <class><loop>_<CNS malfunction option>; the last digits of the option are the size of the break.
runs.csv lists every file with its class, loop and size.

Folders
  train/       351 runs
  test/        70 runs   - use only for the final evaluation
  test_noise/  the same 70 test runs with sensor noise (about 0.5 % of each value)
  variables.csv  the 27 variables (tag, description, unit)
