#!/usr/bin/env python3
"""
Spike: Pumping Energy for High-Pressure Atomization
Constraint C1.4 (op): Energy must be < 5 kWh per 1000 gallons.
"""

# Parameters
flow_rate_gpm = 100.0
pressure_psi = 1000.0

# Conversions
# 1 psi = 6894.76 Pascals (N/m^2)
# 1 GPM = 0.00006309 m^3/s
pressure_pa = pressure_psi * 6894.76
flow_rate_m3s = flow_rate_gpm * 0.00006309

# Hydraulic Power Calculation: Power (Watts) = Pressure (Pa) * Flow Rate (m^3/s)
hydraulic_power_watts = pressure_pa * flow_rate_m3s
hydraulic_power_kw = hydraulic_power_watts / 1000.0

# Pump Efficiency (Assume highly efficient industrial pump)
efficiency = 0.75
electrical_power_kw = hydraulic_power_kw / efficiency

print(f"Flow Rate: {flow_rate_gpm} GPM")
print(f"Pressure: {pressure_psi} psi")
print(f"Hydraulic Power: {hydraulic_power_kw:.2f} kW")
print(f"Electrical Power (at 75% efficiency): {electrical_power_kw:.2f} kW")

# Calculate Energy per 1000 gallons
# Time to pump 1000 gallons at 100 GPM = 10 minutes (1/6 hour)
time_hours = 1000.0 / flow_rate_gpm / 60.0
energy_kwh_per_1000_gal = electrical_power_kw * time_hours

print(f"Energy Required: {energy_kwh_per_1000_gal:.2f} kWh per 1000 gallons")

limit = 5.0
if energy_kwh_per_1000_gal < limit:
    print(f"RESULT: PASS. Energy is under the {limit} kWh limit.")
else:
    print(f"RESULT: FAIL. Energy {energy_kwh_per_1000_gal:.2f} exceeds {limit} kWh limit.")
