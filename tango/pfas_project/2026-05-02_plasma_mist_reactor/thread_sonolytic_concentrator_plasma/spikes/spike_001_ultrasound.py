#!/usr/bin/env python3
"""
Spike: Ultrasonic Cavitation Energy
Constraint C1.2 (phys): Acoustic energy < 5 kWh per 1000 gallons.
"""

flow_rate_gpm = 100.0
# Industrial scale ultrasonic reactors for wastewater treatment (e.g., Hielscher Ultrasonics)
# typically require an acoustic power density of around 20 to 50 kW per m^3 of fluid to achieve stable cavitation.
power_density_kw_per_m3 = 30.0 

# To process 100 GPM continuously with a 2-second residence time in the cavitation zone:
# Volume of cavitation zone = Flow rate * residence time
flow_rate_m3s = flow_rate_gpm * 0.00006309
residence_time_s = 2.0
cavitation_volume_m3 = flow_rate_m3s * residence_time_s

# Power required to cavitate that volume
acoustic_power_kw = cavitation_volume_m3 * power_density_kw_per_m3

print(f"Cavitation Zone Volume: {cavitation_volume_m3:.4f} m^3")
print(f"Acoustic Power Required: {acoustic_power_kw:.2f} kW")

# Transducer efficiency is usually ~85%
electrical_power_kw = acoustic_power_kw / 0.85
print(f"Electrical Power Required: {electrical_power_kw:.2f} kW")

# Energy per 1000 gallons
time_hours = 1000.0 / flow_rate_gpm / 60.0
energy_kwh_per_1000_gal = electrical_power_kw * time_hours

print(f"Energy Required: {energy_kwh_per_1000_gal:.2f} kWh per 1000 gallons")

limit = 5.0
if energy_kwh_per_1000_gal < limit:
    print(f"RESULT: PASS. Energy is under the {limit} kWh limit.")
else:
    print(f"RESULT: FAIL. Energy {energy_kwh_per_1000_gal:.2f} exceeds {limit} kWh limit.")
