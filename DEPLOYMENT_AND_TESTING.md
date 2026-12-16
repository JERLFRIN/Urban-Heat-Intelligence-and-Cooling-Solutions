# Deployment and Two-Laptop Testing

## Architecture

- FastAPI application: `backend/api.py`
- SQLite persistence: `backend/database.py`
- Seed data: `backend/data/pilot_zone.json`
- Weather cache TTL: 900 seconds
- Static Leaflet UI: `sdd_ui/`
- Bengaluru wards: `kengeri-ward`, `indiranagar-ward`, `jayanagar-ward`, `whitefield-ward`, `malleshwaram-ward`

The SQLite database stores ward definitions, OSM feature counts, latest weather, and refresh history. It seeds automatically from `pilot_zone.json` when first initialized.

## Deploy on Render

1. Push the `sdd-specs` branch to GitHub.
2. In Render, choose **New > Blueprint** and select the repository.
3. Render will create:
   - `urban-heat-api`: FastAPI web service
   - `urban-heat-ui`: static site
4. Keep the Blueprint values:
   - API start command: `uvicorn backend.api:app --host 0.0.0.0 --port $PORT`
   - Health check: `/health`
   - `UHI_DB_PATH=/tmp/urban_heat.db`
   - `UHI_WEATHER_TTL_SECONDS=900`
   - `ALLOWED_ORIGINS=*`
5. Open the static site URL and wait for the API health check.

Render free-tier services may sleep. The first API request after inactivity can take several seconds. `/tmp/urban_heat.db` is ephemeral: it is recreated and seeded on service restart. Cached weather can fall back to seeded or stored SQLite values when Open-Meteo is unavailable.

## Cloud Testing From Two Devices

1. Open the deployed static UI.
2. Append the API URL:
   - `https://<your-ui-url>?api=https://<your-api-url>.onrender.com`
3. Confirm the API status tooltip shows the selected backend URL.
4. Reload the page to verify the API override persists through `localStorage`.
5. Test from a second laptop or phone using the same `?api=` URL.
6. Clear or replace the saved override:
   - `?api=reset`
   - `?api=local`

## Same-LAN Two-Laptop Testing

On the host laptop:

```powershell
python -m uvicorn backend.api:app --host 0.0.0.0 --port 8000
python -m http.server 5500 --directory sdd_ui
Get-NetIPAddress -AddressFamily IPv4
```

Allow inbound TCP ports `8000` and `5500` through Windows Defender Firewall if they are blocked.

On the second laptop, open:

```text
http://<HOST_LAN_IP>:5500/?api=http://<HOST_LAN_IP>:8000
```

Keep the host and second laptop on the same LAN. Browser mixed-content rules may block `http://` API access if the static UI itself is loaded through HTTPS.

## Verification Checklist

Run the offline suite:

```powershell
python -m unittest discover -s backend -p "test_*.py"
```

Verify these API endpoints:

- `GET /health`
- `GET /zones`
- `GET /zones/kengeri-ward`
- `POST /simulate`
- `POST /compare`
- `POST /refresh`

Verify the UI:

- The ward overview is sorted by descending hotspot score.
- Clicking a ward row selects the ward and fits/focuses its map bounds.
- Slider changes update the Before/After simulation.
- A zero cooling drop displays `0°C`, not `-0°C`.
- `Compare Presets` loads baseline and preset cooling scenarios.
- `Pin Current Mix` adds named custom mixes and updates the comparison table.
- Manual refresh shows live/fallback status and updates the timestamp.
- Automatic polling runs every 60 seconds without resetting the selected ward or slider values.
- Automatic polling does not re-pan or re-zoom an already inspected map.
