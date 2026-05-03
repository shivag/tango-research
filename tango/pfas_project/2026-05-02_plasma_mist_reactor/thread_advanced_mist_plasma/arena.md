# ELI12 Summary
We wanted to scale up our "plasma mist" reactor to handle enough water for a whole city. But to make the plasma work, the water must be sprayed into a super-fine mist. We did the math, and simply creating that much mist out of 100 gallons of water per minute uses way too much electricity—even before we turn on the plasma! It would be too expensive for a city to run, so we have to abandon the misting approach for large scales.

### ELI12 Changelog
| Version | After Round | What's new since previous | Why it changed |
| :--- | :--- | :--- | :--- |
| v0 | bootstrap | Initial ELI12 written. | Session start. |
| v1 | r2 | Abandoned thread. | Thermodynamic energy cost of atomization is too high for municipal scale. |

---

## 1. FATAL FLAW: Energy Cost of High-Throughput Atomization
The Plasma Mist Reactor relies on atomizing water into < 50 micrometer droplets to allow plasma penetration. While this works beautifully at small scales, scaling it to a municipal flow rate (100 GPM) reveals a fatal thermodynamic floor.

Creating immense surface area (shattering water into tiny droplets) requires overcoming the fluid's surface tension. 
- High-pressure hydraulic atomization (1000 psi) requires ~9.67 kWh per 1000 gallons.
- Efficient rotary atomization requires ~5.87 kWh per 1000 gallons.
- Ultrasonic atomization requires > 100 kWh per 1000 gallons.

Because the constraint for economic viability is < 5.0 kWh per 1000 gallons for the *entire* system, spending > 5.8 kWh just on the physical atomization step before even generating the plasma makes the system economically unviable. The thread is abandoned.
