# Orbital lifetime of registry entries

Which objects come down by themselves, and how soon, and so which are worth a reclamation craft's push? [`tools/lifetime.py`](../../tools/lifetime.py) answers it for registry entries with an orbit, using the lifetime model of the [ion-propulsion-simulator](https://github.com/Overby-Industries/ion-propulsion-simulator) (version 0.2.0 or newer; its [`docs/LIFETIME.md`](https://github.com/Overby-Industries/ion-propulsion-simulator/blob/main/docs/LIFETIME.md) says what it computes and how it was checked).

**The answers are sensitivities, not forecasts.** Read [How far to trust it](#how-far-to-trust-it) before quoting one.

## What an entry needs

Optional fields of [`data/debris-registry.schema.json`](../../data/debris-registry.schema.json):

| Field | Needed? | What the tool does without it |
|---|---|---|
| `perigeeAltitude_km` | yes | not computed |
| `estimatedMass_kg` | yes | not computed |
| `crossSection_m2` | yes | not computed. It is the mean area facing the air: for a tumbling convex body, a quarter of its surface (Cauchy). The size class is too coarse to guess it from, so the tool does not |
| `apogeeAltitude_km` | no | a circular orbit at the perigee's altitude, and the table says so |
| `inclination_deg` | no | 51.6, and the table says so |
| `dragCoefficient` | no | 2.2, and the table says so |

Altitudes are above the Earth's equatorial radius (6378.137 km). A published orbit is often an average of many orbits; the model takes it as the orbit at one instant, which moves a lifetime by several percent.

## Run it

Build the simulator and point the tool at its `abep_sweep`:

```bash
git clone https://github.com/Overby-Industries/ion-propulsion-simulator.git
cmake -S ion-propulsion-simulator -B ion-propulsion-simulator/build -DCMAKE_BUILD_TYPE=Release
cmake --build ion-propulsion-simulator/build --config Release
export ABEP_SWEEP=$PWD/ion-propulsion-simulator/build/abep_sweep     # on Windows: ...\build\Release\abep_sweep.exe

python tools/lifetime.py                                             # the entries in data/examples/
python tools/lifetime.py my_entries/ --format csv --out lifetimes.csv
```

Each computed object is flown in the low, moderate and high long-term solar-activity atmospheres (ECSS-E-ST-10-04C), down to 120 km, looking 25 years ahead (`--years` for more). An object that stays up takes about 15 seconds a profile.

## What the answer means

- **Within 5 years** and **within 25 years** say `yes` only if the object comes down within that time in all three profiles, `no` if in none of them, and `depends on the Sun` otherwise. Nobody knows which profile the Sun will follow over years to come.
- An orbit whose perigee is at or above 900 km, where the atmosphere tables end, is not run: it is listed as more than 25 years, "above the model's air", and no number is given.
- The two limits: ESA states that current debris mitigation guidelines keep a satellite or rocket body in low Earth orbit no longer than 25 years after its end of life, and that its own limit for new ESA missions is 5 years ([sources](sources.md#orbital-lifetime)). Both are about disposal after a mission: for an object already in orbit, "within 25 years by drag alone" is a comparison, not a statement of compliance.

## An example

The two historical entries, with the simulator at 0.2.0:

| Object | Perigee x apogee, km | Mass, kg | Cross-section, m^2 | Low | Moderate | High | Within 5 years | Within 25 years |
|---|---:|---:|---:|---:|---:|---:|---|---|
| historical-explorer-1 | 358 x 2550 | 13.97 | 0.251 | > 25 y | 9.9 y | 3.9 y | depends on the Sun | depends on the Sun |
| historical-sputnik-1 | 215 x 939 | 83.6 | 0.264 | 2.0 y | 249 d | 155 d | yes | yes |

Explorer 1 stayed up 12.2 years, and Sputnik 1 92 days.

## How far to trust it

- **One atmosphere for the whole life.** The Sun's activity rises and falls over about eleven years, and no fixed profile follows it. Explorer 1's real 12.2 years lies inside the model's bracket, but the bracket runs from 3.9 years to more than 25.
- **The model can be wrong by more than the bracket shows.** Sputnik 1 came down after 92 days; the model keeps it up 155 days in the high profile, and 132 even at the highest short-term activity. The simulator records this miss as an open finding.
- **The object is a guess too.** The cross-section of a tumbling or broken object and its drag coefficient are assumptions, and the lifetime goes about as their product over the mass.
- **Left out:** solar radiation pressure and the pull of the Sun and the Moon, which matter for high orbits, light objects with large areas, and eccentric orbits.
