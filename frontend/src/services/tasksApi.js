import { api } from '../lib/apiClient';

// Enhanced task scheduling with AI agent integration
export const scheduleTask = async (payload) => {
  try {
    // First try the enhanced task agent endpoint
    const response = await api.post('/api/v1/chat', {
      message: `Schedule a task: ${payload.task} for ${payload.date} with priority ${payload.priority}`,
      user_id: 'user_001', // This should come from auth context
      conversation_id: null,
      metadata: {
        agent_type: 'task',
        task_data: payload
      }
    });
    return response.data;
  } catch (error) {
    // Fallback to direct task endpoint
    console.warn('Task agent unavailable, using direct endpoint:', error);
    try {
      const response = await api.post('/tasks/schedule-task', payload);
      return response.data;
    } catch (fallbackError) {
      console.error('Both task endpoints failed:', fallbackError);
      throw fallbackError;
    }
  }
};

// Get scheduled tasks
export const getTasks = async (filters = {}) => {
  try {
    const response = await api.get('/tasks', { params: filters });
    return response.data;
  } catch (error) {
    console.error('Failed to fetch tasks:', error);
    throw error;
  }
};

// Update task status
export const updateTask = async (taskId, updates) => {
  try {
    const response = await api.patch(`/tasks/${taskId}`, updates);
    return response.data;
  } catch (error) {
    console.error('Failed to update task:', error);
    throw error;
  }
};

// Delete task
export const deleteTask = async (taskId) => {
  try {
    const response = await api.delete(`/tasks/${taskId}`);
    return response.data;
  } catch (error) {
    console.error('Failed to delete task:', error);
    throw error;
  }
};

// Get task analytics
export const getTaskAnalytics = async (period = 'week') => {
  try {
    const response = await api.get('/tasks/analytics', { params: { period } });
    return response.data;
  } catch (error) {
    console.error('Failed to fetch task analytics:', error);
    throw error;
  }
};

// AI-powered task suggestions
export const getTaskSuggestions = async (context) => {
  try {
    const response = await api.post('/api/v1/chat', {
      message: `Suggest productive tasks for: ${context}`,
      user_id: 'user_001',
      conversation_id: null,
      metadata: {
        agent_type: 'task',
        request_type: 'suggestions'
      }
    });
    return response.data;
  } catch (error) {
    console.error('Failed to get task suggestions:', error);
    throw error;
  }
};

// Parse natural language task input using AI
export const parseNaturalLanguageTask = async (naturalLanguageInput) => {
  try {
    const userId = localStorage.getItem('user_id') || 'user_001';
    const response = await api.post('/tasks/parse-nlp', {
      input: naturalLanguageInput,
      user_id: userId
    });
    return response.data;
  } catch (error) {
    console.error('Failed to parse natural language task:', error);
    throw error;
  }
};
