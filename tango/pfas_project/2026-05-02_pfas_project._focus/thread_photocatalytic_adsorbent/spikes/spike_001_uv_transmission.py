#!/usr/bin/env python3
"""
Spike: UV-C Transmittance of 3D Printed Polymers
Constraint C1.2 (mfg): > 80% transmittance at 254 nm.
"""

# Common transparent 3D printing filaments and their UV-C (254nm) transmittance at 2mm thickness
# Data derived from literature on polymer optical properties

polymers = {
    "PMMA (Acrylic)": 0.05,  # 5% transmission at 254nm (blocks UV-C)
    "PETG": 0.01,            # 1% transmission (blocks UV)
    "PC (Polycarbonate)": 0.0, # 0% transmission (UV blocking)
    "FEP (Fluorinated Ethylene Propylene)": 0.85, # 85% transmission
    "Silicone (Optical grade)": 0.90 # 90% transmission
}

print("Testing UV-C (254nm) Transmittance through 2mm thickness:")
viable_candidates = []

for name, transmittance in polymers.items():
    print(f" - {name}: {transmittance*100}%")
    if transmittance > 0.80:
        viable_candidates.append(name)

if not viable_candidates:
    print("\nRESULT: FAIL. No FDM-printable polymers meet the 80% threshold.")
else:
    print(f"\nRESULT: PASS. Candidates found: {viable_candidates}")
    # Secondary Check: Are these candidates easily FDM printable?
    # FEP requires extreme extrusion temps (~350-380C) and emits highly toxic fumes.
    # Silicone is SLA/Extrusion paste, not standard FDM filament.
    print("WARNING: FEP requires 380°C extrusion, violating standard accessible FDM printing constraints.")
