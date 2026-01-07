import React, { useState, useEffect } from "react";
import styled from "styled-components";
import { motion, AnimatePresence } from "framer-motion";
import { 
  HiLocationMarker, 
  HiCalendar, 
  HiClock, 
  HiSun, 
  HiCloud, 
  HiPhotograph,
  HiInformationCircle,
  HiHeart,
  HiDownload,
  HiRefresh,
  HiGlobeAlt,
  HiCurrencyDollar,
  HiMap
} from "react-icons/hi";
import { generateEnhancedItinerary, getLocationInfo, getWeatherForecast } from "../../services/enhanced-itineraryApi";

// Styled Components
const Container = styled.div`
  padding: 2rem;
  max-width: 1200p                         {itinerary.country && (
                  <div className="country-info">
                    <div className="info-item">
                      <span style={{marginRight: '8px'}}>🌍</span>
                      Country: {itinerary.country.name}
                    </div>
                    {itinerary.stateCapitalInfo && (
                      <div className="info-item">
                        <span style={{marginRight: '8px'}}>🏢</span>
                        State Capital: {itinerary.stateCapitalInfo.capitalCity}
                      </div>
                    )}
                    <div className="info-item">
                      <span style={{marginRight: '8px'}}>🏛️</span>
                      National Capital: {itinerary.country.capital}
                    </div>itinerary.country && (
                  <div className="country-info">
                    <div className="info-item">
                      <span style={{marginRight: '8px'}}>🌍</span>
                      Country: {itinerary.country.name}
                    </div>
                    {itinerary.stateCapitalInfo && (
                      <div className="info-item">
                        <span style={{marginRight: '8px'}}>�</span>
                        State Capital: {itinerary.stateCapitalInfo.capitalCity}
                      </div>
                    )}
                    <div className="info-item">
                      <span style={{marginRight: '8px'}}>🏛️</span>
                      National Capital: {itinerary.country.capital}
                    </div>
                    <div className="info-item">
                      <HiCurrencyDollar style={{marginRight: '8px'}} />
                      Currency: {itinerary.country.currency?.name}
                    </div>
                    <div className="info-item">
                      <span style={{marginRight: '8px'}}>👥</span>
                      Population: {itinerary.country.population?.toLocaleString()}
                    </div>
                    <div className="info-item">
                      <span style={{marginRight: '8px'}}>🗣️</span>
                      Languages: {itinerary.stateCapitalInfo?.stateLanguages ? 
                        itinerary.stateCapitalInfo.stateLanguages.join(', ') : 
                        itinerary.country.languages?.join(', ')
                      }
                    </div>
                  </div>
                )};
`;

const Header = styled(motion.div)`
  text-align: center;
  margin-bottom: 3rem;
  
  h1 {
    font-size: 2.5rem;
    font-weight: 700;
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    margin-bottom: 0.5rem;
  }
  
  p {
    color: var(--text-secondary);
    font-size: 1.1rem;
  }
`;

const PlanningForm = styled(motion.div)`
  background: var(--glass);
  backdrop-filter: blur(20px);
  border: 1px solid var(--glass-border);
  border-radius: 20px;
  padding: 2rem;
  margin-bottom: 2rem;
  box-shadow: var(--shadow-lg);
`;

const FormGrid = styled.div`
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
  gap: 1.5rem;
  margin-bottom: 2rem;
`;

const FormGroup = styled.div`
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  
  label {
    font-weight: 600;
    color: var(--text-primary);
    display: flex;
    align-items: center;
    gap: 0.5rem;
  }
  
  input, select {
    padding: 0.8rem;
    border: 2px solid var(--border-color);
    border-radius: 12px;
    background: var(--bg-primary);
    color: var(--text-primary);
    font-size: 1rem;
    transition: all 0.3s ease;
    
    &:focus {
      outline: none;
      border-color: var(--primary-color);
      box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.1);
    }
  }
`;

const PreferencesGrid = styled.div`
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 1rem;
  margin-top: 1rem;
`;

const PreferenceCard = styled.div`
  padding: 1rem;
  border: 2px solid ${props => props.selected ? 'var(--primary-color)' : 'var(--border-color)'};
  border-radius: 12px;
  background: ${props => props.selected ? 'rgba(102, 126, 234, 0.1)' : 'var(--bg-secondary)'};
  cursor: pointer;
  transition: all 0.3s ease;
  text-align: center;
  
  &:hover {
    border-color: var(--primary-color);
    transform: translateY(-2px);
  }
  
  .icon {
    font-size: 2rem;
    margin-bottom: 0.5rem;
    color: ${props => props.selected ? 'var(--primary-color)' : 'var(--text-secondary)'};
  }
  
  .label {
    font-weight: 600;
    color: var(--text-primary);
  }
`;

const GenerateButton = styled(motion.button)`
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
  border: none;
  padding: 1rem 2rem;
  border-radius: 12px;
  font-size: 1.1rem;
  font-weight: 600;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
  width: 100%;
  transition: all 0.3s ease;
  
  &:hover:not(:disabled) {
    transform: translateY(-2px);
    box-shadow: 0 8px 25px rgba(102, 126, 234, 0.3);
  }
  
  &:disabled {
    opacity: 0.6;
    cursor: not-allowed;
  }
`;

const LoadingSpinner = styled(motion.div)`
  width: 20px;
  height: 20px;
  border: 2px solid rgba(255, 255, 255, 0.3);
  border-top: 2px solid white;
  border-radius: 50%;
  animation: spin 1s linear infinite;
  
  @keyframes spin {
    0% { transform: rotate(0deg); }
    100% { transform: rotate(360deg); }
  }
`;

const ItineraryResult = styled(motion.div)`
  margin-top: 2rem;
`;

const DestinationOverview = styled.div`
  display: grid;
  grid-template-columns: 1fr 300px;
  gap: 2rem;
  margin-bottom: 2rem;
  
  @media (max-width: 768px) {
    grid-template-columns: 1fr;
  }
`;

const OverviewCard = styled.div`
  background: var(--glass);
  backdrop-filter: blur(20px);
  border: 1px solid var(--glass-border);
  border-radius: 20px;
  padding: 2rem;
  box-shadow: var(--shadow-lg);
  
  h2 {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    margin-bottom: 1rem;
    color: var(--text-primary);
  }
  
  .description {
    color: var(--text-secondary);
    line-height: 1.6;
    margin-bottom: 1rem;
  }
  
  .country-info {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 1rem;
    margin-top: 1rem;
  }
  
  .info-item {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.5rem;
    background: var(--bg-secondary);
    border-radius: 8px;
    font-size: 0.9rem;
  }
`;

const PhotoGallery = styled.div`
  display: grid;
  grid-template-rows: 200px 100px 100px;
  gap: 0.5rem;
  
  .main-photo {
    grid-row: 1 / 3;
    border-radius: 12px;
    overflow: hidden;
    
    img {
      width: 100%;
      height: 100%;
      object-fit: cover;
    }
  }
  
  .thumb-photo {
    border-radius: 8px;
    overflow: hidden;
    cursor: pointer;
    transition: transform 0.3s ease;
    
    &:hover {
      transform: scale(1.05);
    }
    
    img {
      width: 100%;
      height: 100%;
      object-fit: cover;
    }
  }
`;

const WeatherStrip = styled.div`
  display: flex;
  gap: 1rem;
  padding: 1rem;
  background: var(--bg-secondary);
  border-radius: 12px;
  margin-bottom: 2rem;
  overflow-x: auto;
`;

const WeatherDay = styled.div`
  min-width: 120px;
  text-align: center;
  padding: 1rem;
  background: var(--bg-primary);
  border-radius: 8px;
  border: 1px solid var(--border-color);
  
  .date {
    font-size: 0.8rem;
    color: var(--text-secondary);
    margin-bottom: 0.5rem;
  }
  
  .icon {
    font-size: 1.5rem;
    color: var(--primary-color);
    margin-bottom: 0.5rem;
  }
  
  .temp {
    font-weight: 600;
    color: var(--text-primary);
    margin-bottom: 0.25rem;
  }
  
  .desc {
    font-size: 0.7rem;
    color: var(--text-secondary);
  }
`;

const DayCard = styled(motion.div)`
  background: var(--glass);
  backdrop-filter: blur(20px);
  border: 1px solid var(--glass-border);
  border-radius: 20px;
  padding: 2rem;
  margin-bottom: 2rem;
  box-shadow: var(--shadow-lg);
  
  .day-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 1.5rem;
    
    h3 {
      color: var(--text-primary);
      display: flex;
      align-items: center;
      gap: 0.5rem;
    }
    
    .weather-info {
      display: flex;
      align-items: center;
      gap: 0.5rem;
      padding: 0.5rem 1rem;
      background: var(--bg-secondary);
      border-radius: 8px;
      font-size: 0.9rem;
    }
  }
  
  .highlights {
    display: flex;
    gap: 1rem;
    margin-bottom: 1.5rem;
    flex-wrap: wrap;
  }
  
  .highlight {
    padding: 0.5rem 1rem;
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    color: white;
    border-radius: 20px;
    font-size: 0.9rem;
    font-weight: 500;
  }
`;

const TimelineSection = styled.div`
  margin-bottom: 2rem;
  
  h4 {
    color: var(--text-primary);
    margin-bottom: 1rem;
    display: flex;
    align-items: center;
    gap: 0.5rem;
  }
`;

const ActivityItem = styled.div`
  display: grid;
  grid-template-columns: 80px 1fr;
  gap: 1rem;
  padding: 1rem;
  background: var(--bg-secondary);
  border-radius: 12px;
  margin-bottom: 1rem;
  border-left: 4px solid var(--primary-color);
  
  .time {
    font-weight: 600;
    color: var(--primary-color);
    text-align: center;
  }
  
  .activity-content {
    .title {
      font-weight: 600;
      color: var(--text-primary);
      margin-bottom: 0.25rem;
    }
    
    .location {
      color: var(--text-secondary);
      font-size: 0.9rem;
      display: flex;
      align-items: center;
      gap: 0.25rem;
    }
    
    .duration {
      color: var(--text-secondary);
      font-size: 0.8rem;
      margin-top: 0.25rem;
    }
  }
`;

const TipsCard = styled.div`
  background: linear-gradient(135deg, rgba(102, 126, 234, 0.1), rgba(118, 75, 162, 0.1));
  border: 1px solid rgba(102, 126, 234, 0.2);
  border-radius: 12px;
  padding: 1.5rem;
  margin-top: 1rem;
  
  h4 {
    color: var(--text-primary);
    margin-bottom: 1rem;
    display: flex;
    align-items: center;
    gap: 0.5rem;
  }
  
  ul {
    list-style: none;
    padding: 0;
  }
  
  li {
    color: var(--text-secondary);
    margin-bottom: 0.5rem;
    display: flex;
    align-items: center;
    gap: 0.5rem;
    
    &:before {
      content: "💡";
      font-size: 0.8rem;
    }
  }
`;

const ActionButtons = styled.div`
  display: flex;
  gap: 1rem;
  justify-content: center;
  margin-top: 2rem;
  flex-wrap: wrap;
`;

const ActionButton = styled(motion.button)`
  padding: 0.8rem 1.5rem;
  border: 2px solid var(--primary-color);
  border-radius: 12px;
  background: ${props => props.primary ? 'var(--primary-color)' : 'transparent'};
  color: ${props => props.primary ? 'white' : 'var(--primary-color)'};
  font-weight: 600;
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 0.5rem;
  transition: all 0.3s ease;
  
  &:hover {
    transform: translateY(-2px);
    box-shadow: 0 5px 15px rgba(102, 126, 234, 0.3);
    background: var(--primary-color);
    color: white;
  }
`;

function EnhancedItinerary() {
  const [loading, setLoading] = useState(false);
  const [itinerary, setItinerary] = useState(null);
  const [error, setError] = useState(null);
  const [naturalLanguageInput, setNaturalLanguageInput] = useState("");

  const preferenceOptions = [
    { id: 'culture', label: 'Culture & History', icon: '🏛️' },
    { id: 'nature', label: 'Nature & Parks', icon: '🌳' },
    { id: 'food', label: 'Food & Dining', icon: '🍽️' },
    { id: 'shopping', label: 'Shopping', icon: '🛍️' },
    { id: 'nightlife', label: 'Nightlife', icon: '🌙' },
    { id: 'adventure', label: 'Adventure', icon: '🏔️' },
    { id: 'relaxation', label: 'Relaxation', icon: '🧘' },
    { id: 'photography', label: 'Photography', icon: '📸' }
  ];

  const handleGenerateItinerary = async () => {
    if (!naturalLanguageInput.trim()) {
      setError("Please describe your trip");
      return;
    }

    setLoading(true);
    setError(null);

    try {
      // Parse natural language input
      const input = naturalLanguageInput.toLowerCase();
      
      // Extract destination
      const destinationMatch = input.match(/(?:to|visit|in|going to|trip to)\s+([a-z\s]+?)(?:\s+for|\s+\d+|\.|\,|and|with|$)/i);
      const destination = destinationMatch ? destinationMatch[1].trim() : '';
      
      // Extract days
      const daysMatch = input.match(/(\d+)\s*days?/);
      const days = daysMatch ? parseInt(daysMatch[1]) : 3;
      
      // Extract preferences
      const detectedPreferences = [];
      if (input.includes('culture') || input.includes('history') || input.includes('museum')) {
        detectedPreferences.push('culture');
      }
      if (input.includes('nature') || input.includes('park') || input.includes('outdoor')) {
        detectedPreferences.push('nature');
      }
      if (input.includes('food') || input.includes('cuisine') || input.includes('restaurant')) {
        detectedPreferences.push('food');
      }
      if (input.includes('shopping') || input.includes('shop')) {
        detectedPreferences.push('shopping');
      }
      if (input.includes('nightlife') || input.includes('night')) {
        detectedPreferences.push('nightlife');
      }
      if (input.includes('adventure') || input.includes('hiking') || input.includes('trek')) {
        detectedPreferences.push('adventure');
      }
      if (input.includes('relax') || input.includes('spa') || input.includes('beach')) {
        detectedPreferences.push('relaxation');
      }
      if (input.includes('photo') || input.includes('photography')) {
        detectedPreferences.push('photography');
      }

      if (!destination) {
        setError("Could not extract destination from your description. Please mention where you want to go.");
        setLoading(false);
        return;
      }

      // Call backend itinerary agent API with n8n integration
      const result = await generateEnhancedItinerary(destination, days, {
        interests: detectedPreferences.length > 0 ? detectedPreferences : ['culture', 'food'],
        travelStyle: 'balanced'
      });

      setItinerary(result);
      console.log(`Itinerary generated for ${destination}!`);
    } catch (err) {
      setError(err.message || "Failed to generate itinerary. Please try again.");
      console.error("Failed to generate itinerary:", err);
    } finally {
      setLoading(false);
    }
  };

  const handleDownloadPDF = () => {
    if (!itinerary) return;

    const printContent = `
      <!DOCTYPE html>
      <html>
      <head>
        <title>Itinerary - ${itinerary.destination}</title>
        <style>
          body { font-family: Arial, sans-serif; padding: 20px; line-height: 1.6; }
          .header { text-align: center; margin-bottom: 30px; }
          .day { margin-bottom: 30px; page-break-inside: avoid; }
          .activity { margin-bottom: 15px; padding: 10px; border-left: 3px solid #667eea; }
          .weather { background: #f0f8ff; padding: 10px; border-radius: 5px; margin-bottom: 15px; }
          .tips { background: #fff8dc; padding: 10px; border-radius: 5px; }
          @media print { body { margin: 0; } }
        </style>
      </head>
      <body>
        <div class="header">
          <h1>Travel Itinerary</h1>
          <h2>${itinerary.destination}</h2>
          <p>${itinerary.totalDays} Days • Generated on ${new Date().toLocaleDateString()}</p>
        </div>
        
        ${itinerary.overview ? `
          <div class="overview">
            <h3>About ${itinerary.destination}</h3>
            <p>${itinerary.overview.extract}</p>
          </div>
        ` : ''}
        
        ${itinerary.days.map(day => `
          <div class="day">
            <h3>Day ${day.day} - ${day.date}</h3>
            
            ${day.weather ? `
              <div class="weather">
                <strong>Weather:</strong> ${day.weather.description} | 
                High: ${day.weather.maxTemp}°C | Low: ${day.weather.minTemp}°C
              </div>
            ` : ''}
            
            <h4>Morning</h4>
            ${day.morning.map(activity => `
              <div class="activity">
                <strong>${activity.time}</strong> - ${activity.activity}
                ${activity.location ? `<br><em>📍 ${activity.location}</em>` : ''}
                ${activity.duration ? `<br><em>⏱️ ${activity.duration} minutes</em>` : ''}
              </div>
            `).join('')}
            
            <h4>Afternoon</h4>
            ${day.afternoon.map(activity => `
              <div class="activity">
                <strong>${activity.time}</strong> - ${activity.activity}
                ${activity.location ? `<br><em>📍 ${activity.location}</em>` : ''}
                ${activity.duration ? `<br><em>⏱️ ${activity.duration} minutes</em>` : ''}
              </div>
            `).join('')}
            
            <h4>Evening</h4>
            ${day.evening.map(activity => `
              <div class="activity">
                <strong>${activity.time}</strong> - ${activity.activity}
                ${activity.location ? `<br><em>📍 ${activity.location}</em>` : ''}
                ${activity.duration ? `<br><em>⏱️ ${activity.duration} minutes</em>` : ''}
              </div>
            `).join('')}
            
            ${day.tips && day.tips.length > 0 ? `
              <div class="tips">
                <strong>💡 Daily Tips:</strong>
                <ul>
                  ${day.tips.map(tip => `<li>${tip}</li>`).join('')}
                </ul>
              </div>
            ` : ''}
          </div>
        `).join('')}
      </body>
      </html>
    `;

    const printWindow = window.open('', '_blank');
    printWindow.document.write(printContent);
    printWindow.document.close();
    printWindow.focus();
    printWindow.print();
  };

  const getWeatherIcon = (description) => {
    const desc = description.toLowerCase();
    if (desc.includes('clear') || desc.includes('sunny')) return <HiSun />;
    if (desc.includes('cloud') || desc.includes('overcast')) return <HiCloud />;
    if (desc.includes('rain') || desc.includes('drizzle')) return '🌧️';
    if (desc.includes('snow')) return '❄️';
    if (desc.includes('thunder')) return '⛈️';
    return <HiCloud />;
  };

  return (
    <Container>
      <Header
        initial={{ opacity: 0, y: -20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6 }}
      >
        <h1>🗺️ AI Travel Planner</h1>
        <p>Create personalized itineraries with real-time data from multiple free APIs</p>
        {itinerary && itinerary.llmEnhanced && (
          <div style={{
            display: 'flex',
            gap: '8px',
            marginTop: '8px',
            flexWrap: 'wrap'
          }}>
            <div style={{
              background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
              color: 'white',
              padding: '8px 16px',
              borderRadius: '20px',
              fontSize: '0.85rem',
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              boxShadow: '0 2px 8px rgba(102, 126, 234, 0.3)'
            }}>
              <span>🤖</span>
              <span>AI-Enhanced</span>
            </div>
            <div style={{
              background: 'linear-gradient(135deg, #FF6B6B 0%, #FF8E8E 100%)',
              color: 'white',
              padding: '8px 16px',
              borderRadius: '20px',
              fontSize: '0.85rem',
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              boxShadow: '0 2px 8px rgba(255, 107, 107, 0.3)'
            }}>
              <span>🗄️</span>
              <span>FAISS Vector DB</span>
            </div>
            <div style={{
              background: 'linear-gradient(135deg, #4CAF50 0%, #45a049 100%)',
              color: 'white',
              padding: '8px 16px',
              borderRadius: '20px',
              fontSize: '0.85rem',
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              boxShadow: '0 2px 8px rgba(76, 175, 80, 0.3)'
            }}>
              <span>🌐</span>
              <span>Live APIs</span>
            </div>
          </div>
        )}
      </Header>

      <PlanningForm
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6, delay: 0.2 }}
      >
        <FormGroup>
          <label style={{ 
            fontSize: '1.1rem', 
            fontWeight: '600', 
            marginBottom: '0.75rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem'
          }}>
            🤖 Describe your trip in natural language
          </label>
          <textarea
            value={naturalLanguageInput}
            onChange={(e) => setNaturalLanguageInput(e.target.value)}
            placeholder="Example: I want to visit Paris for 5 days. I'm interested in culture, food, and photography. I'd like to visit the Eiffel Tower, Louvre Museum, and try authentic French cuisine."
            style={{
              width: '100%',
              minHeight: '140px',
              padding: '1.25rem',
              borderRadius: '16px',
              border: '2px solid #e5e7eb',
              fontSize: '1rem',
              fontFamily: 'inherit',
              resize: 'vertical',
              transition: 'all 0.3s ease',
              lineHeight: '1.6'
            }}
            onFocus={(e) => {
              e.target.style.borderColor = 'var(--primary-color)';
              e.target.style.boxShadow = '0 0 0 3px rgba(99, 102, 241, 0.1)';
            }}
            onBlur={(e) => {
              e.target.style.borderColor = '#e5e7eb';
              e.target.style.boxShadow = 'none';
            }}
          />
          <div style={{ 
            fontSize: '0.9rem', 
            color: '#64748b', 
            marginTop: '0.75rem',
            padding: '0.75rem',
            background: 'linear-gradient(135deg, #f0f9ff 0%, #e0f2fe 100%)',
            borderRadius: '12px',
            border: '1px solid #bae6fd'
          }}>
            <div style={{ fontWeight: '600', marginBottom: '0.5rem', color: '#0284c7' }}>
              💡 Tips for best results:
            </div>
            <ul style={{ margin: '0', paddingLeft: '1.5rem', lineHeight: '1.8' }}>
              <li>Mention the destination (city or country)</li>
              <li>Specify number of days (e.g., "5 days", "week")</li>
              <li>Include your interests (culture, food, nature, adventure, shopping, etc.)</li>
              <li>Add specific places you want to visit (optional)</li>
            </ul>
          </div>
        </FormGroup>

        <GenerateButton
          onClick={handleGenerateItinerary}
          disabled={loading}
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.98 }}
        >
          {loading ? (
            <>
              <LoadingSpinner />
              Generating Itinerary...
            </>
          ) : (
            <>
              <HiMap />
              Generate Itinerary
            </>
          )}
        </GenerateButton>

        {error && (
          <div style={{ color: 'var(--error-color)', marginTop: '1rem', textAlign: 'center' }}>
            ⚠️ {error}
          </div>
        )}
      </PlanningForm>

      <AnimatePresence>
        {itinerary && (
          <ItineraryResult
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -20 }}
            transition={{ duration: 0.6 }}
          >
            {/* Destination Overview */}
            <DestinationOverview>
              <OverviewCard>
                <h2>
                  <HiGlobeAlt />
                  About {itinerary.destination}
                </h2>
                

                
                {itinerary.overview && (
                  <div className="description">
                    {itinerary.overview.extract}
                  </div>
                )}
                
                {/* FAISS + AI Enhanced Destination Overview */}
                {itinerary.llmDestinationOverview && (
                  <div style={{
                    background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
                    color: 'white',
                    padding: '16px 20px',
                    borderRadius: '12px',
                    margin: '16px 0',
                    border: '2px solid rgba(255, 255, 255, 0.2)',
                    boxShadow: '0 4px 16px rgba(102, 126, 234, 0.3)'
                  }}>
                    <div style={{ display: 'flex', alignItems: 'center', marginBottom: '8px' }}>
                      <span style={{ fontSize: '1.2rem', marginRight: '8px' }}>🤖</span>
                      <strong>FAISS Vector DB + AI Insights</strong>
                      <span style={{ 
                        marginLeft: '8px', 
                        fontSize: '0.7rem', 
                        background: 'rgba(255,255,255,0.2)', 
                        padding: '2px 6px', 
                        borderRadius: '8px' 
                      }}>
                        🗄️ Knowledge Enhanced
                      </span>
                    </div>
                    <div style={{ lineHeight: '1.6', fontSize: '0.95rem' }}>
                      {itinerary.llmDestinationOverview}
                    </div>
                    <div style={{ 
                      fontSize: '0.8rem', 
                      marginTop: '8px', 
                      opacity: 0.9,
                      fontStyle: 'italic'
                    }}>
                      💡 Enhanced with travel knowledge from vector database
                    </div>
                  </div>
                )}
                
                {/* GPT-2 Travel Insights */}
                {itinerary.llmTravelInsights && (
                  <div style={{
                    background: 'linear-gradient(135deg, #4CAF50 0%, #45a049 100%)',
                    color: 'white',
                    padding: '16px 20px',
                    borderRadius: '12px',
                    margin: '16px 0',
                    border: '2px solid rgba(255, 255, 255, 0.2)',
                    boxShadow: '0 4px 16px rgba(76, 175, 80, 0.3)'
                  }}>
                    <div style={{ display: 'flex', alignItems: 'center', marginBottom: '8px' }}>
                      <span style={{ fontSize: '1.2rem', marginRight: '8px' }}>💡</span>
                      <strong>Expert Travel Tips</strong>
                    </div>
                    <div style={{ lineHeight: '1.6', fontSize: '0.95rem' }}>
                      {itinerary.llmTravelInsights}
                    </div>
                  </div>
                )}

                {itinerary.country && (
                  <div className="country-info">
                    <div className="info-item">
                      � Country: {itinerary.country.name}
                    </div>
                    <div className="info-item">
                      �🏛️ National Capital: {itinerary.country.capital}
                    </div>
                    <div className="info-item">
                      <HiCurrencyDollar style={{marginRight: '8px'}} />
                      Currency: {itinerary.country.currency?.name}
                    </div>
                    <div className="info-item">
                      <span style={{marginRight: '8px'}}>👥</span>
                      Population: {itinerary.country.population?.toLocaleString()}
                    </div>
                    <div className="info-item">
                      <span style={{marginRight: '8px'}}>🗣️</span>
                      Languages: {itinerary.stateCapitalInfo?.stateLanguages ? 
                        itinerary.stateCapitalInfo.stateLanguages.join(', ') : 
                        itinerary.country.languages?.join(', ')
                      }
                    </div>
                  </div>
                )}
              </OverviewCard>

              {itinerary.photos && itinerary.photos.length > 0 && (
                <PhotoGallery>
                  <div className="main-photo">
                    <img src={itinerary.photos[0].url} alt={itinerary.photos[0].description} />
                  </div>
                  {itinerary.photos.slice(1, 3).map((photo, index) => (
                    <div key={index} className="thumb-photo">
                      <img src={photo.thumbnail} alt={photo.description} />
                    </div>
                  ))}
                </PhotoGallery>
              )}
            </DestinationOverview>

            {/* REAL HOTELS SECTION */}
            {itinerary.hotels && itinerary.hotels.length > 0 && (
              <OverviewCard style={{ marginBottom: '2rem' }}>
                <h2>
                  🏨 Recommended Hotels
                </h2>
                <div style={{
                  display: 'grid',
                  gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))',
                  gap: '1rem',
                  marginTop: '1rem'
                }}>
                  {itinerary.hotels.slice(0, 6).map((hotel, index) => (
                    <div key={hotel.id} style={{
                      background: 'var(--bg-secondary)',
                      padding: '1rem',
                      borderRadius: '12px',
                      border: '1px solid var(--border-color)',
                      transition: 'transform 0.3s ease',
                    }}>
                      <div style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'flex-start',
                        marginBottom: '0.5rem'
                      }}>
                        <h4 style={{ margin: 0, color: 'var(--primary-color)' }}>
                          {hotel.name}
                        </h4>
                        <div style={{
                          background: 'var(--primary-color)',
                          color: 'white',
                          padding: '2px 8px',
                          borderRadius: '12px',
                          fontSize: '0.75rem',
                          textTransform: 'capitalize'
                        }}>
                          {hotel.type}
                        </div>
                      </div>
                      
                      {hotel.address && (
                        <div style={{ display: 'flex', alignItems: 'center', marginBottom: '0.5rem' }}>
                          <span style={{ marginRight: '6px' }}>📍</span>
                          <span style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
                            {hotel.address}
                          </span>
                        </div>
                      )}
                      
                      <div style={{ display: 'flex', alignItems: 'center', marginBottom: '0.5rem' }}>
                        <span style={{ marginRight: '6px' }}>📏</span>
                        <span style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
                          {hotel.distance}m from center
                        </span>
                      </div>
                      
                      {hotel.price_range && (
                        <div style={{ display: 'flex', alignItems: 'center', marginBottom: '0.5rem' }}>
                          <span style={{ marginRight: '6px' }}>💰</span>
                          <span style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
                            ${hotel.price_range.min} - ${hotel.price_range.max} per night
                          </span>
                        </div>
                      )}
                      
                      {hotel.amenities && hotel.amenities.length > 0 && (
                        <div style={{ marginTop: '0.5rem' }}>
                          <div style={{
                            display: 'flex',
                            flexWrap: 'wrap',
                            gap: '0.25rem'
                          }}>
                            {hotel.amenities.slice(0, 3).map((amenity, i) => (
                              <span key={i} style={{
                                background: 'var(--glass)',
                                padding: '2px 6px',
                                borderRadius: '8px',
                                fontSize: '0.7rem',
                                color: 'var(--text-secondary)'
                              }}>
                                {amenity}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}
                      
                      {(hotel.website || hotel.phone) && (
                        <div style={{
                          display: 'flex',
                          gap: '0.5rem',
                          marginTop: '0.75rem',
                          paddingTop: '0.5rem',
                          borderTop: '1px solid var(--border-color)'
                        }}>
                          {hotel.website && (
                            <a
                              href={hotel.website}
                              target="_blank"
                              rel="noopener noreferrer"
                              style={{
                                color: 'var(--primary-color)',
                                textDecoration: 'none',
                                fontSize: '0.8rem'
                              }}
                            >
                              🌐 Website
                            </a>
                          )}
                          {hotel.phone && (
                            <span style={{
                              color: 'var(--text-secondary)',
                              fontSize: '0.8rem'
                            }}>
                              📞 {hotel.phone}
                            </span>
                          )}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </OverviewCard>
            )}

            {/* Weather Strip */}
            {itinerary.weather && itinerary.weather.length > 0 && (
              <WeatherStrip>
                {itinerary.weather.slice(0, 7).map((day, index) => (
                  <WeatherDay key={index}>
                    <div className="date">
                      {new Date(day.date).toLocaleDateString('en-US', { 
                        weekday: 'short', 
                        month: 'short', 
                        day: 'numeric' 
                      })}
                    </div>
                    <div className="icon">
                      {getWeatherIcon(day.description)}
                    </div>
                    <div className="temp">
                      {day.maxTemp}° / {day.minTemp}°
                    </div>
                    <div className="desc">{day.description}</div>
                  </WeatherDay>
                ))}
              </WeatherStrip>
            )}

            {/* Daily Itinerary */}
            {(itinerary.enhancedDailyPlans || itinerary.days).map((day, index) => (
              <DayCard
                key={day.day}
                initial={{ opacity: 0, x: -20 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ duration: 0.6, delay: index * 0.1 }}
              >
                <div className="day-header">
                  <h3>
                    <HiCalendar />
                    Day {day.day} - {day.date ? new Date(day.date).toLocaleDateString() : `Day ${day.day}`}
                  </h3>
                  {day.weather && (
                    <div className="weather-info">
                      {getWeatherIcon(day.weather.description)}
                      {day.weather.maxTemp}°C / {day.weather.minTemp}°C
                    </div>
                  )}
                </div>

                {/* GPT-2 Enhanced Day Summary */}
                {day.llm_day_summary && (
                  <div style={{
                    background: 'linear-gradient(135deg, #FF6B6B 0%, #FF8E8E 100%)',
                    color: 'white',
                    padding: '14px 18px',
                    borderRadius: '10px',
                    margin: '12px 0',
                    border: '1px solid rgba(255, 255, 255, 0.2)',
                    boxShadow: '0 3px 12px rgba(255, 107, 107, 0.3)'
                  }}>
                    <div style={{ display: 'flex', alignItems: 'center', marginBottom: '6px' }}>
                      <span style={{ fontSize: '1.1rem', marginRight: '8px' }}>🎯</span>
                      <strong>Day {day.day}: {day.theme || 'Exploration'}</strong>
                    </div>
                    <div style={{ lineHeight: '1.5', fontSize: '0.92rem', opacity: '0.95' }}>
                      {day.llm_day_summary}
                    </div>
                  </div>
                )}

                {/* Theme Display for Enhanced Plans */}
                {day.theme && !day.llm_day_summary && (
                  <div style={{
                    background: '#f8f9fa',
                    padding: '10px 16px',
                    borderRadius: '8px',
                    margin: '12px 0',
                    borderLeft: '4px solid #007bff'
                  }}>
                    <strong>🎯 Theme: {day.theme}</strong>
                  </div>
                )}

                {day.highlights && day.highlights.length > 0 && (
                  <div className="highlights">
                    {day.highlights.map((highlight, idx) => (
                      <div key={idx} className="highlight">
                        ⭐ {highlight}
                      </div>
                    ))}
                  </div>
                )}

                {/* Enhanced Activities Display */}
                {day.activities ? (
                  <TimelineSection>
                    <h4>🎯 Planned Activities</h4>
                    {day.activities.map((activity, idx) => (
                      <ActivityItem key={idx} style={{ marginBottom: '16px' }}>
                        <div className="time">{activity.best_time || 'Flexible timing'}</div>
                        <div className="activity-content">
                          <div className="title" style={{ fontSize: '1.1rem', fontWeight: 'bold' }}>
                            {activity.name}
                          </div>
                          <div style={{ 
                            fontSize: '0.85rem', 
                            color: '#666', 
                            marginBottom: '8px',
                            textTransform: 'capitalize'
                          }}>
                            📍 Category: {activity.category}
                          </div>
                          
                          {/* GPT-2 Enhanced Description */}
                          {activity.llm_enhanced_description && (
                            <div style={{
                              background: '#f0f8ff',
                              padding: '10px 12px',
                              borderRadius: '8px',
                              margin: '8px 0',
                              borderLeft: '3px solid #4a90e2',
                              fontSize: '0.9rem',
                              lineHeight: '1.4'
                            }}>
                              <div style={{ display: 'flex', alignItems: 'center', marginBottom: '4px' }}>
                                <span style={{ marginRight: '6px' }}>🤖</span>
                                <strong style={{ fontSize: '0.85rem', color: '#4a90e2' }}>AI Description:</strong>
                              </div>
                              {activity.llm_enhanced_description}
                            </div>
                          )}
                          
                          <div style={{ display: 'flex', gap: '16px', flexWrap: 'wrap', marginTop: '8px' }}>
                            {activity.estimated_duration && (
                              <div className="duration" style={{ fontSize: '0.85rem' }}>
                                <HiClock />
                                {activity.estimated_duration}
                              </div>
                            )}
                            {activity.estimated_cost && (
                              <div style={{ fontSize: '0.85rem', color: '#28a745' }}>
                                💰 ~${activity.estimated_cost}
                              </div>
                            )}
                          </div>
                          
                          {activity.tips && activity.tips.length > 0 && (
                            <div style={{ marginTop: '8px' }}>
                              <div style={{ fontSize: '0.8rem', fontWeight: 'bold', marginBottom: '4px' }}>💡 Tips:</div>
                              {activity.tips.map((tip, tipIdx) => (
                                <div key={tipIdx} style={{ fontSize: '0.8rem', color: '#666', marginLeft: '16px' }}>
                                  • {tip}
                                </div>
                              ))}
                            </div>
                          )}
                        </div>
                      </ActivityItem>
                    ))}
                  </TimelineSection>
                ) : (
                  /* Original Format */
                  <>
                    <TimelineSection>
                      <h4>🌅 Morning</h4>
                      {day.morning && day.morning.map((activity, idx) => (
                        <ActivityItem key={idx}>
                          <div className="time">{activity.time}</div>
                          <div className="activity-content">
                            <div className="title">{activity.activity}</div>
                            {activity.location && (
                              <div className="location">
                                <HiLocationMarker />
                                {activity.location}
                              </div>
                            )}
                            {activity.duration && (
                              <div className="duration">
                                <HiClock />
                                Duration: {activity.duration} minutes
                              </div>
                            )}
                          </div>
                        </ActivityItem>
                      ))}
                    </TimelineSection>

                    <TimelineSection>
                      <h4>☀️ Afternoon</h4>
                      {day.afternoon && day.afternoon.map((activity, idx) => (
                        <ActivityItem key={idx}>
                          <div className="time">{activity.time}</div>
                          <div className="activity-content">
                            <div className="title">{activity.activity}</div>
                            {activity.location && (
                              <div className="location">
                                <HiLocationMarker />
                                {activity.location}
                              </div>
                            )}
                            {activity.duration && (
                              <div className="duration">
                                <HiClock />
                                Duration: {activity.duration} minutes
                              </div>
                            )}
                          </div>
                        </ActivityItem>
                      ))}
                    </TimelineSection>

                    <TimelineSection>
                      <h4>🌅 Evening</h4>
                      {day.evening && day.evening.map((activity, idx) => (
                        <ActivityItem key={idx}>
                          <div className="time">{activity.time}</div>
                          <div className="activity-content">
                            <div className="title">{activity.activity}</div>
                            {activity.location && (
                              <div className="location">
                                <HiLocationMarker />
                                {activity.location}
                              </div>
                            )}
                            {activity.duration && (
                              <div className="duration">
                                <HiClock />
                                Duration: {activity.duration} minutes
                              </div>
                            )}
                          </div>
                        </ActivityItem>
                      ))}
                    </TimelineSection>
                  </>
                )}

                {/* Removed duplicate Afternoon/Evening sections - those are already rendered in the Original Format branch above */}

                {day.tips && day.tips.length > 0 && (
                  <TipsCard>
                    <h4>
                      <HiInformationCircle />
                      Daily Tips
                    </h4>
                    <ul>
                      {day.tips.map((tip, idx) => (
                        <li key={idx}>{tip}</li>
                      ))}
                    </ul>
                  </TipsCard>
                )}
              </DayCard>
            ))}

            <ActionButtons>
              <ActionButton onClick={handleDownloadPDF}>
                <HiDownload />
                Download PDF
              </ActionButton>
              <ActionButton onClick={() => setItinerary(null)}>
                <HiRefresh />
                Plan Another Trip
              </ActionButton>
            </ActionButtons>
          </ItineraryResult>
        )}
      </AnimatePresence>
    </Container>
  );
}

export default EnhancedItinerary;