#!/usr/bin/env python3
"""
Spike: CVD Temperature vs Polymer Melting Points
Constraint C1.2 (mfg): Polymer scaffold must survive CVD BDD deposition.
"""

# Standard Diamond CVD Deposition Temperatures
cvd_temp_min = 700  # Celsius
cvd_temp_max = 1000 # Celsius

# Common high-performance 3D printing polymers and their melting/degradation temperatures
polymers = {
    "PLA": 160,
    "PETG": 230,
    "ABS": 220,
    "Polycarbonate (PC)": 290,
    "PEEK": 343,
    "ULTEM 9085 (PEI)": 340,
    "Polyimide (PI)": 500  # Highest temp plastic, degrades around here
}

print(f"CVD Diamond Deposition Temp Range: {cvd_temp_min}°C - {cvd_temp_max}°C\n")

viable = False
for polymer, melt_temp in polymers.items():
    status = "SURVIVES" if melt_temp > cvd_temp_min else "MELTS/BURNS"
    print(f"- {polymer}: Melts at ~{melt_temp}°C -> {status}")
    if melt_temp > cvd_temp_min:
        viable = True

if viable:
    print("\nRESULT: PASS. A polymer was found that survives CVD.")
else:
    print("\nRESULT: FAIL. All 3D printable polymers will incinerate during diamond CVD.")
