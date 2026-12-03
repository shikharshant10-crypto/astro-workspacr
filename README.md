# ASTRA Android-first Web App (PWA)

ASTRA is a responsive installable web app. On Android, open its HTTPS deployment in Chrome and choose **Install app** or **Add to Home screen**.

## Features currently implemented
- Responsive mobile-first interface
- PWA manifest, icons and service worker (offline app shell)
- Vedic sidereal chart using Lahiri ayanamsa and mean lunar node
- Planetary longitudes, nakshatra and pada
- Ascendant and Placidus house cusps
- Planet house assignment against Placidus cusp intervals
- Vimshottari Mahadasha sequence (365.2425-day year approximation)
- Western tropical planetary positions
- Basic Pythagorean numerology
- JSON export

## Local run
Python 3.10+ is required. On Windows PowerShell:
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:8080

## Deploy online
1. Push this folder to a private or public Git repository.
2. Create a new Render Web Service from the repository; the included `render.yaml` and `Dockerfile` define deployment.
3. Wait for `/health` to report `{"status":"ok",...}`.
4. Open the assigned HTTPS URL on Android Chrome.
5. Choose the browser's Install app / Add to Home screen command.

The included service worker caches the application shell. Chart calculations require the server connection; the app shell alone can open offline.

## Birth details
Coordinates must be decimal degrees. Timezone is local UTC offset in hours. Birthplace label is not automatically geocoded. Verify historical timezone/DST for non-India birth dates.

## Calculation limitations
- Swiss Ephemeris Python bindings are used; Swiss ephemeris file availability/licensing must be reviewed for a production deployment.
- Lahiri sidereal zodiac; mean Rahu; Ketu opposite Rahu.
- Placidus houses. House assignment uses cusp-to-next-cusp intervals.
- Vimshottari dasha date spans use a 365.2425-day year approximation, not exact civil-calendar anniversary arithmetic.
- Compatibility endpoint is a preliminary Moon longitude comparison only; not a full Ashtakoota, Manglik or Western synastry calculation.
- No automated location geocoding, live transit feed, full D1–D60 set, KP, Lal Kitab, Panchang or muhurta module yet.
- Astrology and numerology are traditional symbolic systems, not scientifically validated predictions. Not for medical, legal or financial decisions.

## API
`POST /api/chart` JSON:
```json
{"name":"Example","date":"2001-10-20","time":"08:20","timezone":5.5,"latitude":26.45,"longitude":80.33}
```
`POST /api/compatibility` accepts `person_a` and `person_b` birth objects.
