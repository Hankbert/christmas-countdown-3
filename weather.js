// Thorndale, Ontario weather from Open-Meteo. No API key.
// Postal code N0M 2P0, Thames Centre. The zone is still America/Toronto (Eastern).
// https://open-meteo.com/ — WMO weather interpretation codes.

const THORNDALE = {
  name: "Thorndale",
  latitude: 43.1042,
  longitude: -81.1547,
};

export function codeToKind(code) {
  if (code === 0 || code === 1) return "clear";
  if (code === 2 || code === 3 || code === 45 || code === 48) return "overcast";
  if ((code >= 51 && code <= 67) || (code >= 80 && code <= 82) || (code >= 95 && code <= 99)) {
    return "rain";
  }
  if ((code >= 71 && code <= 77) || code === 85 || code === 86) return "snow";
  return "overcast";
}

export function weatherUrl() {
  const params = new URLSearchParams({
    latitude: String(THORNDALE.latitude),
    longitude: String(THORNDALE.longitude),
    current: "temperature_2m,weather_code",
    timezone: "America/Toronto",
    forecast_days: "1",
  });
  return `https://api.open-meteo.com/v1/forecast?${params.toString()}`;
}

export async function fetchThorndaleWeather(fetchImpl = fetch) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 5000);
  try {
    const response = await fetchImpl(weatherUrl(), { signal: controller.signal });
    if (!response.ok) throw new Error(`weather ${response.status}`);
    const data = await response.json();
    const code = data?.current?.weather_code;
    const celsius = data?.current?.temperature_2m;
    if (typeof code !== "number" || typeof celsius !== "number") {
      throw new Error("weather shape");
    }
    return { kind: codeToKind(code), celsius, code };
  } finally {
    clearTimeout(timer);
  }
}

export function formatWeather(weather) {
  const labels = {
    clear: "Clear",
    overcast: "Overcast",
    rain: "Rain",
    snow: "Snow",
  };
  const rounded = Math.round(weather.celsius);
  const sign = rounded < 0 ? "−" : "";
  return `${THORNDALE.name} · ${labels[weather.kind]} · ${sign}${Math.abs(rounded)}°C`;
}
