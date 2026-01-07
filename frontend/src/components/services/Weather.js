import React, { useState, useEffect } from "react";
import styled from "styled-components";
import { HiCloud, HiRefresh, HiClipboardCopy, HiShare } from "react-icons/hi";
import { FaSun, FaMoon } from 'react-icons/fa';
import { FaThermometerHalf, FaCloudSun, FaTint, FaWind } from "react-icons/fa";
import { getCurrentWeather } from '../../services/weatherApi';

// Backend + external enriched fields we now expect:
// current: { temperature, description, wind_speed, time }
// forecast: [{ date, day_of_week, temperature:{high,low}, precipitation, wind_speed, uv_index, weather_code }]
// hourly: [{ time, temperature, humidity, precipitation, weather_code }]
// (Agent endpoint additionally returns severe_flags, summary, map_url, air_quality_category, sunrise/sunset, uv_index, etc.)

// ---------------- Styled Components with Glass Design ----------------
const Wrapper = styled.div`
  padding: 2rem;
  min-height: 100vh;
  background: linear-gradient(135deg, #1e293b, #0f172a);
  display: flex;
  justify-content: center;
  align-items: center;
`;

const Card = styled.div`
  background: var(--glass);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-xl);
  padding: 1.5rem;
  width: 100%;
  max-width: 360px;
  color: var(--text-primary);
  box-shadow: var(--shadow-lg);
  transition: transform 0.3s ease;
  
  &:hover { 
    transform: scale(1.02); 
  }
  
  @media (prefers-color-scheme: dark) {
    color: white;
  }
`;

const Title = styled.h2`
  font-size: 1.25rem;
  font-weight: 700;
  display: flex;
  align-items: center;
  gap: 0.5rem;
  margin-bottom: 1rem;
  color: var(--primary-color);
`;

const Input = styled.input`
  width: 100%;
  padding: 0.5rem;
  border-radius: var(--radius-md);
  border: 1px solid var(--glass-border);
  margin-bottom: 1rem;
  font-size: 0.875rem;
  outline: none;
  background: rgba(255, 255, 255, 0.7);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  
  &:focus {
    border-color: var(--primary-color);
    box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.1);
    background: rgba(255, 255, 255, 0.9);
  }
  
  @media (prefers-color-scheme: dark) {
    background: rgba(255, 255, 255, 0.1);
    color: white;
    
    &:focus {
      background: rgba(255, 255, 255, 0.15);
    }
  }
`;

const WeatherRow = styled.div`
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 0.5rem;
  margin: 0.5rem 0;
`;

const ExtraGrid = styled.div`
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.5rem;
  margin-top: 1rem;
`;

const ExtraCard = styled.div`
  background: rgba(255, 255, 255, 0.7);
  border: 1px solid var(--glass-border);
  padding: 0.5rem;
  border-radius: var(--radius-md);
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 0.3rem;
  font-size: 0.75rem;
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  
  @media (prefers-color-scheme: dark) {
    background: rgba(255, 255, 255, 0.1);
  }
`;

const ButtonsRow = styled.div`
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 0.5rem;
  margin-top: 1rem;
`;

const Button = styled.button`
  padding: 0.4rem 0.8rem;
  font-size: 0.75rem;
  border-radius: var(--radius-md);
  border: 1px solid var(--glass-border);
  cursor: pointer;
  transition: all 0.2s ease;
  display: flex;
  align-items: center;
  gap: 0.3rem;
  background: rgba(255, 255, 255, 0.7);
  color: var(--text-primary);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  
  &:hover {
    background: var(--primary-color);
    color: white;
    border-color: var(--primary-color);
    transform: translateY(-2px);
  }
  
  @media (prefers-color-scheme: dark) {
    background: rgba(255, 255, 255, 0.1);
    color: white;
  }
`;

// Action History Section
const ActionHistorySection = styled.div`
  background: var(--glass);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-xl);
  padding: 1.5rem;
  width: 100%;
  max-width: 360px;
  color: var(--text-primary);
  box-shadow: var(--shadow-lg);
  margin-top: 2rem;
  
  @media (prefers-color-scheme: dark) {
    color: white;
  }
`;

const ActionItem = styled.div`
  padding: 1rem;
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-lg);
  margin-bottom: 1rem;
  background: rgba(255, 255, 255, 0.7);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  
  &:last-child {
    margin-bottom: 0;
  }
  
  @media (prefers-color-scheme: dark) {
    background: rgba(255, 255, 255, 0.1);
  }
`;

const ActionHeader = styled.div`
  display: flex;
  align-items: center;
  gap: 0.75rem;
  margin-bottom: 0.5rem;
`;

const ActionTitle = styled.h4`
  margin: 0;
  font-weight: 600;
  color: var(--text-primary);
`;

const ActionTime = styled.span`
  font-size: 0.75rem;
  color: var(--text-secondary);
  margin-left: auto;
`;

const ActionResult = styled.p`
  margin: 0.5rem 0 0;
  font-size: 0.875rem;
  color: var(--text-secondary);
  line-height: 1.5;
`;

// ---------------- Main Component ----------------
export default function Weather() {
  const [city, setCity] = useState("Bengaluru");
  const [weather, setWeather] = useState(null); // unified enriched payload
  const [hourly, setHourly] = useState([]);
  const [forecast, setForecast] = useState([]);
  const [expandedForecast, setExpandedForecast] = useState(false);
  const [showHourly, setShowHourly] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [unit, setUnit] = useState("C");
  const [lastUpdated, setLastUpdated] = useState(null);

  const fetchWeather = async (selectedCity) => {
    setLoading(true); setError('');
    try {
      const data = await getCurrentWeather(selectedCity);
      // Shape normalization between Open-Meteo & backend agent potential differences
      const unified = {
        location: data.location || selectedCity,
        current: data.current || data.current_weather || {},
        forecast: data.forecast || data.daily || [],
        hourly: data.hourly || [],
        summary: data.summary,
        severe_flags: data.severe_flags || {},
        air_quality_category: data.current?.air_quality_category || data.current_weather?.air_quality_category,
        map_url: data.map_url,
        last_updated: data.last_updated || new Date().toISOString()
      };
      setWeather(unified);
      setForecast(unified.forecast);
      setHourly(unified.hourly);
      setLastUpdated(new Date().toLocaleString());
    } catch (err) {
      console.error('Failed to fetch weather', err);
      setError('Unable to fetch weather data.');
      setWeather(null);
      setForecast([]);
      setHourly([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchWeather(city);
  }, [city]);

  const toggleUnit = () => setUnit(unit === "C" ? "F" : "C");
  const handleRefresh = () => fetchWeather(city);

  return (
    <Wrapper>
      <div>
        <Card>
          <Title>
            <HiCloud /> Weather Dashboard
          </Title>
          <Input
            type="text"
            value={city}
            onChange={(e) => setCity(e.target.value)}
            placeholder="Enter city"
          />

          {loading ? (
            <p className="animate-pulse text-sm text-cyan-100">Fetching weather...</p>
          ) : error ? (
            <p style={{ color: '#f87171', marginTop: '0.5rem' }}>{error}</p>
          ) : weather ? (
            <>
              <WeatherRow>
                <FaThermometerHalf className="text-yellow-300" />
                <span style={{ fontSize: '2rem', fontWeight: '700' }}>
                  {unit === 'C' ? weather.current?.temperature : ((weather.current?.temperature * 9)/5 + 32)}°{unit}
                </span>
              </WeatherRow>
              <WeatherRow style={{ fontSize: '0.9rem', color: '#38bdf8' }}>
                <FaCloudSun /> {weather.current?.description}
              </WeatherRow>
              <ExtraGrid>
                <ExtraCard><FaWind /> Wind: <strong>{weather.current?.wind_speed} km/h</strong></ExtraCard>
                {weather.air_quality_category && (
                  <ExtraCard><FaCloudSun /> Air: <strong>{weather.air_quality_category}</strong></ExtraCard>
                )}
              </ExtraGrid>
              {weather.summary && (
                <div style={{ marginTop: '0.75rem', fontSize: '0.7rem', lineHeight: 1.2, opacity: 0.85 }}>
                  {weather.summary}
                </div>
              )}
              {lastUpdated && (
                <div style={{ fontSize: '0.65rem', marginTop: '0.5rem', opacity: 0.6 }}>
                  Updated: {lastUpdated}
                </div>
              )}
              <ButtonsRow>
                <Button onClick={toggleUnit}>Switch to °{unit === 'C' ? 'F' : 'C'}</Button>
                <Button onClick={handleRefresh}><HiRefresh /> Refresh</Button>
                <Button onClick={()=>setShowHourly(!showHourly)}>{showHourly? 'Hide Hourly':'Hourly'}</Button>
                <Button onClick={()=>setExpandedForecast(!expandedForecast)}>{expandedForecast? 'Hide 7d':'7-Day'}</Button>
                {weather.map_url && (
                  <Button as="a" href={weather.map_url} target="_blank" rel="noopener noreferrer">Map</Button>
                )}
              </ButtonsRow>
            </>
          ) : (
            <p style={{ color: '#f87171', marginTop: '0.5rem' }}>No weather data available.</p>
          )}
        </Card>
        {showHourly && hourly.length > 0 && (
          <Card style={{marginTop:'1rem', maxWidth:600}}>
            <Title><FaCloudSun /> Next 24 Hours</Title>
            <div style={{display:'grid', gridTemplateColumns:'repeat(auto-fill,minmax(90px,1fr))', gap:'0.5rem'}}>
              {hourly.slice(0,24).map(h => (
                <div key={h.time} style={{background:'rgba(255,255,255,0.6)', padding:'0.4rem', borderRadius:'8px', fontSize:'0.65rem'}}>
                  <div style={{fontWeight:600}}>{new Date(h.time).getHours()}:00</div>
                  <div>{unit==='C'? h.temperature : ((h.temperature*9)/5+32).toFixed(1)}°</div>
                  {h.precipitation_probability!=null && <div>💧 {h.precipitation_probability}%</div>}
                  {h.humidity!=null && <div>RH {h.humidity}%</div>}
                  {h.wind_speed!=null && <div>🌬 {h.wind_speed}km/h</div>}
                </div>
              ))}
            </div>
          </Card>
        )}
        {expandedForecast && forecast.length > 0 && (
          <Card style={{marginTop:'1rem', maxWidth:600}}>
            <Title><FaSun /> 7-Day Forecast</Title>
            <table style={{width:'100%', fontSize:'0.7rem'}}>
              <thead>
                <tr><th>Day</th><th>High</th><th>Low</th><th>Wind</th><th>Precip</th><th>UV</th></tr>
              </thead>
              <tbody>
                {forecast.slice(0,7).map(f => (
                  <tr key={f.date}>
                    <td>{f.day_of_week}</td>
                    <td>{unit==='C'? f.temperature?.high : ((f.temperature?.high*9)/5+32).toFixed(1)}°</td>
                    <td>{unit==='C'? f.temperature?.low : ((f.temperature?.low*9)/5+32).toFixed(1)}°</td>
                    <td>{f.wind_speed ?? f.wind_speed_10m_max} km/h</td>
                    <td>{f.precipitation ?? f.precipitation_chance ?? f.precipitation_probability ?? '-'}{(f.precipitation||f.precipitation_chance||f.precipitation_probability)? '%':''}</td>
                    <td>{f.uv_index ?? '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        )}
      </div>
    </Wrapper>
  );
}