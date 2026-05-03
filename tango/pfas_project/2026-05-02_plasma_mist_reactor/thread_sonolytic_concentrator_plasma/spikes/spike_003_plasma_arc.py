#!/usr/bin/env python3
"""
Spike: Plasma Electrode Shorting
Constraint: Plasma must arc through foam, not short through bulk water.
"""

# Dielectric breakdown strength (kV/mm)
# Gas (Air/Argon) in foam
dielectric_gas = 3.0
# Bulk liquid water
dielectric_water = 65.0
# Wet foam (mixture, mostly gas)
dielectric_foam = 5.0

# Electrode gap: 10 mm
gap_mm = 10.0

voltage_to_breakdown_foam = dielectric_foam * gap_mm
voltage_to_breakdown_water = dielectric_water * gap_mm

print(f"Voltage to breakdown 10mm of foam: {voltage_to_breakdown_foam} kV")
print(f"Voltage to breakdown 10mm of water: {voltage_to_breakdown_water} kV")

if voltage_to_breakdown_foam < voltage_to_breakdown_water:
    print("RESULT: PASS. The plasma will preferentially strike through the foam layer. The bulk water acts as a stable ground electrode without shorting.")
else:
    print("RESULT: FAIL. Plasma will short through the water.")
