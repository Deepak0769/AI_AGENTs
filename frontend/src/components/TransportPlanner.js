import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import './TransportPlanner.css';
import { queryTransport } from '../services/transportApi';

const TransportPlanner = () => {
  const [query, setQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');

  const exampleQueries = [
    "recommend transport from Bangalore to Mysore with minimal cost",
    "fastest route from Mumbai to Pune",
    "comfortable journey from Delhi to Agra",
    "cheap transport from Chennai to Pondicherry",
    "best route from Kolkata to Darjeeling tomorrow morning"
  ];

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!query.trim()) {
      setError('Please enter a transport query');
      return;
    }

    setLoading(true);
    setError('');
    setResult(null);

    try {
      const response = await queryTransport(query);
      setResult(response);
    } catch (err) {
      setError(err.message || 'Failed to get transport recommendations');
    } finally {
      setLoading(false);
    }
  };

  const handleExampleClick = (example) => {
    setQuery(example);
    setError('');
    setResult(null);
  };

  const getTransportIcon = (mode) => {
    const icons = {
      'walk': '🚶',
      'bus': '🚌',
      'train': '🚆',
      'metro': '🚇',
      'car': '🚗',
      'taxi': '🚕',
      'bike': '🚴',
      'flight': '✈️',
      'auto': '🛺'
    };
    return icons[mode.toLowerCase()] || '🚌';
  };

  const formatDuration = (minutes) => {
    if (minutes < 60) return `${Math.round(minutes)} mins`;
    const hours = Math.floor(minutes / 60);
    const mins = Math.round(minutes % 60);
    return mins > 0 ? `${hours}h ${mins}m` : `${hours}h`;
  };

  const getPreferenceColor = (preference) => {
    const colors = {
      'fastest': '#3b82f6',
      'cheapest': '#10b981',
      'comfortable': '#8b5cf6'
    };
    return colors[preference] || '#3b82f6';
  };

  return (
    <div className="transport-planner">
      <div className="transport-planner-header">
        <h2>🚗 Smart Transport Planner</h2>
        <p className="transport-planner-subtitle">
          Ask me about routes in natural language - Powered by AI via n8n workflow automation
        </p>
      </div>

      <form onSubmit={handleSubmit} className="transport-query-form">
        <div className="query-input-group">
          <textarea
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Ask me anything about routes... e.g., 'recommend transport from Bangalore to Mysore with minimal cost'"
            className="query-textarea"
            rows="3"
          />
          <button
            type="submit"
            disabled={loading || !query.trim()}
            className="query-submit-btn"
          >
            {loading ? (
              <>
                <span className="loading-spinner"></span>
                Finding Routes...
              </>
            ) : (
              <>
                <span>🔍</span>
                Get Routes
              </>
            )}
          </button>
        </div>

        <div className="example-queries">
          <span className="example-label">Try these:</span>
          <div className="example-chips">
            {exampleQueries.map((example, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => handleExampleClick(example)}
                className="example-chip"
              >
                {example}
              </button>
            ))}
          </div>
        </div>
      </form>

      {error && (
        <div className="error-message">
          <span className="error-icon">⚠️</span>
          {error}
        </div>
      )}

      {result && (
        <div className="transport-results">
          {/* Display text response from n8n webhook if available */}
          {result.textResponse ? (
            <div className="webhook-text-response">
              <div className="response-header">
                <span className="response-icon">🚗</span>
                <h3>Transport Recommendations</h3>
              </div>
              <div className="response-content">
                <ReactMarkdown>{result.textResponse}</ReactMarkdown>
              </div>
            </div>
          ) : (
            <>
              <div className="route-summary">
                <div className="summary-header">
                  <div className="route-endpoints">
                    <div className="endpoint">
                      <span className="endpoint-icon">📍</span>
                      <div>
                        <div className="endpoint-label">From</div>
                        <div className="endpoint-name">{result.origin.name}</div>
                      </div>
                    </div>
                    <div className="route-arrow">→</div>
                <div className="endpoint">
                  <span className="endpoint-icon">🎯</span>
                  <div>
                    <div className="endpoint-label">To</div>
                    <div className="endpoint-name">{result.destination.name}</div>
                  </div>
                </div>
              </div>
              <div 
                className="preference-badge"
                style={{ backgroundColor: getPreferenceColor(result.preference) }}
              >
                {result.preference}
              </div>
            </div>

            <div className="summary-text">
              <span className="summary-icon">💡</span>
              {result.summary}
            </div>
          </div>

          <div className="routes-list">
            <h3 className="routes-title">Available Routes ({result.routes.length})</h3>
            {result.routes.map((route, idx) => (
              <div key={idx} className="route-card">
                <div className="route-header">
                  <div className="route-rank">#{idx + 1}</div>
                  <div className="route-modes">
                    {(route.modes || []).map((mode, mIdx) => (
                      <span key={mIdx} className="mode-badge">
                        {getTransportIcon(mode)} {mode}
                      </span>
                    ))}
                  </div>
                  <div className="route-score">
                    <span className="score-label">Score</span>
                    <span className="score-value">{(route.score || 0).toFixed(1)}</span>
                  </div>
                </div>

                <div className="route-details">
                  <div className="route-detail-item">
                    <span className="detail-icon">⏱️</span>
                    <div>
                      <div className="detail-label">Duration</div>
                      <div className="detail-value">{formatDuration(route.eta_minutes)}</div>
                    </div>
                  </div>

                  <div className="route-detail-item">
                    <span className="detail-icon">💰</span>
                    <div>
                      <div className="detail-label">Cost</div>
                      <div className="detail-value">₹{(route.cost_inr || 0).toFixed(0)}</div>
                    </div>
                  </div>

                  <div className="route-detail-item">
                    <span className="detail-icon">📏</span>
                    <div>
                      <div className="detail-label">Distance</div>
                      <div className="detail-value">{(route.distance_km || 0).toFixed(1)} km</div>
                    </div>
                  </div>

                  {route.carbon_kg && (
                    <div className="route-detail-item">
                      <span className="detail-icon">🌱</span>
                      <div>
                        <div className="detail-label">Carbon</div>
                        <div className="detail-value">{(route.carbon_kg || 0).toFixed(2)} kg</div>
                      </div>
                    </div>
                  )}
                </div>

                {route.segments && route.segments.length > 0 && (
                  <div className="route-segments">
                    <div className="segments-title">Route Steps:</div>
                    {route.segments.map((segment, sIdx) => (
                      <div key={sIdx} className="segment-item">
                        <span className="segment-number">{sIdx + 1}</span>
                        <span className="segment-mode">
                          {getTransportIcon(segment.mode)} {segment.mode}
                        </span>
                        {segment.line && (
                          <span className="segment-line">Line: {segment.line}</span>
                        )}
                        <span className="segment-duration">
                          {formatDuration(segment.duration_minutes)}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
            </>
          )}
        </div>
      )}

      {loading && (
        <div className="loading-overlay">
          <div className="loading-content">
            <div className="loading-spinner-large"></div>
            <p>Finding the best routes for you...</p>
          </div>
        </div>
      )}
    </div>
  );
};

export default TransportPlanner;
