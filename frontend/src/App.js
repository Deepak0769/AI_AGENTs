import React from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import Dashboard from './components/Dashboard';
import Login from './components/Login';
import ProtectedRoute from './components/ProtectedRoute';
import { TaskProvider } from './contexts/TaskContext';
import './App.css';

function App() {
  return (
      <TaskProvider>
                <div className="App">
                  <Routes>
                    <Route path="/login" element={<Login />} />
                    <Route 
                      path="/dashboard" 
                      element={
                        <ProtectedRoute>
                          <Dashboard />
                        </ProtectedRoute>
                      } 
                    />
                    <Route path="/" element={<Navigate to="/login" replace />} />
                  </Routes>
                </div>
      </TaskProvider>
  );
}

export default App;