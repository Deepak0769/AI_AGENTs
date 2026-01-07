import React, { useState, useEffect } from "react";
import styled from "styled-components";
import { motion, AnimatePresence } from "framer-motion";
import { FiCalendar, FiClock, FiUser, FiCheck, FiX, FiPlus, FiEdit3, FiTrash2, FiFilter, FiZap, FiTarget, FiTrendingUp, FiMessageSquare } from "react-icons/fi";
import { scheduleTask, parseNaturalLanguageTask } from "../services/tasksApi";
import { useTask } from "../contexts/TaskContext";
import { 
  initializeGoogleAPI, 
  initializeTokenClient, 
  isGoogleSignedIn, 
  signOutGoogle 
} from "../utils/googleApi";
import "./TaskScheduler.css";

const CLIENT_ID = process.env.REACT_APP_GOOGLE_CLIENT_ID;
const API_KEY = process.env.REACT_APP_GOOGLE_API_KEY;
const DISCOVERY_DOC = "https://www.googleapis.com/discovery/v1/apis/calendar/v3/rest";
const SCOPES = "https://www.googleapis.com/auth/calendar.events";

const TaskSchedulerContainer = styled(motion.div)`
  background: var(--bg-primary);
  border-radius: 20px;
  padding: 2rem;
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.1);
  margin: 1rem;
  position: relative;
  overflow: hidden;

  &::before {
    content: '';
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 4px;
    background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
  }
`;

const Header = styled.div`
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 2rem;
  
  h2 {
    color: var(--text-primary);
    font-size: 1.8rem;
    font-weight: 700;
    display: flex;
    align-items: center;
    gap: 0.5rem;
  }
  
  p {
    color: var(--text-secondary);
    margin: 0.5rem 0 0 0;
    font-size: 0.95rem;
  }
`;

const StatsGrid = styled.div`
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 1rem;
  margin-bottom: 2rem;
`;

const StatCard = styled(motion.div)`
  background: linear-gradient(135deg, ${props => props.gradient});
  padding: 1.5rem;
  border-radius: 15px;
  color: white;
  position: relative;
  overflow: hidden;

  &::before {
    content: '';
    position: absolute;
    top: -50%;
    right: -50%;
    width: 100px;
    height: 100px;
    background: rgba(255, 255, 255, 0.1);
    border-radius: 50%;
  }

  .stat-icon {
    font-size: 2rem;
    margin-bottom: 0.5rem;
  }

  .stat-value {
    font-size: 1.8rem;
    font-weight: 700;
    margin-bottom: 0.2rem;
  }

  .stat-label {
    font-size: 0.9rem;
    opacity: 0.9;
  }
`;

const GoogleAuthSection = styled.div`
  background: var(--bg-secondary);
  border: 2px dashed var(--border-color);
  border-radius: 15px;
  padding: 1.5rem;
  margin-bottom: 2rem;
  text-align: center;
  transition: all 0.3s ease;

  &:hover {
    border-color: var(--primary-color);
    box-shadow: 0 5px 15px rgba(102, 126, 234, 0.1);
  }
`;

const GoogleButton = styled(motion.button)`
  background: linear-gradient(135deg, #4285f4, #34a853);
  color: white;
  border: none;
  padding: 0.8rem 1.5rem;
  border-radius: 10px;
  font-weight: 600;
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 0.5rem;
  margin: 0 auto;
  font-size: 0.95rem;
  transition: all 0.3s ease;

  &:hover:not(:disabled) {
    transform: translateY(-2px);
    box-shadow: 0 5px 15px rgba(66, 133, 244, 0.3);
  }

  &:disabled {
    opacity: 0.6;
    cursor: not-allowed;
  }
`;

const SignedInStatus = styled.div`
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 1rem;
  
  .status-text {
    color: var(--success-color);
    font-weight: 600;
    display: flex;
    align-items: center;
    gap: 0.5rem;
  }
`;

const TaskForm = styled(motion.form)`
  background: var(--bg-secondary);
  border-radius: 15px;
  padding: 2rem;
  margin-bottom: 2rem;
`;

const FormGrid = styled.div`
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
  gap: 1.5rem;
  margin-bottom: 1.5rem;
`;

const FormGroup = styled.div`
  display: flex;
  flex-direction: column;
  gap: 0.5rem;

  label {
    color: var(--text-primary);
    font-weight: 600;
    font-size: 0.9rem;
    display: flex;
    align-items: center;
    gap: 0.5rem;
  }

  input, select, textarea {
    padding: 0.8rem;
    border: 2px solid var(--border-color);
    border-radius: 10px;
    background: var(--bg-primary);
    color: var(--text-primary);
    font-size: 0.95rem;
    transition: all 0.3s ease;

    &:focus {
      outline: none;
      border-color: var(--primary-color);
      box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.1);
    }
  }

  textarea {
    min-height: 100px;
    resize: vertical;
    font-family: inherit;
  }
`;

const PrioritySelector = styled.div`
  display: flex;
  gap: 0.5rem;

  button {
    flex: 1;
    padding: 0.6rem;
    border: 2px solid var(--border-color);
    border-radius: 8px;
    background: var(--bg-primary);
    color: var(--text-secondary);
    cursor: pointer;
    transition: all 0.3s ease;
    font-size: 0.85rem;
    font-weight: 500;

    &.active {
      border-color: var(--primary-color);
      background: var(--primary-color);
      color: white;
    }

    &.high {
      &.active {
        background: var(--error-color);
        border-color: var(--error-color);
      }
    }

    &.medium {
      &.active {
        background: var(--warning-color);
        border-color: var(--warning-color);
      }
    }

    &.low {
      &.active {
        background: var(--success-color);
        border-color: var(--success-color);
      }
    }
  }
`;

const SubmitButton = styled(motion.button)`
  background: linear-gradient(135deg, var(--primary-color), var(--secondary-color));
  color: white;
  border: none;
  padding: 1rem 2rem;
  border-radius: 12px;
  font-weight: 600;
  font-size: 1rem;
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

const Message = styled(motion.div)`
  padding: 1rem 1.5rem;
  border-radius: 12px;
  margin-top: 1rem;
  font-weight: 500;
  display: flex;
  align-items: center;
  gap: 0.5rem;

  &.success {
    background: rgba(34, 197, 94, 0.1);
    color: var(--success-color);
    border: 1px solid rgba(34, 197, 94, 0.2);
  }

  &.error {
    background: rgba(239, 68, 68, 0.1);
    color: var(--error-color);
    border: 1px solid rgba(239, 68, 68, 0.2);
  }

  &.info {
    background: rgba(59, 130, 246, 0.1);
    color: var(--primary-color);
    border: 1px solid rgba(59, 130, 246, 0.2);
  }

  &.warning {
    background: rgba(245, 158, 11, 0.1);
    color: var(--warning-color);
    border: 1px solid rgba(245, 158, 11, 0.2);
  }
`;

const TaskList = styled.div`
  background: var(--bg-secondary);
  border-radius: 15px;
  padding: 1.5rem;
  margin-top: 2rem;
`;

const TaskItem = styled(motion.div)`
  background: var(--bg-primary);
  border-radius: 12px;
  padding: 1.5rem;
  margin-bottom: 1rem;
  border-left: 4px solid ${props => 
    props.priority === 'high' ? 'var(--error-color)' :
    props.priority === 'medium' ? 'var(--warning-color)' :
    'var(--success-color)'
  };
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.05);
  transition: all 0.3s ease;

  &:hover {
    transform: translateY(-2px);
    box-shadow: 0 5px 20px rgba(0, 0, 0, 0.1);
  }

  .task-header {
    display: flex;
    justify-content: between;
    align-items: flex-start;
    margin-bottom: 1rem;
  }

  .task-title {
    font-weight: 600;
    color: var(--text-primary);
    font-size: 1.1rem;
    margin-bottom: 0.5rem;
  }

  .task-meta {
    display: flex;
    gap: 1rem;
    font-size: 0.85rem;
    color: var(--text-secondary);
    margin-bottom: 1rem;
  }

  .task-actions {
    display: flex;
    gap: 0.5rem;
  }

  .action-btn {
    padding: 0.4rem 0.8rem;
    border: none;
    border-radius: 6px;
    cursor: pointer;
    font-size: 0.8rem;
    font-weight: 500;
    transition: all 0.3s ease;

    &.complete {
      background: var(--success-color);
      color: white;
    }

    &.edit {
      background: var(--primary-color);
      color: white;
    }

    &.delete {
      background: var(--error-color);
      color: white;
    }
  }
`;

function TaskScheduler() {
  const {
    tasks,
    analytics,
    loading: taskLoading,
    error: taskError,
    createTask,
    updateTaskStatus,
    removeTask,
    clearError
  } = useTask();
  
  // Form state
  const [task, setTask] = useState("");
  const [date, setDate] = useState("");
  const [time, setTime] = useState("");
  const [priority, setPriority] = useState("medium");
  const [category, setCategory] = useState("");
  const [duration, setDuration] = useState(60);
  const [notes, setNotes] = useState("");
  
  // NLP state
  const [nlpInput, setNlpInput] = useState("");
  const [useNLP, setUseNLP] = useState(true);
  const [parsingNLP, setParsingNLP] = useState(false);
  
  // App state
  const [message, setMessage] = useState(null);
  const [loading, setLoading] = useState(false);
  const [gapiReady, setGapiReady] = useState(false);
  const [isSignedIn, setIsSignedIn] = useState(false);
  const [tokenClient, setTokenClient] = useState(null);

  // Categories for task organization
  const categories = [
    { value: "", label: "Auto-detect" },
    { value: "work", label: "Work" },
    { value: "personal", label: "Personal" },
    { value: "health", label: "Health & Fitness" },
    { value: "learning", label: "Learning" },
    { value: "shopping", label: "Shopping" },
    { value: "travel", label: "Travel" },
    { value: "entertainment", label: "Entertainment" },
    { value: "other", label: "Other" }
  ];

  useEffect(() => {
    initializeGoogleCalendar();
    // Automatically use the Google access token from login
    const storedToken = localStorage.getItem('google_access_token');
    if (storedToken && window.gapi && window.gapi.client) {
      try {
        window.gapi.client.setToken({ access_token: storedToken });
        setIsSignedIn(true);
        setMessage("✅ Connected to Google Calendar from your login");
      } catch (e) {
        console.warn('Failed to set stored google token', e);
        setIsSignedIn(isGoogleSignedIn());
      }
    } else {
      setIsSignedIn(isGoogleSignedIn());
    }
  }, []);

  // Clear any task errors when component unmounts
  useEffect(() => {
    return () => {
      if (taskError) {
        clearError();
      }
    };
  }, [taskError, clearError]);

  const initializeGoogleCalendar = async () => {
    try {
      const result = await initializeGoogleAPI(API_KEY, [DISCOVERY_DOC]);
      
      if (result.success) {
        // Check if we have a stored token from login
        const storedToken = localStorage.getItem('google_access_token');
        if (storedToken) {
          try {
            window.gapi.client.setToken({ access_token: storedToken });
            setIsSignedIn(true);
            console.log('✅ Using Google Calendar token from login');
          } catch (e) {
            console.warn('Failed to restore token:', e);
          }
        }

        // Initialize token client for manual sign-in (if needed)
        const client = initializeTokenClient(CLIENT_ID, SCOPES, (tokenResponse) => {
          if (tokenResponse && tokenResponse.access_token) {
            window.gapi.client.setToken(tokenResponse);
            localStorage.setItem('google_access_token', tokenResponse.access_token);
            setIsSignedIn(true);
            setMessage("✅ Successfully signed in to Google Calendar!");
          }
        });

        setTokenClient(client);
        setGapiReady(true);
        
        // Only show message if not already connected
        if (!storedToken) {
          setMessage("Google Calendar API ready. Already connected from your login!");
        }
      } else {
        setMessage(`Google API initialization failed: ${result.error}`);
      }
    } catch (err) {
      setMessage("Failed to initialize Google API: " + (err?.message || JSON.stringify(err)));
    }
  };

  const handleGoogleSignIn = () => {
    if (tokenClient) {
      tokenClient.requestAccessToken();
    } else {
      setMessage("Google API not initialized yet.");
    }
  };

  const handleGoogleSignOut = () => {
    const success = signOutGoogle();
    if (success) {
      localStorage.removeItem('google_access_token');
      setIsSignedIn(false);
      setMessage("Signed out from Google Calendar.");
    } else {
      setMessage("Failed to sign out from Google Calendar.");
    }
  };

  const addToGoogleCalendar = async (summary, dateTimeISO, durationMinutes = 60) => {
    const event = {
      summary,
      description: notes,
      start: { dateTime: dateTimeISO, timeZone: Intl.DateTimeFormat().resolvedOptions().timeZone },
      end: {
        dateTime: new Date(new Date(dateTimeISO).getTime() + durationMinutes * 60 * 1000).toISOString(),
        timeZone: Intl.DateTimeFormat().resolvedOptions().timeZone,
      },
    };

    try {
      const response = await window.gapi.client.calendar.events.insert({
        calendarId: "primary",
        resource: event,
      });
      return true;
    } catch (err) {
      console.error("Google Calendar API error:", err);
      return false;
    }
  };

  const handleNLPParse = async () => {
    if (!nlpInput.trim()) {
      setMessage("⚠️ Please enter a task description");
      return;
    }

    setParsingNLP(true);
    setLoading(true);
    
    try {
      const parsed = await parseNaturalLanguageTask(nlpInput);
      
      // Populate form fields with parsed data
      const taskDescription = parsed.task || parsed.description || nlpInput;
      const taskDate = parsed.date;
      const taskTime = parsed.time;
      const taskPriority = parsed.priority ? parsed.priority.toLowerCase() : "medium";
      const taskCategory = parsed.category ? parsed.category.toLowerCase() : "other";
      const taskDuration = parsed.duration || 60;
      const taskNotes = parsed.notes || "";
      
      setTask(taskDescription);
      if (taskDate) setDate(taskDate);
      if (taskTime) setTime(taskTime);
      setPriority(taskPriority);
      setCategory(taskCategory);
      setDuration(taskDuration);
      setNotes(taskNotes);
      
      // Check if we have minimum required fields (task, date, time)
      if (taskDescription && taskDate && taskTime) {
        // Automatically schedule the task
        setMessage("🤖 AI parsed task details. Scheduling...");
        
        const dateTimeISO = new Date(`${taskDate}T${taskTime}:00`).toISOString();

        try {
          // Create task payload
          const taskPayload = {
            task: taskDescription,
            date: dateTimeISO,
            priority: taskPriority,
            category: taskCategory,
            estimated_duration: taskDuration,
            notes: taskNotes,
            created_by: "task_scheduler_nlp",
            language: currentLanguage
          };

          // Try Google Calendar integration first
          let calendarSuccess = false;
          if (gapiReady && isSignedIn) {
            calendarSuccess = await addToGoogleCalendar(taskDescription, dateTimeISO, taskDuration);
          }

          // Create task using Task Context
          const newTask = await createTask(taskPayload);
          
          // Update task with calendar sync status
          if (calendarSuccess) {
            await updateTaskStatus(newTask.id, { synced_to_calendar: true });
          }

          // Show success message
          if (newTask.synced_to_backend && calendarSuccess) {
            setMessage("✅ Task scheduled successfully via AI and synced to Google Calendar!");
          } else if (newTask.synced_to_backend) {
            setMessage("✅ Task scheduled successfully via AI! Sign in to Google to sync with calendar.");
          } else if (calendarSuccess) {
            setMessage("✅ Task added to Google Calendar via AI (backend sync unavailable).");
          } else {
            setMessage("✅ Task scheduled locally via AI. Backend and calendar sync unavailable.");
          }

          // Clear NLP input
          setNlpInput("");
          // Keep the form populated for user to see what was scheduled
          
        } catch (scheduleError) {
          console.error("Task scheduling error:", scheduleError);
          setMessage("❌ AI parsed the task but scheduling failed. Please try again.");
          setUseNLP(false); // Switch to manual form for review
        }
        
      } else {
        // Missing required fields - switch to manual form for review/completion
        setMessage("⚠️ AI parsed partial details. Please complete missing fields and submit.");
        setUseNLP(false); // Switch to form view to complete
      }
      
    } catch (error) {
      console.error("NLP parsing error:", error);
      setMessage("❌ Failed to parse task. Please try manual entry or rephrase your request.");
      setUseNLP(false);
    } finally {
      setParsingNLP(false);
      setLoading(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);

    if (!task || !date || !time) {
      setMessage("Please fill in all required fields.");
      setLoading(false);
      return;
    }

    const dateTimeISO = new Date(`${date}T${time}:00`).toISOString();

    try {
      // Create task payload with enhanced features
      const taskPayload = {
        task: task,
        date: dateTimeISO,
        priority,
        category: category || "other",
        estimated_duration: duration,
        notes,
        created_by: "task_scheduler",
        language: currentLanguage
      };

      // Try Google Calendar integration first
      let calendarSuccess = false;
      if (gapiReady && isSignedIn) {
        calendarSuccess = await addToGoogleCalendar(task, dateTimeISO, duration);
      }

      // Create task using Task Context
      const newTask = await createTask(taskPayload);
      
      // Update task with calendar sync status
      if (calendarSuccess) {
        await updateTaskStatus(newTask.id, { synced_to_calendar: true });
      }

      // Show success message
      if (newTask.synced_to_backend && calendarSuccess) {
        setMessage("✅ Task scheduled successfully and synced to Google Calendar!");
      } else if (newTask.synced_to_backend) {
        setMessage("✅ Task scheduled successfully! Sign in to Google to sync with calendar.");
      } else if (calendarSuccess) {
        setMessage("✅ Task added to Google Calendar (backend sync unavailable).");
      } else {
        setMessage("✅ Task scheduled locally. Backend and calendar sync unavailable.");
      }

      // Clear form
      setTask("");
      setDate("");
      setTime("");
      setPriority("medium");
      setCategory("");
      setDuration(60);
      setNotes("");

    } catch (error) {
      console.error("Task scheduling error:", error);
      setMessage("❌ Error scheduling task. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  const completeTask = async (taskId) => {
    try {
      await updateTaskStatus(taskId, { 
        status: 'completed', 
        completed_at: new Date().toISOString() 
      });
      setMessage("✅ Task marked as completed!");
    } catch (error) {
      setMessage("❌ Failed to update task status.");
    }
  };

  const deleteTask = async (taskId) => {
    try {
      await removeTask(taskId);
      setMessage("🗑️ Task deleted successfully!");
    } catch (error) {
      setMessage("❌ Failed to delete task.");
    }
  };

  return (
    <TaskSchedulerContainer
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5 }}
    >
      <Header>
        <div>
          <h2>
            <FiCalendar />
            AI Task Scheduler
          </h2>
          <p>Intelligent task scheduling with Google Calendar integration</p>
        </div>
      </Header>

      {/* Statistics Dashboard */}
      <StatsGrid>
        <StatCard
          gradient="#667eea 0%, #764ba2 100%"
          whileHover={{ scale: 1.02 }}
          transition={{ type: "spring", stiffness: 300 }}
        >
          <FiTarget className="stat-icon" />
          <div className="stat-value">{analytics.totalTasks}</div>
          <div className="stat-label">Total Tasks</div>
        </StatCard>
        
        <StatCard
          gradient="#f093fb 0%, #f5576c 100%"
          whileHover={{ scale: 1.02 }}
          transition={{ type: "spring", stiffness: 300 }}
        >
          <FiZap className="stat-icon" />
          <div className="stat-value">{analytics.pendingTasks}</div>
          <div className="stat-label">Pending</div>
        </StatCard>
        
        <StatCard
          gradient="#4facfe 0%, #00f2fe 100%"
          whileHover={{ scale: 1.02 }}
          transition={{ type: "spring", stiffness: 300 }}
        >
          <FiCheck className="stat-icon" />
          <div className="stat-value">{analytics.completedTasks}</div>
          <div className="stat-label">Completed</div>
        </StatCard>
        
        <StatCard
          gradient="#fa709a 0%, #fee140 100%"
          whileHover={{ scale: 1.02 }}
          transition={{ type: "spring", stiffness: 300 }}
        >
          <FiTrendingUp className="stat-icon" />
          <div className="stat-value">{analytics.overdueTasks}</div>
          <div className="stat-label">Overdue</div>
        </StatCard>
      </StatsGrid>

      {/* Google Calendar Integration */}
      <GoogleAuthSection>
        {!isSignedIn ? (
          <div>
            <h3 style={{ marginBottom: '1rem', color: 'var(--text-primary)' }}>
              📅 Google Calendar Integration
            </h3>
            <p style={{ marginBottom: '1rem', color: 'var(--text-secondary)' }}>
              You're already logged in! Tasks will sync to your Google Calendar automatically.
            </p>
            <GoogleButton
              onClick={handleGoogleSignIn}
              disabled={!gapiReady}
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
            >
              {gapiReady ? "🔐 Reconnect Google Calendar" : "⏳ Loading Google API..."}
            </GoogleButton>
          </div>
        ) : (
          <SignedInStatus>
            <span className="status-text">
              <FiCheck />
              ✅ Calendar Connected - Tasks will auto-sync
            </span>
            <button 
              onClick={handleGoogleSignOut}
              style={{
                background: 'transparent',
                border: '1px solid var(--border-color)',
                borderRadius: '6px',
                padding: '0.5rem 1rem',
                color: 'var(--text-secondary)',
                cursor: 'pointer'
              }}
            >
              Disconnect
            </button>
          </SignedInStatus>
        )}
      </GoogleAuthSection>

      {/* Task Scheduling Form */}
      <TaskForm
        onSubmit={handleSubmit}
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: 0.2 }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.5rem' }}>
          <h3 style={{ margin: 0, color: 'var(--text-primary)' }}>
            <FiPlus style={{ marginRight: '0.5rem' }} />
            Schedule New Task
          </h3>
          <button
            type="button"
            onClick={() => setUseNLP(!useNLP)}
            style={{
              background: useNLP ? 'var(--primary-color)' : 'var(--bg-primary)',
              color: useNLP ? 'white' : 'var(--text-primary)',
              border: `2px solid ${useNLP ? 'var(--primary-color)' : 'var(--border-color)'}`,
              borderRadius: '8px',
              padding: '0.5rem 1rem',
              cursor: 'pointer',
              fontWeight: '600',
              fontSize: '0.9rem',
              display: 'flex',
              alignItems: 'center',
              gap: '0.5rem',
              transition: 'all 0.3s ease'
            }}
          >
            <FiMessageSquare />
            {useNLP ? 'Using AI Mode' : 'Use AI Mode'}
          </button>
        </div>

        {useNLP ? (
          // NLP Input Mode
          <div>
            <FormGroup>
              <label>
                <FiMessageSquare />
                Describe your task in natural language
              </label>
              <textarea
                placeholder="E.g., 'Schedule a team meeting tomorrow at 3 PM for 2 hours with high priority' or 'Remind me to call John next Monday at 10 AM'"
                value={nlpInput}
                onChange={(e) => setNlpInput(e.target.value)}
                rows="4"
                style={{ fontSize: '0.95rem' }}
              />
            </FormGroup>

            <div style={{ 
              background: 'var(--bg-primary)', 
              borderRadius: '10px', 
              padding: '1rem', 
              marginBottom: '1rem',
              fontSize: '0.85rem',
              color: 'var(--text-secondary)'
            }}>
              <strong style={{ color: 'var(--text-primary)' }}>💡 Examples:</strong>
              <ul style={{ margin: '0.5rem 0', paddingLeft: '1.5rem' }}>
                <li>"Team standup meeting tomorrow at 10 AM"</li>
                <li>"High priority: Submit project report by Friday 5 PM"</li>
                <li>"Workout session next Monday morning for 1 hour"</li>
                <li>"Call dentist next week to schedule appointment"</li>
              </ul>
            </div>
            
            <div style={{ display: 'flex', gap: '1rem', marginBottom: '0.5rem' }}>
              <SubmitButton
                type="button"
                onClick={handleNLPParse}
                disabled={parsingNLP || loading || !nlpInput.trim()}
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                style={{ flex: 1 }}
              >
                {parsingNLP || loading ? "🤖 Processing & Scheduling..." : "🤖 Schedule with AI"}
              </SubmitButton>
              <button
                type="button"
                onClick={() => setUseNLP(false)}
                disabled={parsingNLP || loading}
                style={{
                  background: 'transparent',
                  border: '2px solid var(--border-color)',
                  borderRadius: '12px',
                  padding: '1rem 2rem',
                  color: 'var(--text-primary)',
                  cursor: parsingNLP || loading ? 'not-allowed' : 'pointer',
                  fontWeight: '600',
                  fontSize: '1rem',
                  opacity: parsingNLP || loading ? 0.5 : 1
                }}
              >
                Manual Entry
              </button>
            </div>
            <p style={{ 
              fontSize: '0.8rem', 
              color: 'var(--text-secondary)', 
              textAlign: 'center',
              margin: '0.5rem 0 0 0'
            }}>
              ℹ️ AI will parse and schedule your task automatically. If details are incomplete, you'll review them first.
            </p>
          </div>
        ) : (
          // Manual Form Mode
          <>
            <FormGrid>
          <FormGroup>
            <label>
              <FiEdit3 />
              Task Description *
            </label>
            <textarea
              placeholder="Describe your task in detail..."
              value={task}
              onChange={(e) => setTask(e.target.value)}
              required
            />
          </FormGroup>

          <FormGroup>
            <label>
              <FiCalendar />
              Due Date *
            </label>
            <input
              type="date"
              value={date}
              onChange={(e) => setDate(e.target.value)}
              required
              min={new Date().toISOString().split('T')[0]}
            />
          </FormGroup>

          <FormGroup>
            <label>
              <FiClock />
              Due Time *
            </label>
            <input
              type="time"
              value={time}
              onChange={(e) => setTime(e.target.value)}
              required
            />
          </FormGroup>

          <FormGroup>
            <label>Category</label>
            <select value={category} onChange={(e) => setCategory(e.target.value)}>
              {categories.map(cat => (
                <option key={cat.value} value={cat.value}>{cat.label}</option>
              ))}
            </select>
          </FormGroup>

          <FormGroup>
            <label>Estimated Duration (minutes)</label>
            <input
              type="number"
              value={duration}
              onChange={(e) => setDuration(Number(e.target.value))}
              min="15"
              max="480"
              step="15"
            />
          </FormGroup>

          <FormGroup>
            <label>Priority Level</label>
            <PrioritySelector>
              {['low', 'medium', 'high'].map(p => (
                <button
                  key={p}
                  type="button"
                  className={`${p} ${priority === p ? 'active' : ''}`}
                  onClick={() => setPriority(p)}
                >
                  {p.charAt(0).toUpperCase() + p.slice(1)}
                </button>
              ))}
            </PrioritySelector>
          </FormGroup>
        </FormGrid>

        <FormGroup>
          <label>Additional Notes</label>
          <textarea
            placeholder="Add any additional notes or context..."
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            rows="3"
          />
        </FormGroup>

        <SubmitButton
          type="submit"
          disabled={loading}
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.98 }}
        >
          {loading ? "⏳ Scheduling..." : "📅 Schedule Task"}
        </SubmitButton>
          </>
        )}
      </TaskForm>

      {/* Messages */}
      <AnimatePresence>
        {(message || taskError) && (
          <Message
            className={
              (message?.includes("✅") || (!message && !taskError)) ? "success" :
              (message?.includes("❌") || taskError) ? "error" :
              message?.includes("⚠️") ? "warning" : "info"
            }
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
          >
            {message || taskError}
            {taskError && (
              <button 
                onClick={clearError}
                style={{
                  marginLeft: '1rem',
                  background: 'transparent',
                  border: 'none',
                  color: 'inherit',
                  cursor: 'pointer',
                  fontSize: '1.2rem'
                }}
              >
                ×
              </button>
            )}
          </Message>
        )}
      </AnimatePresence>

      {/* Task List */}
      {tasks.length > 0 && (
        <TaskList>
          <h3 style={{ marginBottom: '1.5rem', color: 'var(--text-primary)' }}>
            📋 Scheduled Tasks ({tasks.length})
          </h3>
          
          {tasks.map(task => (
            <TaskItem
              key={task.id}
              priority={task.priority}
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 20 }}
              layout
            >
              <div className="task-header">
                <div style={{ flex: 1 }}>
                  <div className="task-title">{task.description}</div>
                  <div className="task-meta">
                    <span><FiCalendar /> {new Date(task.due_date).toLocaleDateString()}</span>
                    <span><FiClock /> {new Date(task.due_date).toLocaleTimeString()}</span>
                    <span style={{ 
                      color: task.priority === 'high' ? 'var(--error-color)' : 
                             task.priority === 'medium' ? 'var(--warning-color)' : 'var(--success-color)' 
                    }}>
                      {task.priority.toUpperCase()} PRIORITY
                    </span>
                    <span>{task.category.toUpperCase()}</span>
                  </div>
                  {task.notes && (
                    <p style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', margin: '0.5rem 0' }}>
                      {task.notes}
                    </p>
                  )}
                </div>
              </div>
              
              <div className="task-actions">
                {task.status !== 'completed' && (
                  <button
                    className="action-btn complete"
                    onClick={() => completeTask(task.id)}
                  >
                    <FiCheck /> Complete
                  </button>
                )}
                <button
                  className="action-btn delete"
                  onClick={() => deleteTask(task.id)}
                >
                  <FiTrash2 /> Delete
                </button>
              </div>
            </TaskItem>
          ))}
        </TaskList>
      )}
    </TaskSchedulerContainer>
  );
}

export default TaskScheduler;