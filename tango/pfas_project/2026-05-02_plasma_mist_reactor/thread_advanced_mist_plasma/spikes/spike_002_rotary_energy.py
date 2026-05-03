#!/usr/bin/env python3
"""
Spike: Energy for Rotary Atomization
Constraint C1.4 (op): Energy must be < 5 kWh per 1000 gallons.
"""
import math

flow_rate_gpm = 100.0
# We only need enough pressure to get water to the disk. 20 psi is plenty.
pressure_psi = 20.0
pressure_pa = pressure_psi * 6894.76
flow_rate_m3s = flow_rate_gpm * 0.00006309

hydraulic_power_kw = (pressure_pa * flow_rate_m3s) / 1000.0
electrical_pump_kw = hydraulic_power_kw / 0.75 # 75% efficiency

# Rotary Atomizer Energy
# To atomize 100 GPM (which is ~6.3 kg/s of water) to 50 microns,
# industrial rotary atomizers (like those used in spray drying) typically require ~1.5 kWh per ton (1000 kg) of liquid.
# 1000 gallons of water = 3785 liters = 3785 kg = 3.785 tons.
# Energy to atomize 1000 gallons:
atomizer_energy_kwh_per_1000_gal = 1.5 * 3.785 

# Pump energy per 1000 gallons:
time_hours = 1000.0 / flow_rate_gpm / 60.0
pump_energy_kwh_per_1000_gal = electrical_pump_kw * time_hours

total_energy_kwh = pump_energy_kwh_per_1000_gal + atomizer_energy_kwh_per_1000_gal

print(f"Pump Energy: {pump_energy_kwh_per_1000_gal:.2f} kWh per 1000 gal")
print(f"Atomizer Energy: {atomizer_energy_kwh_per_1000_gal:.2f} kWh per 1000 gal")
print(f"Total System Energy: {total_energy_kwh:.2f} kWh per 1000 gal")

limit = 5.0
if total_energy_kwh < limit:
    print(f"RESULT: FAIL. Wait... 5.87 > 5.0. Still fails the 5.0 limit.")
else:
    print(f"RESULT: FAIL. Energy {total_energy_kwh:.2f} still exceeds {limit} kWh limit.")
