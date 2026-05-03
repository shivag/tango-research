# ELI12 Summary
We wanted to 3D print a sponge-like structure that cleans water using UV light. However, standard 3D printer plastics (like PETG and Acrylic) actually act like sunscreen—they block UV light. Because the light can't pass through the plastic, it can't reach the inside of the sponge, meaning 95% of the filter would do absolutely nothing. We have to abandon this approach.

### ELI12 Changelog
| Version | After Round | What's new since previous | Why it changed |
| :--- | :--- | :--- | :--- |
| v0 | bootstrap | Initial ELI12 written. | Session start. |
| v1 | r1 | Abandoned thread. | Standard FDM polymers block 254nm UV-C light, rendering internal structures useless. |

---

## 1. FATAL FLAW: Polymer UV Transmittance
The concept relied on a 3D-printed FDM lattice doped with photocatalytic TiO2. To activate the TiO2, UV-C light (254 nm) must penetrate the structure. 

Spike analysis confirms that standard accessible FDM filaments (PETG, PMMA, PC) have < 5% transmittance at 254nm through a 2mm thickness. While fluoropolymers like FEP transmit UV-C, they require extreme hotend temperatures (380°C) and produce toxic HF gas, violating the requirement for "accessible 3D printing."

Because the light cannot penetrate the lattice, the internal surface area is entirely wasted. This direction is fundamentally physically flawed for accessible FDM printing and is abandoned.
