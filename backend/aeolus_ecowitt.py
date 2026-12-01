import os, json, time, urllib.parse, urllib.request
from pathlib import Path

FIELDS = {
    "temperature": ("outdoor", "temperature"),
    "humidity": ("outdoor", "humidity"),
    "pressure": ("pressure", "relative"),
    "wind": ("wind", "wind_speed"),
    "direction": ("wind", "wind_direction"),
    "rain": ("rainfall", "rain_rate"),
    "solar": ("solar_and_uvi", "solar"),
    "uv": ("solar_and_uvi", "uvi"),
}
def main():
    params = {k: os.environ[v] for k,v in {
        "application_key":"ECOWITT_TS_APPLICATION_KEY",
        "api_key":"ECOWITT_TS_API_KEY","mac":"ECOWITT_TS_MAC"}.items()}
    params.update(call_back="all", temp_unitid="1", pressure_unitid="3",
                  wind_speed_unitid="7", rainfall_unitid="12")
    try:
        with urllib.request.urlopen("https://api.ecowitt.net/api/v3/device/real_time?" + urllib.parse.urlencode(params), timeout=30) as response:
            payload = json.load(response)
        if str(payload.get("code")) != "0":
            raise ValueError("API rejected request")
        data = payload["data"]
        values = {}
        for name,(group,key) in FIELDS.items():
            item = data.get(group,{}).get(key,{})
            try:
                value = float(item["value"])
                stamp = int(item["time"])
                unit = str(item.get("unit",""))
                if not __import__("math").isfinite(value) or stamp <= 0:
                    continue
                values[name] = {"value":value,"time":stamp,"unit":unit}
            except (KeyError,ValueError,TypeError):
                continue
        if not values:
            raise ValueError("No usable observations")
        path = Path("data/aeolus/tor-sapienza.json")
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps({"station":"tor-sapienza","observations":values,"retrieved_at":int(time.time())},allow_nan=False),encoding="utf-8")
    except Exception:
        raise SystemExit("Ecowitt acquisition failed; previous observations preserved") from None
if __name__ == "__main__":
    main()
