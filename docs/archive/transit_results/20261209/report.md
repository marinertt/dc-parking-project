# Southwest transit screen: 20261209

Boarding window: 19:00:00–21:00:00, America/New_York. Study rectangle: (-77.028, 38.872, -77.012, 38.883).

| Mode | Route | Name | Boarding trips | Direct destination stops/stations |
|---|---|---|---:|---:|
| bus | C11 | S Capitol St | 13 | 50 |
| bus | C55 | Union Station-L'Enfant Plaza | 9 | 30 |
| bus | D50 | 14 St | 15 | 35 |
| rail | GREEN | Green | 40 | 20 |

## Interpretation

Routes have at least one scheduled, regular pickup inside the study rectangle in the boarding window. Count each route once, not once per direction or trip. Trips use the selected service date, including calendar exceptions.

Destination stops are downstream on the same boarded trip; arrival can occur after the boarding window. Rail platforms are combined using parent stations. Destination counts overlap across routes and must not be added. These are served stops, not measured neighborhood areas or confirmed door-to-door accessibility.

Frequency is scheduled departure spacing at each local stop, route and direction. Only gaps between departures within the window are measured; boundary waits and real-world reliability are unknown. The 20-minute flag is a screening choice, not an agency standard.

This screen does not validate walking access, station entrance hours, platform access, transfers, return trips or disruptions. A route crossing the rectangle without an eligible stop is excluded. Next: connect residential origins to pedestrian paths and overlay destination catchments with neighborhood boundaries; use a timetable router for usable one-transfer connections.

Source: https://www.wmata.com/about/developers.html. Feed hashes and versions are in manifest.json.
