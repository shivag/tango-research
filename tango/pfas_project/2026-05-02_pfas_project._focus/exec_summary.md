# Executive Summary: 2026-05-02_pfas_project._focus

## ELI12
We need to remove toxic 'forever chemicals' (PFAS) from tap water at home. Many ideas failed because the water flows too fast for slow reactions to work, or because basic physics got in the way—like how static electricity doesn't work in salty water, or how UV light can't pass through solid plastic. The winning idea is to 3D-print a special filter out of conductive carbon (like pencil lead). A small 9V battery sends electricity through this carbon sponge, instantly zapping and destroying the PFAS as water flows through, solving the speed problem.

## The Problem
The core bottleneck is the mismatch between the fast flow rate of a kitchen tap (residence time of seconds) and the slow reaction kinetics of most chemical degradation methods (requiring minutes to hours). Any successful point-of-use solution must destroy PFAS almost instantaneously. Additionally, the solution must be cheap, safe for home use, and not generate toxic byproducts or waste.

## The Technical Core
The winning thread is the Microelectrode Flow Cell. It succeeds by 3D-printing the entire filter media using a conductive carbon filament, effectively turning the filter's massive internal surface area into one giant electrode. This solves the core kinetics problem by enabling instantaneous electrochemical oxidation of PFAS on contact. Other threads failed due to fundamental physical constraints: catalytic reactions were too slow for the flow rate, triboelectric fields were shorted out by water's conductivity, and photocatalytic designs were rendered useless because the 3D-printed plastic was opaque to UV light, blocking activation of the internal catalyst.

## Next Steps
- Fabricate and test a prototype of the 3D-printed conductive carbon flow cell to validate PFAS destruction efficiency and energy consumption under standard 2 L/min flow.
- Use computational fluid dynamics (CFD) to optimize the 3D-printed porous geometry (e.g., TPMS vs. gyroid) to maximize reactive surface area while minimizing pressure drop.
- Conduct long-term lifecycle testing to analyze electrode degradation, potential fouling from mineral deposits, and identify any harmful disinfection byproducts.
