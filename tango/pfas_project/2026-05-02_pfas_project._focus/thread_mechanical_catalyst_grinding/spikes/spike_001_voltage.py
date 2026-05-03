#!/usr/bin/env python3
"""
Spike: Calculate Piezoelectric Voltage from Fluid Flow
Constraint C1.3 (phys): Voltage must exceed 1.23 V.
"""

import math

# Parameters
Q_gpm = 2.0 # Gallons per minute
Q_m3s = Q_gpm * 6.309e-5 # m^3/s

# Housing dimensions (Volume <= 500 cm^3)
D_housing = 0.08 # 8 cm diameter
A_housing = math.pi * (D_housing / 2)**2 # m^2
V_fluid = Q_m3s / A_housing # average fluid velocity in m/s

print(f"Fluid Velocity (open pipe): {V_fluid:.4f} m/s")

# TPMS Strut parameters
# 0.4 mm minimum thickness (FDM)
thickness = 0.0004 # m
width = 0.002 # m (2 mm)
length = 0.005 # m (5 mm)

A_strut = thickness * width # m^2 cross sectional area

# Fluid Force on strut (Drag)
C_d = 1.0 # drag coefficient for blunt object
rho_water = 1000 # kg/m^3
A_frontal = length * width # m^2 frontal area

F_drag = 0.5 * rho_water * V_fluid**2 * C_d * A_frontal
print(f"Drag Force per strut: {F_drag:.6f} N")

# Piezoelectric constants for PVDF
# g31 is the voltage coefficient (V m / N)
g31 = 0.216 # V m / N for typical polarized PVDF

# Generated Voltage
# V = g31 * (Force / Area) * thickness
# Note: Stress is Force / Area. 
stress = F_drag / A_strut
voltage = g31 * stress * thickness

print(f"Stress on strut: {stress:.2f} Pa")
print(f"Generated Voltage: {voltage:.4f} V")

if voltage >= 1.23:
    print("RESULT: PASS. Voltage exceeds 1.23V limit for ROS generation.")
else:
    print("RESULT: FAIL. Voltage is insufficient.")
