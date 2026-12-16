# Overby Industries – Space Reclamation & Debris Cleanup
Overby Industries clean sweep program, space debris removal services:

Space debris is no longer just a hazard — it’s one of the greatest bottlenecks to humanity’s growth in space.  

Overby Industries' **Space Reclamation Program** provides an **ethical, sustainable, and profitable solution** to this crisis by combining **autonomous debris removal services** with **mining reclamation technologies**.

We treat orbital debris not as trash, but as **resources waiting to be repurposed**: metals, composites, fragments, fuels — all captured, processed, and reinvested into the space economy.  

- Ethical
- Sustainable
  - Zero-Waste Space Industry

## Mission Overview
- **Clean Orbits** → Guarantee safe flight paths for satellites, stations, crewed missions, and future megastructures.  
- **Reclaim Value** → Convert debris into shielding, alloys, aggregates, or propellants — nothing wasted.  
- **Return on Investment** → Transform a global problem into a long-term recurring service business model.  

> Overby = The authority in **Space Cleanup as a Service (SCaaS)**.
We will need to use C++ (TwinCAT C++/TcCOM modules) or IEC 61131-3 side by side, deployed to Beckhoff's industrial PCs/controllers or PLCnext Technology (Phoenix Contact) — built for exactly this. Native C++ and C# alongside IEC 61131-3.

---

## Features and Business Rationale
Investors and governments are waking up: orbital debris threatens the **$1+ trillion space economy projected by 2040**.  

With **satellite density doubling every decade**, uncontrolled debris risks:  
- Collisions (Kessler Syndrome chain reactions)  
- Loss of billion-dollar assets (comms, military, weather sats)  
- Insurance premiums skyrocketing  

**Overby’s service is clear:**  

- Reduce insurance and legal liability for satellite operators.  
- Offer subscription-style debris clearing for constellations (Starlink, OneWeb, Amazon Kuiper).  
- Governments, ESA, NASA, defense agencies → pay for orbital cleanup as an operational necessity.  
- Captured debris = new **raw resources** sold back into in-space manufacturing economy.  

This is both **impact mission** AND **profitable business vertical**.

- [x] Open architecture
- [x] Professional collaboration standards
- [x] Modular, pluggable, sustainable design

---

## Research Registry (Phase 1, in progress)

The Phase 1 knowledge-consolidation work described in the
[ROADMAP](ROADMAP.md) now has an actual home:

- [`docs/research/`](docs/research/) — bibliography (`sources.md`), a
  capture-technology comparison (`capture-technologies.md`), and an outline
  for the "State of Orbital Debris & Solutions 2026" report.
- [`data/debris-registry.schema.json`](data/debris-registry.schema.json) —
  a JSON Schema for logging tracked objects, using the same `objectType`
  taxonomy as [`telemetry-protocol`](https://github.com/Overby-Industries/telemetry-protocol)'s
  OTF-1 format so an object logged here and a capture event for it stay
  consistent. Validate entries with `python tools/validate.py`.
- [`tools/lifetime.py`](tools/lifetime.py) — how long each entry with an
  orbit would stay up with nothing done to it, in three solar-activity
  atmospheres, and whether that is within 5 and within 25 years. It runs the
  [ion-propulsion-simulator](https://github.com/Overby-Industries/ion-propulsion-simulator)'s
  `abep_sweep`; see
  [`docs/research/orbital-lifetime.md`](docs/research/orbital-lifetime.md)
  for what the answers mean.

## Getting our Tech & Capabilities Started
Our debris cleanup service stands on Overby’s **zero-waste engineering mandate**:

- Autonomous reclamation pods (anchoring, bagging, debris capture)
- Networked swarm coordination (Starlifter OS integration)
- In-situ refining (turn shards into shielding blocks or ingots on-orbit)
- Safe de-orbit disposal when recycling = non-viable
- Transparency via blockchain-backed debris registry (auditable removal logs)

## Open Knowledge Registry
We maintain this repo as an **open knowledge base** for space debris mitigation:  

- Research papers on orbital debris statistics  
- ESA/NASA/JAXA/Korean initiatives for ADR (Active Debris Removal)  
- Proposed tech (harpoons, nets, tethers, drag sails, magnetic capture)  
- Repurposing strategies — converting orbital trash into space economy resources  

PRs, issues, and references from engineers, scientists, policymakers welcome.  
This repo = Overby’s **transparent proof** that we intend to lead.

## Global Impact + ROI
- **For humanity**: Reduce Kessler risk → ensure safe access to orbit.  
- **For investors**: New business vertical, recurring revenues.  
- **For partners**: Safe lanes for mega-constellations, lunar logistics highways, and future asteroid mining returns.  

A clean orbit = a valid return.  
Every **kg of debris removed** = insurance risk eliminated + raw resource reclaimed.

## How You Can Contribute
- Help fund research and prototype pods → [Donate](https://overbyindustries.space#get-involved)  
- Code simulations, swarm logic, capture algos → See issues in this repo  
- Share research references or expertise in orbital dynamics  
- Propose partnerships — insurers, satellite companies, defense

## Contact
[overbyindustries.space](https://overbyindustries.space)  
**founder@overbyindustries.space**  
GitHub Org: [Overby-Industries](https://github.com/Overby-Industries)

---

## License
Open Knowledge → [CC-BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)  
Code → Default [Apache 2.0 License](../LICENSE) (same as org standard)


### Setup
```bash
git clone https://github.com/Overby-Industries/space-reclamation.git
cd space-reclamation
# install dependencies, run build commands
```

## OTF-1 bridge

`tools/otf1_bridge.py` turns a registry entry into an OTF-1 capture `assignment` and sums OTF-1 capture `event`s into a feedstock summary (kg by product + ODCI), so the registry, a reclaimer, and a depot ([`outpost-core`](https://github.com/Overby-Industries/outpost-core)) agree on the same numbers. An assignment's `timestamp` and `acceptBy` are read by OTF-1's own rules and written in its canonical form (UTC, trailing `Z`): an offset is applied, and a time OTF-1 refuses, such as one that an offset carries into the year 10000, or an `acceptBy` that is not after `timestamp`, is refused here too. Tests: `python -m pytest` (set `OTF1_SCHEMA` to a `telemetry-protocol` schema to also validate packets with that repo's own validator, timestamps included).
