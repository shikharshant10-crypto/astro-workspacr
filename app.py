from datetime import datetime, timezone, timedelta
from flask import Flask, render_template, request, jsonify
import swisseph as swe
import math
import os

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024
PLANETS = [
    ("Sun", swe.SUN), ("Moon", swe.MOON), ("Mars", swe.MARS),
    ("Mercury", swe.MERCURY), ("Jupiter", swe.JUPITER),
    ("Venus", swe.VENUS), ("Saturn", swe.SATURN),
    ("Rahu", swe.MEAN_NODE)
]
SIGNS = ["Aries","Taurus","Gemini","Cancer","Leo","Virgo","Libra","Scorpio","Sagittarius","Capricorn","Aquarius","Pisces"]
NAKSHATRAS = [
    "Ashwini","Bharani","Krittika","Rohini","Mrigashira","Ardra","Punarvasu",
    "Pushya","Ashlesha","Magha","Purva Phalguni","Uttara Phalguni","Hasta",
    "Chitra","Swati","Vishakha","Anuradha","Jyeshtha","Mula","Purva Ashadha",
    "Uttara Ashadha","Shravana","Dhanishta","Shatabhisha","Purva Bhadrapada",
    "Uttara Bhadrapada","Revati"
]
DASHA_LORDS = ["Ketu","Venus","Sun","Moon","Mars","Rahu","Jupiter","Saturn","Mercury"]
DASHA_YEARS = [7,20,6,10,7,18,16,19,17]
DASHA_MAP = dict(zip(DASHA_LORDS, DASHA_YEARS))
FLAGS = swe.FLG_SWIEPH | swe.FLG_SPEED
SID_FLAGS = FLAGS | swe.FLG_SIDEREAL

def norm(x): return x % 360.0
def sign_info(lon):
    lon = norm(lon); idx = int(lon // 30)
    return {"sign": SIGNS[idx], "degree": round(lon % 30, 4), "longitude": round(lon, 4)}
def nakshatra_info(lon):
    span = 360/27; idx = int(norm(lon)/span); within = norm(lon) - idx*span
    pada = min(4, int(within/(span/4))+1)
    return {"name": NAKSHATRAS[idx], "index": idx, "pada": pada, "progress": round(within/span, 6)}
def jd_from_local(date_s, time_s, tz_hours):
    dt = datetime.strptime(date_s + " " + time_s, "%Y-%m-%d %H:%M")
    utc = dt - timedelta(hours=float(tz_hours))
    hour = utc.hour + utc.minute/60 + utc.second/3600
    return swe.julday(utc.year, utc.month, utc.day, hour, swe.GREG_CAL), utc
def calc_planet(jd, pid, sidereal=False):
    flags = SID_FLAGS if sidereal else FLAGS
    xx, ret = swe.calc_ut(jd, pid, flags)
    return {"longitude": norm(xx[0]), "speed": xx[3], "retrograde": xx[3] < 0}
def dasha_at_birth(moon_lon, birth_jd):
    nk = nakshatra_info(moon_lon)
    span = 360/27
    elapsed_fraction = ((norm(moon_lon) % span) / span)
    lord_idx = nk["index"] % 9
    lord = DASHA_LORDS[lord_idx]
    balance = DASHA_YEARS[lord] * (1-elapsed_fraction)
    # Approximate calendar years using tropical year; precise boundary uses civil calendar conventions.
    start = birth_jd
    sequence = []
    first = (lord_idx, balance)
    cursor = start
    for j in range(9):
        idx = (lord_idx+j) % 9
        years = balance if j == 0 else DASHA_YEARS[idx]
        sequence.append({"lord":DASHA_LORDS[idx],"years":round(years,4),
                         "start_jd":cursor,"end_jd":cursor+years*365.2425})
        cursor += years*365.2425
    return sequence
def jd_iso(jd):
    y,m,d,h = swe.revjul(jd, swe.GREG_CAL)
    hh=int(h); mm=int((h-hh)*60)
    return f"{y:04d}-{m:02d}-{d:02d} {hh:02d}:{mm:02d} UTC"
def numerology(name, date_s):
    def reduce_num(n, keep_master=True):
        while n > 9 and not (keep_master and n in (11,22,33)):
            n = sum(int(c) for c in str(n))
        return n
    digits = [int(c) for c in date_s if c.isdigit()]
    life = reduce_num(sum(digits))
    mapping = {c:i for i, chars in enumerate(["","ABC","DEF","GHI","JKL","MNO","PQRS","TUV","WXYZ"],1) for c in chars}
    name_total = sum(mapping.get(c.upper(),0) for c in name if c.isalpha())
    return {"life_path":life, "expression":reduce_num(name_total), "method":"Pythagorean; master numbers 11, 22 and 33 retained"}
def build_chart(data):
    jd, utc = jd_from_local(data["date"], data["time"], data.get("timezone", 5.5))
    lat, lon = float(data["latitude"]), float(data["longitude"])
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Latitude or longitude is outside valid bounds.")
    swe.set_sid_mode(swe.SIDM_LAHIRI)
    sid = {name:calc_planet(jd,pid,True) for name,pid in PLANETS}
    tropical = {name:calc_planet(jd,pid,False) for name,pid in PLANETS}
    # Ketu is exactly opposite the selected Rahu node.
    sid["Ketu"] = {"longitude":norm(sid["Rahu"]["longitude"]+180),"speed":sid["Rahu"]["speed"],"retrograde":True}
    tropical["Ketu"] = {"longitude":norm(tropical["Rahu"]["longitude"]+180),"speed":tropical["Rahu"]["speed"],"retrograde":True}
    hsys = b'P'
    cusps, ascmc = swe.houses_ex(jd, lat, lon, hsys, swe.FLG_SIDEREAL)
    asc = norm(ascmc[0])
    planets = {}
    for name, p in sid.items():
        info = sign_info(p["longitude"])
        planets[name] = {**info, "nakshatra":nakshatra_info(p["longitude"]),
                         "retrograde":p["retrograde"], "speed":round(p["speed"],6),
                         "house": (int((norm(p["longitude"]-asc))/30)+1)}
    houses = [{"house":i+1, **sign_info(c)} for i,c in enumerate(cusps)]
    # Assign each planet to the actual Placidus cusp interval, including wraparound.
    cusp_lons = [norm(c) for c in cusps]
    def placidus_house(longitude):
        longitude = norm(longitude)
        for i, start_cusp in enumerate(cusp_lons):
            end_cusp = cusp_lons[(i + 1) % 12]
            span = norm(end_cusp - start_cusp)
            offset = norm(longitude - start_cusp)
            if offset < span or math.isclose(offset, span, abs_tol=1e-8):
                return i + 1
        return 12
    for name, p in sid.items():
        planets[name]["house"] = placidus_house(p["longitude"])
    dasha = dasha_at_birth(sid["Moon"]["longitude"], jd)
    return {
        "birth_utc":utc.isoformat()+"Z", "ayanamsa":round(swe.get_ayanamsa_ut(jd),6),
        "ascendant":sign_info(asc), "ascendant_nakshatra":nakshatra_info(asc),
        "planets":planets, "houses":houses, "vimshottari_mahadasha":dasha,
        "western_tropical":{k:{**sign_info(v["longitude"]),"retrograde":v["retrograde"]} for k,v in tropical.items()},
        "numerology":numerology(data.get("name",""),data["date"]),
        "calculation_notes":[
            "Vedic positions use Swiss Ephemeris with Lahiri ayanamsa and mean lunar node.",
            "House cusps use the Placidus system; whole-sign house interpretation is not substituted.",
            "Vimshottari sequence dates use a 365.2425-day year approximation.",
            "Astrological interpretations are traditional/symbolic and are not scientifically validated."
        ]
    }

@app.get("/")
def home(): return render_template("index.html")

@app.get("/manifest.webmanifest")
def manifest():
    return app.send_static_file("manifest.webmanifest")

@app.get("/sw.js")
def service_worker():
    response = app.send_static_file("sw.js")
    response.headers["Service-Worker-Allowed"] = "/"
    response.headers["Cache-Control"] = "no-cache"
    return response

@app.get("/health")
def health():
    return jsonify({"status":"ok","service":"ASTRA","version":"1.1.0"})
@app.post("/api/chart")
def chart():
    try:
        data=request.get_json(force=True)
        required=["date","time","latitude","longitude"]
        missing=[k for k in required if not data.get(k)]
        if missing: return jsonify({"error":"Missing: "+", ".join(missing)}),400
        return jsonify(build_chart(data))
    except Exception as e:
        return jsonify({"error":str(e)}),400

@app.post("/api/compatibility")
def compatibility():
    try:
        a=build_chart(request.json["person_a"]); b=build_chart(request.json["person_b"])
        moon_a=a["planets"]["Moon"]; moon_b=b["planets"]["Moon"]
        diff=abs(moon_a["longitude"]-moon_b["longitude"]); diff=min(diff,360-diff)
        return jsonify({"moon_separation_degrees":round(diff,2),
          "nakshatra_a":moon_a["nakshatra"],"nakshatra_b":moon_b["nakshatra"],
          "note":"This is a preliminary Moon-position comparison, not a complete Ashtakoota or synastry score."})
    except Exception as e: return jsonify({"error":str(e)}),400

if __name__ == "__main__":
    app.run(host="0.0.0.0",port=int(os.environ.get("PORT", "8080")),debug=False)
