import React, { createContext, useContext, useReducer, useEffect } from 'react';
import { 
  scheduleTask, 
  getTasks, 
  updateTask, 
  deleteTask, 
  getTaskAnalytics,
  getTaskSuggestions 
} from '../services/tasksApi';

// Task Context
const TaskContext = createContext();

// Task Action Types
const TASK_ACTIONS = {
  SET_LOADING: 'SET_LOADING',
  SET_TASKS: 'SET_TASKS',
  ADD_TASK: 'ADD_TASK',
  UPDATE_TASK: 'UPDATE_TASK',
  DELETE_TASK: 'DELETE_TASK',
  SET_ANALYTICS: 'SET_ANALYTICS',
  SET_SUGGESTIONS: 'SET_SUGGESTIONS',
  SET_ERROR: 'SET_ERROR',
  CLEAR_ERROR: 'CLEAR_ERROR'
};

// Task Reducer
const taskReducer = (state, action) => {
  switch (action.type) {
    case TASK_ACTIONS.SET_LOADING:
      return { ...state, loading: action.payload };
    
    case TASK_ACTIONS.SET_TASKS:
      return { 
        ...state, 
        tasks: action.payload,
        loading: false,
        error: null
      };
    
    case TASK_ACTIONS.ADD_TASK:
      return { 
        ...state, 
        tasks: [...state.tasks, action.payload],
        loading: false,
        error: null
      };
    
    case TASK_ACTIONS.UPDATE_TASK:
      return { 
        ...state, 
        tasks: state.tasks.map(task => 
          task.id === action.payload.id ? { ...task, ...action.payload } : task
        ),
        loading: false,
        error: null
      };
    
    case TASK_ACTIONS.DELETE_TASK:
      return { 
        ...state, 
        tasks: state.tasks.filter(task => task.id !== action.payload),
        loading: false,
        error: null
      };
    
    case TASK_ACTIONS.SET_ANALYTICS:
      return { 
        ...state, 
        analytics: action.payload,
        loading: false
      };
    
    case TASK_ACTIONS.SET_SUGGESTIONS:
      return { 
        ...state, 
        suggestions: action.payload,
        loading: false
      };
    
    case TASK_ACTIONS.SET_ERROR:
      return { 
        ...state, 
        error: action.payload,
        loading: false
      };
    
    case TASK_ACTIONS.CLEAR_ERROR:
      return { 
        ...state, 
        error: null
      };
    
    default:
      return state;
  }
};

// Initial State
const initialState = {
  tasks: [],
  analytics: {
    totalTasks: 0,
    completedTasks: 0,
    pendingTasks: 0,
    overdueTasks: 0,
    productivityScore: 0,
    weeklyProgress: []
  },
  suggestions: [],
  loading: false,
  error: null
};

// Task Provider Component
export const TaskProvider = ({ children }) => {
  const [state, dispatch] = useReducer(taskReducer, initialState);

  // Load tasks from localStorage on initialization
  useEffect(() => {
    loadTasksFromStorage();
  }, []);

  // Save tasks to localStorage whenever tasks change
  useEffect(() => {
    if (state.tasks.length > 0) {
      localStorage.setItem('scheduledTasks', JSON.stringify(state.tasks));
    }
  }, [state.tasks]);

  const loadTasksFromStorage = () => {
    try {
      const savedTasks = localStorage.getItem('scheduledTasks');
      if (savedTasks) {
        const tasks = JSON.parse(savedTasks);
        dispatch({ type: TASK_ACTIONS.SET_TASKS, payload: tasks });
        updateAnalytics(tasks);
      }
    } catch (error) {
      console.error('Error loading tasks from storage:', error);
    }
  };

  const updateAnalytics = (tasks) => {
    const now = new Date();
    const total = tasks.length;
    const completed = tasks.filter(t => t.status === 'completed').length;
    const pending = tasks.filter(t => t.status === 'scheduled').length;
    const overdue = tasks.filter(t => 
      new Date(t.due_date) < now && t.status !== 'completed'
    ).length;
    
    const productivityScore = total > 0 ? Math.round((completed / total) * 100) : 0;
    
    // Calculate weekly progress (last 7 days)
    const weeklyProgress = [];
    for (let i = 6; i >= 0; i--) {
      const date = new Date(now);
      date.setDate(date.getDate() - i);
      const dayTasks = tasks.filter(t => {
        const taskDate = new Date(t.created_at);
        return taskDate.toDateString() === date.toDateString();
      });
      
      weeklyProgress.push({
        date: date.toISOString().split('T')[0],
        created: dayTasks.length,
        completed: dayTasks.filter(t => t.status === 'completed').length
      });
    }

    const analytics = {
      totalTasks: total,
      completedTasks: completed,
      pendingTasks: pending,
      overdueTasks: overdue,
      productivityScore,
      weeklyProgress
    };

    dispatch({ type: TASK_ACTIONS.SET_ANALYTICS, payload: analytics });
  };

  // Action Creators
  const createTask = async (taskData) => {
    dispatch({ type: TASK_ACTIONS.SET_LOADING, payload: true });
    try {
      // Try to schedule with backend
      let backendResult = null;
      try {
        backendResult = await scheduleTask(taskData);
      } catch (error) {
        console.warn('Backend scheduling failed, creating locally:', error);
      }

      // Create local task
      const newTask = {
        id: backendResult?.task_id || `task_${Date.now()}`,
        description: taskData.task,
        due_date: taskData.date,
        priority: taskData.priority || 'medium',
        category: taskData.category || 'other',
        estimated_duration: taskData.estimated_duration || 60,
        notes: taskData.notes || '',
        status: 'scheduled',
        created_at: new Date().toISOString(),
        synced_to_backend: !!backendResult,
        backend_data: backendResult
      };

      dispatch({ type: TASK_ACTIONS.ADD_TASK, payload: newTask });
      updateAnalytics([...state.tasks, newTask]);
      
      return newTask;
    } catch (error) {
      dispatch({ type: TASK_ACTIONS.SET_ERROR, payload: error.message });
      throw error;
    }
  };

  const updateTaskStatus = async (taskId, updates) => {
    try {
      const updatedTask = { ...updates, id: taskId };
      
      // Try to update on backend if task was synced
      const task = state.tasks.find(t => t.id === taskId);
      if (task?.synced_to_backend) {
        try {
          await updateTask(taskId, updates);
        } catch (error) {
          console.warn('Backend update failed, updating locally:', error);
        }
      }

      dispatch({ type: TASK_ACTIONS.UPDATE_TASK, payload: updatedTask });
      
      const updatedTasks = state.tasks.map(t => 
        t.id === taskId ? { ...t, ...updates } : t
      );
      updateAnalytics(updatedTasks);
      
      return updatedTask;
    } catch (error) {
      dispatch({ type: TASK_ACTIONS.SET_ERROR, payload: error.message });
      throw error;
    }
  };

  const removeTask = async (taskId) => {
    try {
      const task = state.tasks.find(t => t.id === taskId);
      
      // Try to delete from backend if task was synced
      if (task?.synced_to_backend) {
        try {
          await deleteTask(taskId);
        } catch (error) {
          console.warn('Backend deletion failed, deleting locally:', error);
        }
      }

      dispatch({ type: TASK_ACTIONS.DELETE_TASK, payload: taskId });
      
      const remainingTasks = state.tasks.filter(t => t.id !== taskId);
      updateAnalytics(remainingTasks);
      
    } catch (error) {
      dispatch({ type: TASK_ACTIONS.SET_ERROR, payload: error.message });
      throw error;
    }
  };

  const loadTaskSuggestions = async (context) => {
    dispatch({ type: TASK_ACTIONS.SET_LOADING, payload: true });
    try {
      const suggestions = await getTaskSuggestions(context);
      dispatch({ type: TASK_ACTIONS.SET_SUGGESTIONS, payload: suggestions });
    } catch (error) {
      console.warn('Failed to load task suggestions:', error);
      // Provide fallback suggestions
      const fallbackSuggestions = [
        'Review and organize emails',
        'Plan tomorrow\'s priorities',
        'Take a 15-minute break',
        'Update project status',
        'Schedule weekly team meeting'
      ];
      dispatch({ type: TASK_ACTIONS.SET_SUGGESTIONS, payload: fallbackSuggestions });
    }
  };

  const clearError = () => {
    dispatch({ type: TASK_ACTIONS.CLEAR_ERROR });
  };

  const contextValue = {
    // State
    ...state,
    
    // Actions
    createTask,
    updateTaskStatus,
    removeTask,
    loadTaskSuggestions,
    clearError,
    
    // Utilities
    getTasksByStatus: (status) => state.tasks.filter(t => t.status === status),
    getTasksByPriority: (priority) => state.tasks.filter(t => t.priority === priority),
    getTasksByCategory: (category) => state.tasks.filter(t => t.category === category),
    getOverdueTasks: () => state.tasks.filter(t => 
      new Date(t.due_date) < new Date() && t.status !== 'completed'
    ),
    getTodaysTasks: () => {
      const today = new Date().toDateString();
      return state.tasks.filter(t => 
        new Date(t.due_date).toDateString() === today
      );
    }
  };

  return (
    <TaskContext.Provider value={contextValue}>
      {children}
    </TaskContext.Provider>
  );
};

// Custom hook to use Task context
export const useTask = () => {
  const context = useContext(TaskContext);
  if (!context) {
    throw new Error('useTask must be used within a TaskProvider');
  }
  return context;
};

export default TaskContext;