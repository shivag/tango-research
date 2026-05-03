#!/usr/bin/env python3
"""
Spike: Calculate Piezoelectric Voltage from Turbine Plucking
"""
import math

# A small inline turbine extracts energy from the 2.0 GPM flow
# Let's assume we can extract 10% of the kinetic energy of the flow without causing > 20 psi drop
# 20 psi = 137895 Pa. Power = Pressure * Flow Rate
Q_m3s = 2.0 * 6.309e-5
Max_Power = 137895 * Q_m3s # ~17 Watts total available power
Extracted_Power = 17 * 0.1 # 1.7 Watts

# The turbine hits a strut, deflecting it by 1 mm (0.001 m)
deflection = 0.001
length = 0.005
width = 0.002
thickness = 0.0004
E_pvdf = 2.5e9 # Young's modulus of PVDF (Pa)
I_strut = (width * thickness**3) / 12

# Force to deflect a cantilever beam by delta: F = (3 * E * I * delta) / L^3
F_pluck = (3 * E_pvdf * I_strut * deflection) / (length**3)
print(f"Force required to pluck strut 1mm: {F_pluck:.4f} N")

stress = F_pluck / (width * thickness)
g31 = 0.216
voltage = g31 * stress * thickness

print(f"Stress on strut: {stress:.2f} Pa")
print(f"Generated Voltage: {voltage:.4f} V")

if voltage >= 1.23:
    print("RESULT: PASS. Voltage exceeds 1.23V limit.")
else:
    print("RESULT: FAIL. Voltage is insufficient.")
