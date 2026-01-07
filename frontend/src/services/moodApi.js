import axios from 'axios';

const API_BASE_URL = process.env.REACT_APP_API_URL || 'http://localhost:9000';

/**
 * Multimodal Mood Detection API Client
 * Supports text, audio, and multimodal mood analysis
 */

// ============================================================================
// MOOD ANALYSIS
// ============================================================================

/**
 * Analyze mood from text input
 * @param {string} textInput - User's text message or mood description
 * @param {string} userId - User identifier
 * @param {object} context - Additional context (time_of_day, location, etc.)
 * @returns {Promise} Mood analysis result
 */
export const analyzeMoodText = async (textInput, userId = 'default_user', context = {}) => {
  try {
    const response = await axios.post(`${API_BASE_URL}/mood/analyze`, {
      text_input: textInput,
      user_id: userId,
      context
    });
    return response.data;
  } catch (error) {
    console.error('Mood text analysis failed:', error);
    throw error;
  }
};

/**
 * Analyze mood from audio file
 * @param {File} audioFile - Audio file (WAV, MP3, etc.)
 * @param {string} userId - User identifier
 * @param {string} textInput - Optional text message
 * @returns {Promise} Mood analysis result
 */
export const analyzeMoodAudio = async (audioFile, userId = 'default_user', textInput = null) => {
  try {
    const formData = new FormData();
    formData.append('audio_file', audioFile);
    formData.append('user_id', userId);
    if (textInput) {
      formData.append('text_input', textInput);
    }

    const response = await axios.post(`${API_BASE_URL}/mood/analyze-with-audio`, formData, {
      headers: {
        'Content-Type': 'multipart/form-data'
      }
    });
    return response.data;
  } catch (error) {
    console.error('Mood audio analysis failed:', error);
    throw error;
  }
};

/**
 * Analyze mood with multimodal inputs (text + audio)
 * @param {object} params - Analysis parameters
 * @returns {Promise} Mood analysis result
 */
export const analyzeMoodMultimodal = async ({
  textInput = null,
  audioData = null,
  audioFormat = 'wav',
  userId = 'default_user',
  context = {}
}) => {
  try {
    const response = await axios.post(`${API_BASE_URL}/mood/analyze`, {
      text_input: textInput,
      audio_data: audioData,
      audio_format: audioFormat,
      user_id: userId,
      context
    });
    return response.data;
  } catch (error) {
    console.error('Multimodal mood analysis failed:', error);
    throw error;
  }
};

// ============================================================================
// RECOMMENDATIONS
// ============================================================================

/**
 * Get personalized mood-based recommendations
 * @param {object} params - Recommendation parameters
 * @returns {Promise} Recommendation result
 */
export const getMoodRecommendations = async ({
  userId = 'default_user',
  textInput = null,
  audioData = null,
  audioFormat = 'wav',
  availableTime = 30,
  locationType = 'home',
  upcomingEvents = []
}) => {
  try {
    // Use n8n webhook for mood recommendations
    const webhookUrl = 'http://localhost:5678/webhook/trigger';
    
    // Construct query for webhook
    const query = `User mood: ${textInput || 'Not specified'}. Available time: ${availableTime} minutes. Location: ${locationType}. Provide mood-based recommendations.`;
    
    const response = await axios.get(webhookUrl, {
      params: { query }
    });

    // Check if response is text or JSON
    if (typeof response.data === 'string') {
      // Wrap text response in compatible format
      return {
        textResponse: response.data,
        recommendation: {
          type: 'text',
          description: response.data
        }
      };
    }
    
    return response.data;
  } catch (error) {
    console.error('Mood recommendations failed:', error);
    throw error;
  }
};

// ============================================================================
// CONVERSATIONAL INTERFACE
// ============================================================================

/**
 * Chat with mood agent
 * @param {string} message - User's message
 * @param {string} userId - User identifier
 * @param {string} conversationId - Conversation ID
 * @returns {Promise} Chat response
 */
export const chatWithMoodAgent = async (message, userId = 'default_user', conversationId = null) => {
  try {
    const response = await axios.post(`${API_BASE_URL}/mood/chat`, {
      message,
      user_id: userId,
      conversation_id: conversationId
    });
    return response.data;
  } catch (error) {
    console.error('Mood chat failed:', error);
    throw error;
  }
};

// ============================================================================
// FEEDBACK
// ============================================================================

/**
 * Submit feedback on mood recommendation
 * @param {object} feedbackData - Feedback data
 * @returns {Promise} Feedback submission result
 */
export const submitMoodFeedback = async ({
  userId,
  actionId,
  rating,
  followed,
  moodAfter = null,
  notes = null
}) => {
  try {
    const response = await axios.post(`${API_BASE_URL}/mood/feedback`, {
      user_id: userId,
      action_id: actionId,
      rating,
      followed,
      mood_after: moodAfter,
      notes
    });
    return response.data;
  } catch (error) {
    console.error('Mood feedback submission failed:', error);
    throw error;
  }
};

// ============================================================================
// HISTORY & TRENDS
// ============================================================================

/**
 * Get user's mood history
 * @param {string} userId - User identifier
 * @param {number} limit - Number of entries to retrieve
 * @returns {Promise} Mood history
 */
export const getMoodHistory = async (userId = 'default_user', limit = 10) => {
  try {
    const response = await axios.get(`${API_BASE_URL}/mood/history/${userId}`, {
      params: { limit }
    });
    return response.data;
  } catch (error) {
    console.error('Mood history retrieval failed:', error);
    throw error;
  }
};

// ============================================================================
// HEALTH CHECK
// ============================================================================

/**
 * Check mood service health
 * @returns {Promise} Service health status
 */
export const checkMoodServiceHealth = async () => {
  try {
    const response = await axios.get(`${API_BASE_URL}/mood/health`);
    return response.data;
  } catch (error) {
    console.error('Mood service health check failed:', error);
    throw error;
  }
};

// ============================================================================
// LEGACY SUPPORT (Backward Compatibility)
// ============================================================================

/**
 * Legacy mood plan endpoint
 * @deprecated Use getMoodRecommendations instead
 */
export const getMoodPlan = async (mood, city = null, userId = 'default_user') => {
  try {
    const response = await axios.post(`${API_BASE_URL}/mood/plan`, {
      mood,
      city,
      user_id: userId
    });
    return response.data;
  } catch (error) {
    console.error('Mood plan failed:', error);
    throw error;
  }
};

/**
 * Legacy mood experience endpoint
 * @deprecated Use chatWithMoodAgent or getMoodRecommendations instead
 */
export const moodRecommend = async (payload) => {
  try {
    const response = await axios.post(`${API_BASE_URL}/mood/experience`, {
      mood: payload.mood,
      city: payload.location,
      userId: payload.userId,
      conversationId: payload.conversationId
    });
    return response.data;
  } catch (error) {
    console.error('Mood experience failed:', error);
    // Return fallback data
    return {
      message: 'Service temporarily unavailable',
      data: null
    };
  }
};

// ============================================================================
// UTILITY FUNCTIONS
// ============================================================================

/**
 * Convert audio blob to base64
 * @param {Blob} blob - Audio blob
 * @returns {Promise<string>} Base64 encoded audio
 */
export const audioToBase64 = (blob) => {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onloadend = () => {
      const base64 = reader.result.split(',')[1];
      resolve(base64);
    };
    reader.onerror = reject;
    reader.readAsDataURL(blob);
  });
};

/**
 * Get current time of day
 * @returns {string} Time of day category
 */
export const getTimeOfDay = () => {
  const hour = new Date().getHours();
  if (hour >= 5 && hour < 12) return 'morning';
  if (hour >= 12 && hour < 17) return 'afternoon';
  if (hour >= 17 && hour < 21) return 'evening';
  return 'night';
};

/**
 * Get mood emoji
 * @param {string} mood - Mood category
 * @returns {string} Emoji representation
 */
export const getMoodEmoji = (mood) => {
  const emojiMap = {
    happy: '😊',
    sad: '😢',
    stressed: '😰',
    calm: '😌',
    anxious: '😟',
    energetic: '⚡',
    tired: '😴',
    neutral: '😐'
  };
  return emojiMap[mood.toLowerCase()] || '😐';
};

/**
 * Get mood color
 * @param {string} mood - Mood category
 * @returns {string} Color hex code
 */
export const getMoodColor = (mood) => {
  const colorMap = {
    happy: '#FFD700',
    sad: '#4682B4',
    stressed: '#FF6B6B',
    calm: '#98D8C8',
    anxious: '#FFA500',
    energetic: '#FF1493',
    tired: '#9370DB',
    neutral: '#A9A9A9'
  };
  return colorMap[mood.toLowerCase()] || '#A9A9A9';
};

export default {
  analyzeMoodText,
  analyzeMoodAudio,
  analyzeMoodMultimodal,
  getMoodRecommendations,
  chatWithMoodAgent,
  submitMoodFeedback,
  getMoodHistory,
  checkMoodServiceHealth,
  getMoodPlan,
  moodRecommend,
  audioToBase64,
  getTimeOfDay,
  getMoodEmoji,
  getMoodColor
};
