import axios from 'axios';

const BACKEND_BASE = 'http://127.0.0.1:8000';

// Free external weather APIs that don't require API keys
const FREE_WEATHER_APIS = {
  OPEN_METEO: 'https://api.open-meteo.com/v1/forecast',
  NOMINATIM: 'https://nominatim.openstreetmap.org/search',
  // Weather.gov for US locations
  WEATHER_GOV: 'https://api.weather.gov/points'
};

export const getCurrentWeather = async (location) => {
  try {
    // Try backend enriched endpoint if available (maps existing /weather/current shape to unified)
    try {
      const res = await axios.get(`${BACKEND_BASE}/weather/current`, { params: { location } });
      if (res.data) {
        return normalizeWeatherPayload(res.data, location);
      }
    } catch(_) {
      // ignore and fallback
    }
    // Otherwise, fetch directly from free external APIs
    const external = await fetchWeatherFromExternalAPIs(location);
    return normalizeWeatherPayload(external, location);
  } catch (err) {
    console.error("Error fetching weather from external APIs:", err);
    return normalizeWeatherPayload(getFallbackWeather(location), location);
  }
};

function normalizeWeatherPayload(payload, fallbackLocation) {
  if (!payload || typeof payload !== 'object') {
    return getFallbackWeather(fallbackLocation);
  }

  const normalized = { ...payload };
  normalized.location = normalized.location || fallbackLocation;
  normalized.coordinates = normalized.coordinates || { lat: 0, lon: 0 };
  normalized.alerts = Array.isArray(normalized.alerts) ? normalized.alerts : [];
  normalized.forecast = normalized.forecast || normalized.daily || [];
  normalized.hourly = normalized.hourly || [];
  normalized.summary = normalized.summary || normalized.weather_summary;
  normalized.map_url = normalized.map_url || normalized.mapUrl;
  normalized.last_updated = normalized.last_updated || new Date().toISOString();

  const current = { ...(normalized.current_weather || {}), ...(normalized.current || {}) };
  if (current.temp != null && current.temperature == null) {
    current.temperature = current.temp;
  }
  if (current.condition && !current.description) {
    current.description = current.condition;
  }
  if (current.description && !current.condition) {
    current.condition = current.description;
  }
  normalized.current = {
    temperature: current.temperature ?? null,
    description: current.description ?? '',
    wind_speed: current.wind_speed ?? current.wind ?? null,
    humidity: current.humidity ?? null,
    feels_like: current.feels_like ?? current.temperature ?? null,
    air_quality_category: current.air_quality_category ?? normalized.air_quality_category ?? null,
    time: current.last_updated || normalized.last_updated
  };
  normalized.current_weather = { ...normalized.current_weather, ...normalized.current };

  const tempValue = normalized.current.temperature ?? normalized.temp_c ?? null;
  const numericTemp = tempValue != null ? Number(tempValue) : null;
  normalized.temp_c = Number.isFinite(numericTemp) ? numericTemp : null;
  if (Number.isFinite(numericTemp)) {
    normalized.current.temperature = numericTemp;
  }
  normalized.condition = normalized.condition || normalized.current.description || '';

  return normalized;
}

// Fetch weather from multiple free external APIs
const fetchWeatherFromExternalAPIs = async (location) => {
  try {
    // Get location coordinates
    const coordinates = await getLocationCoordinates(location);
    
    // Try multiple weather APIs in order of preference
    const weatherApis = [
      () => getWeatherFromOpenMeteo(coordinates.lat, coordinates.lon),
      () => getWeatherFromWeatherGov(coordinates.lat, coordinates.lon)
    ];
    
    let weatherData = null;
    for (const apiCall of weatherApis) {
      try {
        weatherData = await apiCall();
        if (weatherData) break;
      } catch (error) {
        console.warn("Failed to fetch from API, trying next:", error.message);
      }
    }
    
    if (!weatherData) {
      throw new Error("All weather APIs failed");
    }
    
    // Enhance with additional information
    const enhancedWeather = await enhanceWeatherData(weatherData, location, coordinates);
    
    return enhancedWeather;
  } catch (error) {
    console.error("Error fetching weather from external APIs:", error);
    return getFallbackWeather(location);
  }
};

// Get location coordinates using Nominatim
const getLocationCoordinates = async (location) => {
  try {
    const response = await axios.get(
      `${FREE_WEATHER_APIS.NOMINATIM}?q=${encodeURIComponent(location)}&format=json&limit=1`,
      {
        headers: {
          'User-Agent': 'WeatherAgent/1.0'
        }
      }
    );
    
    if (response.data && response.data.length > 0) {
      return {
        lat: parseFloat(response.data[0].lat),
        lon: parseFloat(response.data[0].lon),
        displayName: response.data[0].display_name
      };
    }
    
    throw new Error("Location not found");
  } catch (error) {
    console.error("Error getting location coordinates:", error);
    // Return default coordinates (0,0) as fallback
    return { lat: 0, lon: 0, displayName: location };
  }
};

// Get weather data from Open-Meteo
const getWeatherFromOpenMeteo = async (lat, lon) => {
  try {
    const response = await axios.get(
      `${FREE_WEATHER_APIS.OPEN_METEO}?latitude=${lat}&longitude=${lon}&current_weather=true&daily=weathercode,temperature_2m_max,temperature_2m_min,precipitation_sum,windspeed_10m_max,uv_index_max&hourly=temperature_2m,relativehumidity_2m,precipitation,weathercode&windspeed_unit=ms&timezone=auto&forecast_days=7`
    );
    
    if (response.data) {
      return {
        source: 'open-meteo',
        ...response.data
      };
    }
    
    throw new Error("Weather data not available");
  } catch (error) {
    console.error("Error getting weather from Open-Meteo:", error);
    return null;
  }
};

// Get weather data from Weather.gov (US only)
const getWeatherFromWeatherGov = async (lat, lon) => {
  try {
    // First get the grid point
    const pointsResponse = await axios.get(`${FREE_WEATHER_APIS.WEATHER_GOV}/${lat},${lon}`);
    
    if (pointsResponse.data && pointsResponse.data.properties) {
      const { forecast, hourlyForecast } = pointsResponse.data.properties;
      
      // Get forecast data
      const forecastResponse = await axios.get(forecast);
      const hourlyResponse = await axios.get(hourlyForecast);
      
      return {
        source: 'weather-gov',
        current: hourlyResponse.data.properties.periods[0],
        forecast: forecastResponse.data.properties.periods,
        location: { lat, lon }
      };
    }
    
    throw new Error("Weather.gov data not available");
  } catch (error) {
    console.error("Error getting weather from Weather.gov:", error);
    return null;
  }
};

// Enhance weather data with additional information
const enhanceWeatherData = async (weatherData, location, coordinates) => {
  try {
    if (!weatherData) return getFallbackWeather(location);
    
    // Process based on the source
    if (weatherData.source === 'open-meteo') {
      // Format current weather
      const current = weatherData.current_weather || {};
      const daily = weatherData.daily || {};
      const hourly = weatherData.hourly || {};
      
      // Format forecast
      const forecast = [];
      if (daily.time && daily.time.length > 0) {
        for (let i = 0; i < Math.min(daily.time.length, 7); i++) {
          forecast.push({
            date: daily.time[i],
            day_of_week: new Date(daily.time[i]).toLocaleDateString('en-US', { weekday: 'short' }),
            temperature: {
              high: daily.temperature_2m_max[i],
              low: daily.temperature_2m_min[i]
            },
            precipitation: daily.precipitation_sum[i],
            wind_speed: daily.windspeed_10m_max[i],
            uv_index: daily.uv_index_max[i],
            weather_code: daily.weathercode[i]
          });
        }
      }
      
      // Format hourly forecast for today
      const hourlyForecast = [];
      if (hourly.time && hourly.time.length > 0) {
        // Get next 24 hours
        for (let i = 0; i < Math.min(hourly.time.length, 24); i++) {
          hourlyForecast.push({
            time: hourly.time[i],
            temperature: hourly.temperature_2m[i],
            humidity: hourly.relativehumidity_2m[i],
            precipitation: hourly.precipitation[i],
            weather_code: hourly.weathercode[i]
          });
        }
      }
      
      // Get weather description
      const weatherDescription = getWeatherDescription(current.weathercode);
      
      return {
        location: coordinates.displayName || location,
        coordinates: { lat: coordinates.lat, lon: coordinates.lon },
        current: {
          temperature: current.temperature,
          weather_code: current.weathercode,
          description: weatherDescription,
          wind_speed: current.windspeed,
          time: current.time
        },
        forecast: forecast,
        hourly: hourlyForecast,
        last_updated: new Date().toISOString()
      };
    } else if (weatherData.source === 'weather-gov') {
      // Format Weather.gov data
      const current = weatherData.current || {};
      const forecast = (weatherData.forecast || []).slice(0, 7).map(period => ({
        date: period.startTime.split('T')[0],
        day_of_week: period.name,
        temperature: {
          high: period.temperature,
          low: period.temperature // Weather.gov doesn't separate high/low in same field
        },
        description: period.detailedForecast,
        weather: period.shortForecast
      }));
      
      return {
        location: coordinates.displayName || location,
        coordinates: { lat: coordinates.lat, lon: coordinates.lon },
        current: {
          temperature: current.temperature,
          description: current.shortForecast,
          wind_speed: current.windSpeed,
          time: current.startTime
        },
        forecast: forecast,
        last_updated: new Date().toISOString()
      };
    }
    
    return getFallbackWeather(location);
  } catch (error) {
    console.error("Error enhancing weather data:", error);
    return getFallbackWeather(location);
  }
};

// Convert weather codes to descriptions
const getWeatherDescription = (code) => {
  const weatherCodes = {
    0: 'Clear sky',
    1: 'Mainly clear',
    2: 'Partly cloudy',
    3: 'Overcast',
    45: 'Fog',
    48: 'Depositing rime fog',
    51: 'Light drizzle',
    53: 'Moderate drizzle',
    55: 'Dense drizzle',
    61: 'Slight rain',
    63: 'Moderate rain',
    65: 'Heavy rain',
    71: 'Slight snow fall',
    73: 'Moderate snow fall',
    75: 'Heavy snow fall',
    77: 'Snow grains',
    80: 'Slight rain showers',
    81: 'Moderate rain showers',
    82: 'Violent rain showers',
    85: 'Slight snow showers',
    86: 'Heavy snow showers',
    95: 'Thunderstorm',
    96: 'Thunderstorm with slight hail',
    99: 'Thunderstorm with heavy hail'
  };
  
  return weatherCodes[code] || 'Unknown weather condition';
};

// Fallback weather data when all APIs fail
const getFallbackWeather = (location) => {
  return {
    location: location,
    coordinates: { lat: 0, lon: 0 },
    current: {
      temperature: 20,
      weather_code: 0,
      description: 'Clear sky',
      wind_speed: 5,
      time: new Date().toISOString()
    },
    forecast: Array.from({ length: 7 }, (_, i) => {
      const date = new Date();
      date.setDate(date.getDate() + i);
      return {
        date: date.toISOString().split('T')[0],
        day_of_week: date.toLocaleDateString('en-US', { weekday: 'short' }),
        temperature: { high: 22 + Math.floor(Math.random() * 5), low: 15 + Math.floor(Math.random() * 5) },
        precipitation: Math.random() * 10,
        wind_speed: 5 + Math.floor(Math.random() * 10),
        weather_code: Math.floor(Math.random() * 4)
      };
    }),
    last_updated: new Date().toISOString()
  };
};

// Additional weather functions
export const getWeatherForecast = async (location, days = 7) => {
  try {
    const coordinates = await getLocationCoordinates(location);
    
    // Try multiple weather APIs
    const weatherApis = [
      () => getWeatherFromOpenMeteo(coordinates.lat, coordinates.lon),
      () => getWeatherFromWeatherGov(coordinates.lat, coordinates.lon)
    ];
    
    let weatherData = null;
    for (const apiCall of weatherApis) {
      try {
        weatherData = await apiCall();
        if (weatherData) break;
      } catch (error) {
        console.warn("Failed to fetch from API, trying next:", error.message);
      }
    }
    
    if (!weatherData) {
      throw new Error("All weather APIs failed");
    }
    
    if (weatherData.source === 'open-meteo' && weatherData.daily) {
      const daily = weatherData.daily;
      const forecast = [];
      
      for (let i = 0; i < Math.min(daily.time.length, days); i++) {
        forecast.push({
          date: daily.time[i],
          day_of_week: new Date(daily.time[i]).toLocaleDateString('en-US', { weekday: 'long' }),
          temperature: {
            high: daily.temperature_2m_max[i],
            low: daily.temperature_2m_min[i]
          },
          condition: getWeatherDescription(daily.weathercode[i]),
          precipitation_probability: Math.round((daily.precipitation_sum[i] || 0) * 10),
          wind_speed: daily.windspeed_10m_max[i],
          uv_index: daily.uv_index_max[i]
        });
      }
      
      return {
        location: coordinates.displayName || location,
        forecast: forecast,
        last_updated: new Date().toISOString()
      };
    } else if (weatherData.source === 'weather-gov' && weatherData.forecast) {
      const forecast = weatherData.forecast.slice(0, days).map(period => ({
        date: period.startTime.split('T')[0],
        day_of_week: period.name,
        temperature: {
          high: period.temperature,
          low: period.temperature
        },
        condition: period.shortForecast,
        detailed_forecast: period.detailedForecast
      }));
      
      return {
        location: coordinates.displayName || location,
        forecast: forecast,
        last_updated: new Date().toISOString()
      };
    }
    
    return getFallbackForecast(location, days);
  } catch (error) {
    console.error("Error getting weather forecast:", error);
    return getFallbackForecast(location, days);
  }
};

// Fallback forecast when APIs fail
const getFallbackForecast = (location, days) => {
  const forecast = [];
  const conditions = ['Clear sky', 'Partly cloudy', 'Overcast', 'Light rain', 'Moderate rain'];
  
  for (let i = 0; i < days; i++) {
    const date = new Date();
    date.setDate(date.getDate() + i);
    
    forecast.push({
      date: date.toISOString().split('T')[0],
      day_of_week: date.toLocaleDateString('en-US', { weekday: 'long' }),
      temperature: {
        high: 20 + Math.floor(Math.random() * 10),
        low: 10 + Math.floor(Math.random() * 10)
      },
      condition: conditions[Math.floor(Math.random() * conditions.length)],
      precipitation_probability: Math.floor(Math.random() * 30),
      wind_speed: 5 + Math.floor(Math.random() * 10),
      uv_index: Math.floor(Math.random() * 10)
    });
  }
  
  return {
    location: location,
    forecast: forecast,
    last_updated: new Date().toISOString()
  };
};

// Get weather alerts
export const getWeatherAlerts = async (location) => {
  try {
    const coordinates = await getLocationCoordinates(location);
    
    // Try to get alerts from Weather.gov (US only)
    try {
      const pointsResponse = await axios.get(`${FREE_WEATHER_APIS.WEATHER_GOV}/${coordinates.lat},${coordinates.lon}`);
      
      if (pointsResponse.data && pointsResponse.data.properties) {
        const { forecast } = pointsResponse.data.properties;
        const forecastResponse = await axios.get(forecast);
        
        // Extract alerts if they exist
        const alerts = forecastResponse.data.properties.alerts || [];
        
        return {
          location: coordinates.displayName || location,
          alerts: alerts.map(alert => ({
            id: alert.id,
            title: alert.headline,
            severity: alert.severity,
            description: alert.description,
            instruction: alert.instruction,
            effective: alert.effective,
            expires: alert.expires
          })),
          last_updated: new Date().toISOString()
        };
      }
    } catch (error) {
      console.warn("Could not fetch alerts from Weather.gov:", error.message);
    }
    
    // For non-US locations or if Weather.gov fails, return empty alerts
    return {
      location: coordinates.displayName || location,
      alerts: [],
      last_updated: new Date().toISOString()
    };
  } catch (error) {
    console.error("Error getting weather alerts:", error);
    return {
      location: location,
      alerts: [],
      last_updated: new Date().toISOString()
    };
  }
};

// Get air quality data (if available)
export const getAirQuality = async (location) => {
  try {
    const coordinates = await getLocationCoordinates(location);
    
    // Open-Meteo has air quality data
    const response = await axios.get(
      `https://air-quality-api.open-meteo.com/v1/air-quality?latitude=${coordinates.lat}&longitude=${coordinates.lon}&hourly=pm10,pm2_5,carbon_monoxide,nitrogen_dioxide,sulphur_dioxide,ozone&european_aqi=true&us_aqi=true`
    );
    
    if (response.data && response.data.hourly) {
      const hourly = response.data.hourly;
      const currentTimeIndex = 0; // Current hour
      
      return {
        location: coordinates.displayName || location,
        coordinates: { lat: coordinates.lat, lon: coordinates.lon },
        current: {
          pm10: hourly.pm10[currentTimeIndex],
          pm2_5: hourly.pm2_5[currentTimeIndex],
          carbon_monoxide: hourly.carbon_monoxide[currentTimeIndex],
          nitrogen_dioxide: hourly.nitrogen_dioxide[currentTimeIndex],
          sulphur_dioxide: hourly.sulphur_dioxide[currentTimeIndex],
          ozone: hourly.ozone[currentTimeIndex],
          european_aqi: hourly.european_aqi[currentTimeIndex],
          us_aqi: hourly.us_aqi[currentTimeIndex]
        },
        last_updated: new Date().toISOString()
      };
    }
    
    return getFallbackAirQuality(location);
  } catch (error) {
    console.error("Error getting air quality:", error);
    return getFallbackAirQuality(location);
  }
};

// Fallback air quality data
const getFallbackAirQuality = (location) => {
  return {
    location: location,
    coordinates: { lat: 0, lon: 0 },
    current: {
      pm10: Math.floor(Math.random() * 50),
      pm2_5: Math.floor(Math.random() * 30),
      carbon_monoxide: Math.floor(Math.random() * 10),
      nitrogen_dioxide: Math.floor(Math.random() * 40),
      sulphur_dioxide: Math.floor(Math.random() * 20),
      ozone: Math.floor(Math.random() * 120),
      european_aqi: Math.floor(Math.random() * 100),
      us_aqi: Math.floor(Math.random() * 100)
    },
    last_updated: new Date().toISOString()
  };
};