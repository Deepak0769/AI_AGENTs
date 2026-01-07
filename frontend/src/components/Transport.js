import React, { useState } from 'react';
import { queryTransport } from '../services/transportApi';
import './Transport.css';

function formatMinutes(m) {
  const whole = Math.round(m);
  const h = Math.floor(whole / 60);
  const min = whole % 60;
  return h > 0 ? `${h}h ${min}m` : `${min}m`;
}

const Transport = () => {
  const [query, setQuery] = useState('');
  const [result, setResult] = useState(null);
  const [expanded, setExpanded] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleSearch = async (e) => {
    e.preventDefault();
    if (!query.trim()) return;
    
    setLoading(true);
    setError(null);
    setResult(null);

    try {
      const data = await queryTransport(query);
      setResult(data);
    } catch (err) {
      setError(err.message || 'Failed to process transport query. Please try again.');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const routes = result?.routes || [];

  return (
    <div className="transport-container">
      <h2>🚗 Transport Recommender</h2>
      
      <form onSubmit={handleSearch} className="transport-form">
        <div className="query-input-wrapper">
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="e.g., 'recommend transport from Bangalore to Mysore with minimal cost'"
            className="transport-query-input"
            disabled={loading}
          />
          <button type="submit" disabled={loading || !query.trim()}>
            {loading ? '🔍 Searching...' : '🔍 Find Routes'}
          </button>
        </div>
        
        <div className="example-queries">
          <p><strong>Examples:</strong></p>
          <button 
            type="button" 
            className="example-btn"
            onClick={() => setQuery('recommend fastest transport from Bangalore to Mysore')}
          >
            Fastest route Bangalore → Mysore
          </button>
          <button 
            type="button" 
            className="example-btn"
            onClick={() => setQuery('cheapest way to travel from Delhi to Agra')}
          >
            Cheapest Delhi → Agra
          </button>
          <button 
            type="button" 
            className="example-btn"
            onClick={() => setQuery('comfortable journey from Mumbai to Pune')}
          >
            Comfortable Mumbai → Pune
          </button>
        </div>
      </form>

      {error && <div className="error-message">❌ {error}</div>}

      {result && (
        <div className="transport-result">
          <div className="journey-info">
            <h3>📍 Journey Details</h3>
            <div className="journey-details">
              <div><strong>From:</strong> {result.origin.name}</div>
              <div><strong>To:</strong> {result.destination.name}</div>
              <div><strong>Preference:</strong> {result.preference}</div>
            </div>
          </div>

          {result.summary && (
            <div className="ai-summary">
              <h3>💡 AI Recommendation</h3>
              <p>{result.summary}</p>
            </div>
          )}

          <div className="routes-section">
            <h3>🛣️ Available Routes ({routes.length})</h3>
            <div className="routes-list">
              {routes.map((route, idx) => (
                <div key={route.id || `route-${idx}`} className={`route-card ${expanded === route.id ? 'expanded' : ''}`}>            
                  <div className="route-summary" onClick={() => setExpanded(expanded === route.id ? null : route.id)}>
                    <div className="route-summary-header">
                      <h4>{route.id || `Route ${idx + 1}`}</h4>
                      <span className="badge">{(route.modes || []).join(' → ')}</span>
                    </div>
                    <div className="route-metrics">
                      <div className="metric">
                        <span className="metric-label">⏱️ Duration:</span>
                        <span className="metric-value">{formatMinutes(route.eta_minutes || 0)}</span>
                      </div>
                      <div className="metric">
                        <span className="metric-label">💰 Cost:</span>
                        <span className="metric-value">₹{(route.cost_inr || 0).toFixed(0)}</span>
                      </div>
                      <div className="metric">
                        <span className="metric-label">⭐ Score:</span>
                        <span className="metric-value">{(route.score || 0).toFixed(1)}</span>
                      </div>
                    </div>
                    <div className="route-explanation">
                      <em>{route.explanation || 'No description available'}</em>
                    </div>
                  </div>
                  {expanded === route.id && route.legs && (
                    <div className="route-legs">
                      <h4>Route Segments:</h4>
                      {route.legs.map((leg, idx) => (
                        <div key={idx} className="leg">
                          <div className="leg-mode">
                            <span className="leg-number">{idx + 1}</span>
                            {leg.mode}
                          </div>
                          <div className="leg-details">
                            <div><strong>Duration:</strong> {formatMinutes(leg.duration_s / 60)}</div>
                            {leg.extra && leg.extra.trip_id && (
                              <div className="leg-extra">
                                <div><strong>Trip:</strong> {leg.extra.trip_id}</div>
                                <div><strong>From:</strong> {leg.extra.from_stop}</div>
                                <div><strong>To:</strong> {leg.extra.to_stop}</div>
                                <div><strong>Departure:</strong> {leg.extra.departure_time}</div>
                                <div><strong>Arrival:</strong> {leg.extra.arrival_time}</div>
                              </div>
                            )}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {!loading && !result && !error && (
        <div className="placeholder">
          <p>🚀 Enter a natural language query to find the best transport routes!</p>
          <p className="placeholder-hint">Try asking about routes between cities with your preferred mode (fastest/cheapest/comfortable)</p>
        </div>
      )}
    </div>
  );
};

export default Transport;
