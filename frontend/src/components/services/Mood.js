import React from 'react';
import MoodAnalyzer from '../MoodAnalyzer';

/**
 * Mood Service Component - Wrapper for MoodAnalyzer
 * Integrates the new multimodal mood detection system into the dashboard
 */
const Mood = () => {
  return (
    <div className="mood-service-wrapper">
      <MoodAnalyzer />
    </div>
  );
};

export default Mood;
