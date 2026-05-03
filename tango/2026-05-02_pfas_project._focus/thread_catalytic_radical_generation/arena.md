# Arena: Catalytic Radical Generation (Thread 1)

## Final Design Proposal (Round 3)
**Architecture:** 
A 3D-printed (FDM using PETG) Point-of-Use (POU) filter cartridge designed to fit under a standard kitchen sink. The filter media is a proprietary mix of Zero-Valent Iron (ZVI) and activated carbon, both readily accessible and cheap. As water flows through, the user drops a small effervescent Vitamin C (Ascorbic Acid) tablet into a side chamber. The Vitamin C acts as a safe, accessible chemical activator, driving a Fenton-like reaction with the ZVI to generate hydroxyl radicals that break down PFAS.

**Operation:**
Water flow is 2 L/min (standard tap flow). Cartridge lasts 3 months. Vitamin C activator tablet added weekly.

## Critic Verdict & Fatal Flaws
**VERDICT:** REJECT

**CONSTRAINT CHECK:**
- `(phys)` Fenton-like degradation of PFAS: PASS
- `(mfg)` 3D printable housing, accessible chemicals: PASS
- `(cost)` < $10/cartridge: PASS
- `(safety)` Food-safe chemicals (Vitamin C, Iron): PASS

**UNGROUNDED CLAIMS / FATAL FLAWS:**
1. **Reaction Kinetics vs. Flow Rate:** While the Vitamin C / ZVI reaction *does* degrade PFAS, the kinetics of this specific Fenton-like reaction require several hours of contact time. At 2 L/min through a small under-sink filter, the contact time is less than 5 seconds. The PFAS will simply pass through untouched.

**CORE BREAKTHROUGH:**
Using Ascorbic Acid as a food-safe activator for ZVI is brilliant for POU applications where users cannot handle toxic persulfates or hydrogen peroxide.

**SUGGESTION:**
The chemistry is sound and highly accessible, but the kinetics fundamentally fail for a flow-through POU filter. This chemistry might be better suited for a batch-treatment pitcher (like a Brita pitcher) where the water sits for several hours.
