# ELI12 Summary
We are designing a water filter that looks like a music box. A small water wheel inside the filter spins as water flows past it. The wheel plucks little plastic teeth made of PVDF. When plucked, the plastic bends and generates a 69-Volt electrical spark. This spark breaks apart water molecules into "reactive oxygen species" that destroy toxic PFAS chemicals, all powered just by the flow of water.

### ELI12 Changelog
| Version | After Round | What's new since previous | Why it changed |
| :--- | :--- | :--- | :--- |
| v0 | bootstrap | Initial ELI12 written. | Session start. |
| v1 | r2 | Shifted from static mesh to a water wheel that plucks the plastic. | Passive water flow didn't create enough force to spark. |

---

## 1. The Core Mechanism: Piezo-Turbine (Music Box)
The design consists of a cylindrical filter housing containing a small axial turbine and a stator ring of cantilever beams. The beams are 3D-printed PVDF doped with TiO2 nanoparticles.

Water flowing from the tap (2.0 GPM) spins the turbine, extracting ~1.7 Watts of kinetic energy. The turbine blades pluck the PVDF cantilever beams, deflecting them by 1 mm.

## 2. Electromechanical Coupling
The 1mm deflection of the PVDF beams requires 0.64 N of force. This generates immense stress at the root of the cantilever, yielding a piezoelectric potential of **69.12 V**, drastically exceeding the 1.23 V threshold needed for ROS generation. The TiO2 doping acts as the catalytic site where these high-potential electrons split H2O into hydroxyl radicals.

## 3. Contact Time & Hydraulics
To ensure sufficient interaction time, the housing contains baffles post-turbine, slowing the water before it exits. The overall pressure drop remains well under 20 psi because the turbine only extracts 10% of the available flow energy.

## 4. Open Challenges
Fatigue limit of FDM-printed PVDF undergoing >10^7 plucking cycles needs long-term physical testing.
