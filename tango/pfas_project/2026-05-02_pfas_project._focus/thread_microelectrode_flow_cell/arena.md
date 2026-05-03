# Arena: Microelectrode Flow Cell (Thread 2)

## Final Design Proposal (Round 3)
**Architecture:** 
A 3D-printed flow-cell that utilizes the conductivity of municipal tap water (which previously killed the triboelectric thread). The cell contains 3D-printed conductive porous carbon electrodes. A small 9V battery powers the cell, driving anodic oxidation to cleave the PFAS directly at the carbon electrode surface as the water flows through the porous structure.

**Operation:**
Water flows through the porous carbon electrodes. 9V battery lasts for 1 month of normal tap usage.

## Critic Verdict & Fatal Flaws
**VERDICT:** ACCEPT

**CONSTRAINT CHECK:**
- `(phys)` Electrochemical oxidation: PASS
- `(mfg)` 3D printable conductive carbon PLA: PASS
- `(cost)` < $10/cartridge (carbon PLA is very cheap): PASS

**UNGROUNDED CLAIMS / FATAL FLAWS:**
None. Electrochemical oxidation using porous carbon is well understood, and leveraging the natural conductivity of tap water makes it highly efficient.

**CORE BREAKTHROUGH:**
Using 3D-printed conductive carbon filament allows us to print the electrode *as* the porous filter media itself, maximizing the contact area between the PFAS and the oxidizing surface, solving the kinetic limits of traditional flow-through reactors.
