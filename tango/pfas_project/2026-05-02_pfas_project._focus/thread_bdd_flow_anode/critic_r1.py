#!/usr/bin/env python3
print("""VERDICT: REJECT
CONSTRAINT CHECK:
- C1.1 (op) PASS
- C1.2 (mfg) FAIL - Spike 001 shows that the coolest CVD process for diamond growth is 700°C. The most heat-resistant 3D printing polymers (PEEK, Polyimide) degrade well below 500°C. The scaffold will incinerate before any diamond forms.
- C1.3 (phys) PASS

RUBRIC CHECK:
- FAIL: A base 3D printing polymer is identified that survives CVD BDD deposition temperatures.

UNGROUNDED CLAIMS: None.

REASONING: The fundamental physics of diamond formation require extreme energy (heat/plasma) to break carbon precursor gases into sp3 bonds. You cannot deposit diamond onto a plastic substrate. The substrate must be refractory (Silicon, Niobium, Titanium, Tungsten). 3D printing a polymer BDD anode is thermodynamically impossible.

SUGGESTION: Abandon the idea of a polymer-core BDD anode. It violates the laws of thermodynamics.
""")
