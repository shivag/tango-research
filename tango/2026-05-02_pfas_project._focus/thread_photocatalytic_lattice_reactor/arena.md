# Arena: Photocatalytic Lattice Reactor (Thread 3)

## Final Design Proposal (Round 3)
**Architecture:** 
A transparent 3D-printed PETG housing containing a highly complex, 3D-printed lattice made of TiO2-loaded resin. A ring of UV-A LEDs surrounds the transparent housing, illuminating the entire internal TiO2 lattice. As water flows through the lattice, the UV light generates hydroxyl and superoxide radicals on the surface of the lattice, destroying the PFAS.

**Operation:**
Water flows through the lattice at 2 L/min. LEDs require standard under-sink AC power.

## Critic Verdict & Fatal Flaws
**VERDICT:** REJECT

**CONSTRAINT CHECK:**
- `(phys)` Photocatalytic degradation: PASS
- `(mfg)` 3D printable TiO2 resin: PASS
- `(cost)` < $10/cartridge: PASS

**UNGROUNDED CLAIMS / FATAL FLAWS:**
1. **Light Penetration:** While the housing is transparent, the internal 3D-printed TiO2 lattice is completely opaque. The UV light from the outer ring of LEDs will only illuminate the outermost 2 millimeters of the lattice. The vast majority of the internal volume will be completely dark, rendering the catalyst useless and destroying the efficiency of the filter.

**CORE BREAKTHROUGH:**
3D-printing a photocatalyst directly into a lattice shape maximizes the surface area for the reaction, but the light delivery physics fail.

**SUGGESTION:**
Unless we can make the actual TiO2 lattice material optically transparent (to act as a waveguide for the UV light), this geometry is fatally flawed for photocatalysis.
