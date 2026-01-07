import React, { useState, useEffect, useRef } from 'react';
import ReactMarkdown from 'react-markdown';
import './MoodAnalyzer.css';
import {
  analyzeMoodText,
  analyzeMoodAudio,
  getMoodRecommendations,
  submitMoodFeedback,
  getMoodHistory,
  audioToBase64,
  getTimeOfDay,
  getMoodEmoji,
  getMoodColor
} from '../services/moodApi';

const MoodAnalyzer = () => {
  // State management
  const [textInput, setTextInput] = useState('');
  const [moodResult, setMoodResult] = useState(null);
  const [recommendation, setRecommendation] = useState(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [audioBlob, setAudioBlob] = useState(null);
  const [error, setError] = useState(null);
  const [showHistory, setShowHistory] = useState(false);
  const [history, setHistory] = useState(null);
  const [feedbackShown, setFeedbackShown] = useState(false);
  const [availableTime, setAvailableTime] = useState(30);
  const [locationType, setLocationType] = useState('home');

  // Refs
  const mediaRecorderRef = useRef(null);
  const audioChunksRef = useRef([]);

  const userId = 'user_' + (localStorage.getItem('userId') || Date.now());

  useEffect(() => {
    localStorage.setItem('userId', userId);
  }, [userId]);

  // ============================================================================
  // AUDIO RECORDING
  // ============================================================================

  const startRecording = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mediaRecorder = new MediaRecorder(stream);
      mediaRecorderRef.current = mediaRecorder;
      audioChunksRef.current = [];

      mediaRecorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          audioChunksRef.current.push(event.data);
        }
      };

      mediaRecorder.onstop = () => {
        const audioBlob = new Blob(audioChunksRef.current, { type: 'audio/wav' });
        setAudioBlob(audioBlob);
        stream.getTracks().forEach(track => track.stop());
      };

      mediaRecorder.start();
      setIsRecording(true);
      setError(null);
    } catch (err) {
      setError('Microphone access denied. Please enable microphone permissions.');
      console.error('Recording error:', err);
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && isRecording) {
      mediaRecorderRef.current.stop();
      setIsRecording(false);
    }
  };

  const clearAudio = () => {
    setAudioBlob(null);
    audioChunksRef.current = [];
  };

  // ============================================================================
  // MOOD ANALYSIS
  // ============================================================================

  const handleAnalyzeMood = async () => {
    if (!textInput && !audioBlob) {
      setError('Please enter text or record audio');
      return;
    }

    setIsAnalyzing(true);
    setError(null);
    setMoodResult(null);
    setRecommendation(null);
    setFeedbackShown(false);

    try {
      let result;

      if (audioBlob && textInput) {
        // Multimodal analysis
        const audioFile = new File([audioBlob], 'recording.wav', { type: 'audio/wav' });
        result = await analyzeMoodAudio(audioFile, userId, textInput);
      } else if (audioBlob) {
        // Audio only
        const audioFile = new File([audioBlob], 'recording.wav', { type: 'audio/wav' });
        result = await analyzeMoodAudio(audioFile, userId);
      } else {
        // Text only
        const context = {
          time_of_day: getTimeOfDay(),
          location_type: locationType
        };
        result = await analyzeMoodText(textInput, userId, context);
      }

      setMoodResult(result);

      // Automatically get recommendations
      const recResult = await getMoodRecommendations({
        userId,
        textInput: textInput || null,
        availableTime,
        locationType
      });

      // Handle text response from n8n webhook
      if (recResult.textResponse) {
        setRecommendation({
          textResponse: recResult.textResponse,
          type: 'text',
          title: 'AI Recommendation',
          description: recResult.textResponse,
          duration: availableTime
        });
      } else {
        setRecommendation(recResult.recommendation);
      }
    } catch (err) {
      setError('Analysis failed. Please try again.');
      console.error('Mood analysis error:', err);
    } finally {
      setIsAnalyzing(false);
    }
  };

  // ============================================================================
  // FEEDBACK
  // ============================================================================

  const handleSubmitFeedback = async (rating, followed) => {
    if (!recommendation) return;

    try {
      const actionId = `${recommendation.type}_${Date.now()}`;
      await submitMoodFeedback({
        userId,
        actionId,
        rating,
        followed,
        moodAfter: null,
        notes: null
      });
      setFeedbackShown(true);
      setTimeout(() => setFeedbackShown(false), 3000);
    } catch (err) {
      console.error('Feedback submission error:', err);
    }
  };

  // ============================================================================
  // HISTORY
  // ============================================================================

  const loadHistory = async () => {
    try {
      const historyData = await getMoodHistory(userId, 10);
      setHistory(historyData);
      setShowHistory(true);
    } catch (err) {
      console.error('History loading error:', err);
    }
  };

  // ============================================================================
  // RENDER
  // ============================================================================

  return (
    <div className="mood-analyzer">
      <div className="mood-header">
        <h2>🧠 Mood Analyzer</h2>
        <p>Share how you're feeling through text or voice</p>
      </div>

      {error && (
        <div className="mood-error">
          ⚠️ {error}
        </div>
      )}

      {/* Input Section */}
      <div className="mood-input-section">
        <div className="text-input-container">
          <textarea
            value={textInput}
            onChange={(e) => setTextInput(e.target.value)}
            placeholder="How are you feeling today? Describe your mood..."
            rows={4}
            disabled={isAnalyzing}
          />
        </div>

        <div className="audio-input-container">
          <div className="audio-controls">
            {!isRecording && !audioBlob && (
              <button 
                onClick={startRecording}
                className="btn-record"
                disabled={isAnalyzing}
              >
                🎤 Record Voice
              </button>
            )}

            {isRecording && (
              <button onClick={stopRecording} className="btn-stop-record">
                ⏹️ Stop Recording
              </button>
            )}

            {audioBlob && (
              <div className="audio-preview">
                <span>✓ Audio recorded</span>
                <button onClick={clearAudio} className="btn-clear-audio">
                  ✕ Clear
                </button>
              </div>
            )}
          </div>
        </div>

        <div className="context-controls">
          <div className="context-item">
            <label>Available Time:</label>
            <select 
              value={availableTime} 
              onChange={(e) => setAvailableTime(Number(e.target.value))}
              disabled={isAnalyzing}
            >
              <option value={5}>5 minutes</option>
              <option value={10}>10 minutes</option>
              <option value={15}>15 minutes</option>
              <option value={30}>30 minutes</option>
              <option value={60}>1 hour</option>
            </select>
          </div>

          <div className="context-item">
            <label>Location:</label>
            <select 
              value={locationType} 
              onChange={(e) => setLocationType(e.target.value)}
              disabled={isAnalyzing}
            >
              <option value="home">Home</option>
              <option value="office">Office</option>
              <option value="public">Public</option>
              <option value="commute">Commuting</option>
            </select>
          </div>
        </div>

        <button 
          onClick={handleAnalyzeMood}
          className="btn-analyze"
          disabled={isAnalyzing || (!textInput && !audioBlob)}
        >
          {isAnalyzing ? '⏳ Analyzing...' : '🔍 Analyze Mood'}
        </button>
      </div>

      {/* Results Section */}
      {moodResult && (
        <div className="mood-results">
          <div className="mood-detection">
            <h3>Detected Mood</h3>
            <div 
              className="mood-badge"
              style={{ 
                backgroundColor: getMoodColor(moodResult.dominant_mood),
                color: '#fff'
              }}
            >
              <span className="mood-emoji">{getMoodEmoji(moodResult.dominant_mood)}</span>
              <span className="mood-name">{moodResult.dominant_mood}</span>
              <span className="mood-confidence">
                {(moodResult.confidence * 100).toFixed(0)}% confident
              </span>
            </div>

            <div className="mood-vector">
              <h4>Mood Distribution</h4>
              {Object.entries(moodResult.mood_vector)
                .sort((a, b) => b[1] - a[1])
                .slice(0, 4)
                .map(([mood, prob]) => (
                  <div key={mood} className="mood-bar">
                    <span className="mood-label">
                      {getMoodEmoji(mood)} {mood}
                    </span>
                    <div className="mood-progress">
                      <div 
                        className="mood-progress-fill"
                        style={{ 
                          width: `${prob * 100}%`,
                          backgroundColor: getMoodColor(mood)
                        }}
                      />
                    </div>
                    <span className="mood-percent">{(prob * 100).toFixed(0)}%</span>
                  </div>
                ))}
            </div>

            {moodResult.modalities_used && (
              <div className="modalities-used">
                <strong>Analysis from:</strong> {moodResult.modalities_used.join(', ')}
              </div>
            )}
          </div>

          {/* Recommendation Section */}
          {recommendation && (
            <div className="mood-recommendation">
              <h3>💡 Personalized Recommendation</h3>
              
              {recommendation.textResponse ? (
                // Display n8n webhook text response with markdown
                <div className="recommendation-card webhook-response">
                  <div className="rec-header">
                    <h4>{recommendation.title || 'AI Recommendation'}</h4>
                    <span className="rec-duration">⏱️ {recommendation.duration || availableTime} min</span>
                  </div>
                  <div className="markdown-content">
                    <ReactMarkdown>{recommendation.textResponse}</ReactMarkdown>
                  </div>
                </div>
              ) : (
                // Display structured recommendation
                <div className="recommendation-card">
                  <div className="rec-header">
                    <h4>{recommendation.title}</h4>
                    <span className="rec-duration">⏱️ {recommendation.duration} min</span>
                  </div>

                  <p className="rec-description">{recommendation.description}</p>

                {recommendation.actions && recommendation.actions.length > 0 && (
                  <div className="rec-actions">
                    <h5>Steps to follow:</h5>
                    <ol>
                      {recommendation.actions.map((action, idx) => (
                        <li key={idx}>{action}</li>
                      ))}
                    </ol>
                  </div>
                )}

                {recommendation.expected_benefit && (
                  <div className="rec-benefit">
                    <strong>Expected benefit:</strong> {recommendation.expected_benefit}
                  </div>
                )}

                {/* Feedback Buttons */}
                {!feedbackShown && (
                  <div className="rec-feedback">
                    <p>Was this helpful?</p>
                    <div className="feedback-buttons">
                      <button 
                        onClick={() => handleSubmitFeedback(5, true)}
                        className="btn-feedback btn-positive"
                      >
                        👍 Very Helpful
                      </button>
                      <button 
                        onClick={() => handleSubmitFeedback(3, true)}
                        className="btn-feedback btn-neutral"
                      >
                        👌 Somewhat
                      </button>
                      <button 
                        onClick={() => handleSubmitFeedback(1, false)}
                        className="btn-feedback btn-negative"
                      >
                        👎 Not Helpful
                      </button>
                    </div>
                  </div>
                )}

                {feedbackShown && (
                  <div className="feedback-thanks">
                    ✓ Thank you for your feedback!
                  </div>
                )}
              </div>
            )}
          </div>
          )}
        </div>
      )}

      {/* Content Recommendations */}
      <div className="mood-history-section">
        <button onClick={loadHistory} className="btn-history">
          📊 View Mood History
        </button>

        {showHistory && history && (
          <div className="mood-history">
            <div className="history-header">
              <h3>Mood History & Trends</h3>
              <button onClick={() => setShowHistory(false)} className="btn-close">✕</button>
            </div>

            {history.trends && (
              <div className="mood-trends">
                <h4>Your Mood Distribution</h4>
                {Object.entries(history.trends.mood_distribution || {})
                  .sort((a, b) => b[1] - a[1])
                  .map(([mood, percentage]) => (
                    <div key={mood} className="trend-bar">
                      <span>{getMoodEmoji(mood)} {mood}</span>
                      <div className="trend-progress">
                        <div 
                          style={{ 
                            width: `${percentage * 100}%`,
                            backgroundColor: getMoodColor(mood)
                          }}
                        />
                      </div>
                      <span>{(percentage * 100).toFixed(0)}%</span>
                    </div>
                  ))}
                <p className="trend-summary">
                  Most common mood: <strong>{getMoodEmoji(history.trends.most_common_mood)} {history.trends.most_common_mood}</strong>
                </p>
              </div>
            )}

            {history.history && history.history.length > 0 && (
              <div className="history-entries">
                <h4>Recent Entries ({history.history.length})</h4>
                {history.history.map((entry, idx) => (
                  <div key={idx} className="history-entry">
                    <span className="entry-mood">
                      {getMoodEmoji(entry.dominant_mood)} {entry.dominant_mood}
                    </span>
                    <span className="entry-confidence">
                      {(entry.confidence * 100).toFixed(0)}%
                    </span>
                    <span className="entry-time">
                      {new Date(entry.timestamp * 1000).toLocaleString()}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

export default MoodAnalyzer;
