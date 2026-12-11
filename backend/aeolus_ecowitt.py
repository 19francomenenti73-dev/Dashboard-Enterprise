import os, json, time, urllib.parse, urllib.request, urllib.error, re
from pathlib import Path

FIELDS = {
    "temperature": ("outdoor", "temperature"),
    "humidity": ("outdoor", "humidity"),
    "pressure": ("pressure", "relative"),
    "wind": ("wind", "wind_speed"),
    "direction": ("wind", "wind_direction"),
    "rain": ("rainfall", "rain_rate"),
    "rain_daily": ("rainfall", "daily"),
    "solar": ("solar_and_uvi", "solar"),
    "uv": ("solar_and_uvi", "uvi"),
}
def main():
    station = os.environ.get('AEOLUS_STATION', 'tor-sapienza')
    if station not in ('tor-sapienza', 'centocelle'):
        raise SystemExit('Unknown station')
    params = {k: os.environ[v] for k,v in {
        "application_key":"ECOWITT_TS_APPLICATION_KEY",
        "api_key":"ECOWITT_TS_API_KEY","mac":"ECOWITT_TS_MAC"}.items()}
    params = {k: v.strip() for k,v in params.items()}
    if not all(params.values()):
        raise SystemExit("Missing credential")
    params.update(call_back="all")
    try:
        with urllib.request.urlopen("https://api.ecowitt.net/api/v3/device/real_time?" + urllib.parse.urlencode(params), timeout=30) as response:
            payload = json.load(response)
        if str(payload.get("code")) != "0":
            code = str(payload.get("code", ""))
            print("Ecowitt API response code:", code if re.fullmatch(r"-?\d{1,8}", code) else "unknown")
            raise ValueError("API rejected request")
        data = payload["data"]
        print("API accepted request; data type:", type(data).__name__)
        if isinstance(data, list):
            print("Observation list length:", len(data))
            if not data:
                raise SystemExit("Ecowitt returned no observations; check station connectivity and MAC")
            merged = {}
            for entry in data:
                if isinstance(entry, dict):
                    for group in {g for g,k in FIELDS.values()}:
                        if isinstance(entry.get(group), dict):
                            merged.setdefault(group, {}).update(entry[group])
            data = merged
        if not isinstance(data, dict):
            raise SystemExit("Unsupported observation format")
        if isinstance(data, dict):
            print("Recognized groups:", ", ".join(sorted(set(data) & {g for g,k in FIELDS.values()})))
        values = {}
        for name,(group,key) in FIELDS.items():
            item = data.get(group,{}).get(key,{})
            try:
                value = float(item["value"])
                stamp = int(item["time"])
                unit = str(item.get("unit",""))
                if not __import__("math").isfinite(value) or stamp <= 0:
                    continue
                # Normalize only recognized source units; metric values remain unchanged.
                source_unit = unit.strip().lower().replace(" ", "")
                if name == "temperature" and source_unit in ("°f", "ºf", "℉", "f"):
                    value, unit = round((value - 32) * 5 / 9, 1), "°C"
                elif name == "wind" and source_unit == "mph":
                    value, unit = round(value * 1.609344, 2), "km/h"
                elif name == "pressure" and source_unit == "inhg":
                    value, unit = round(value * 33.8638866667, 1), "hPa"
                elif name == "rain" and source_unit in ("in/hr", "in/h", "in/hour"):
                    value, unit = round(value * 25.4, 2), "mm/h"
                if name == "rain_daily" and source_unit in ("in", "inch", "inches"):
                    value, unit = round(value * 25.4, 2), "mm"
                values[name] = {"value":value,"time":stamp,"unit":unit}
            except (KeyError,ValueError,TypeError):
                continue
        if not values:
            raise ValueError("No usable observations")
        path = Path("data/aeolus") / (station + ".json")
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps({"station":station,"observations":values,"retrieved_at":int(time.time())},allow_nan=False),encoding="utf-8")
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"Ecowitt HTTP status: {exc.code}") from None
    except Exception as exc:
        print("Failure type:", type(exc).__name__)
        raise SystemExit("Ecowitt acquisition failed; previous observations preserved") from None
if __name__ == "__main__":
    main()
