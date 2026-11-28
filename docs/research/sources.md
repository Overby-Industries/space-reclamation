# Sources

Starter bibliography for the Phase 1 knowledge-consolidation effort. Add to
this list rather than duplicating citations elsewhere in the org's repos —
see [`README.md`](README.md).

## Statistics & Tracking

| Source | Publisher | Notes |
|---|---|---|
| ESA Space Environment Report (annual) | European Space Agency | Tracks debris population, fragmentation events, and reentry statistics year over year. |
| NASA Orbital Debris Quarterly News | NASA Orbital Debris Program Office (ODPO) | Ongoing bulletin on debris events, conjunction assessments, and mitigation research. |
| DISCOS (Database and Information System Characterising Objects in Space) | ESA Space Debris Office | Catalog of tracked objects; reference for object-count and size-distribution claims. |

## Regulatory & Policy

| Source | Publisher | Notes |
|---|---|---|
| Space Debris Mitigation Guidelines | UN Committee on the Peaceful Uses of Outer Space (COPUOS) | Baseline international guidelines most national mitigation policy references. |
| Orbital Debris Mitigation Standard Practices (ODMSP) | US Government (NASA/FCC/FAA) | US domestic standard; relevant for any US-licensed mission. |

## Orbital Lifetime

| Source | Publisher | Notes |
|---|---|---|
| [ESA's Zero Debris approach](https://www.esa.int/Space_Safety/Clean_Space/ESA_s_Zero_Debris_approach) (web page, 1 November 2023; read 28 November 2026) | European Space Agency | States that current debris mitigation guidelines keep a satellite or rocket body in low Earth orbit no longer than 25 years after its end of life, and that ESA's recommendations propose under five. The IADC guideline document itself has not been read. |
| [Mitigating space debris generation](https://www.esa.int/Space_Safety/Space_Debris/Mitigating_space_debris_generation) (web page; read 28 November 2026) | European Space Agency | States that for new ESA missions the longest time in protected low Earth orbits after end of life is five years instead of 25, in force since November 2023. |
| [ion-propulsion-simulator, docs/LIFETIME.md](https://github.com/Overby-Industries/ion-propulsion-simulator/blob/main/docs/LIFETIME.md) | Overby Industries | The lifetime model that `tools/lifetime.py` runs (version 0.2.0 or newer), how it was checked and how far to trust it. Its atmospheres are the solar-activity profiles of ECSS-E-ST-10-04C (from the JB-2006 model). |
| [Sputnik 1](https://en.wikipedia.org/wiki/Sputnik_1) (read 28 November 2026) | Wikipedia | Values of the historical example entry. A secondary source: a primary one is wanted. |
| [Explorer 1 fast facts](https://www.nasa.gov/missions/explorer/explorer-1-fast-facts/) (read 28 November 2026) | NASA | 14 kg, 203 x 15.9 cm, 354 x 2515 km, re-entered 31 March 1970. The example entry uses the slightly different figures of the simulator's validation case 42. |

## Capture Technology (Active Debris Removal)

| Source | Publisher | Notes |
|---|---|---|
| RemoveDEBRIS mission results | Surrey Space Centre / Airbus | In-orbit demonstration of net and harpoon capture methods. |
| e.Deorbit study | ESA | Feasibility study comparing capture methods (robotic arm, net, tether) for a large derelict target. |
| Electrodynamic tether deorbit studies | NASA / academic literature | Passive deorbit approach using Earth's magnetic field, no propellant. |

## Asteroid-Adjacent Precedent (Containment & Capture)

| Source | Publisher | Notes |
|---|---|---|
| Asteroid Redirect Mission (ARM) concept studies | NASA | Studied "bagging" a small asteroid/boulder for containment and capture — the closest existing precedent to Overby's dustless-containment mining concept, cited in the org README's GPT-5 analysis. |

---

*This table is a starting point, not a complete literature review — that
review is the Phase 1 deliverable itself. Replace "Notes" with specific
findings (dates, figures, quotes) as sources are actually read and
verified, rather than leaving generic descriptions in place.*
