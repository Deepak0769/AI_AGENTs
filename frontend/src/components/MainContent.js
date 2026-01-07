import React from 'react';
import styled from 'styled-components';
import { motion, AnimatePresence } from 'framer-motion';
// import Analytics from './dashboard/Analytics';
import Overview from './dashboard/Overview';
// Services
import EnhancedItinerary from './services/EnhancedItinerary';
import Hotels from './services/Hotels';
import Weather from './services/Weather';
import Mood from './services/Mood';
import AIChatbot from './AIChatbot';
import TaskScheduler from './TaskScheduler';
import Fitness from './services/Fitness';
import FitnessPlanner from './FitnessPlanner';
import TransportPlanner from './TransportPlanner';
import './MainContent.css';

const ContentContainer = styled.div`
  flex: 1;
  padding: 2.5rem 3rem;
  overflow-y: auto;
  background: linear-gradient(135deg, 
    rgba(248, 250, 252, 0.8) 0%,
    rgba(241, 245, 249, 0.8) 50%,
    rgba(248, 250, 252, 0.8) 100%
  );
  position: relative;
  scrollbar-width: thin;
  scrollbar-color: rgba(99, 102, 241, 0.3) transparent;
  
  &::before {
    content: '';
    position: fixed;
    top: 0;
    left: 0;
    right: 0;
    bottom: 0;
    background: 
      radial-gradient(circle at 20% 50%, rgba(99, 102, 241, 0.03) 0%, transparent 50%),
      radial-gradient(circle at 80% 20%, rgba(168, 85, 247, 0.03) 0%, transparent 50%),
      radial-gradient(circle at 40% 80%, rgba(236, 72, 153, 0.03) 0%, transparent 50%);
    pointer-events: none;
    z-index: 0;
  }
  
  &::-webkit-scrollbar {
    width: 8px;
  }
  
  &::-webkit-scrollbar-track {
    background: transparent;
  }
  
  &::-webkit-scrollbar-thumb {
    background: linear-gradient(135deg, rgba(99, 102, 241, 0.3), rgba(168, 85, 247, 0.3));
    border-radius: 4px;
  }
  
  @media (max-width: 1200px) {
    padding: 2rem;
  }
  
  @media (max-width: 768px) {
    padding: 1.5rem;
  }

  @media (prefers-color-scheme: dark) {
    background: linear-gradient(135deg, 
      rgba(15, 23, 42, 0.8) 0%,
      rgba(2, 6, 23, 0.8) 50%,
      rgba(15, 23, 42, 0.8) 100%
    );
  }
`;

const ContentHeader = styled(motion.div)`
  margin-bottom: 3rem;
  position: relative;
  z-index: 1;
  padding: 2rem 0;
  
  &::after {
    content: '';
    position: absolute;
    bottom: 0;
    left: 0;
    right: 0;
    height: 1px;
    background: linear-gradient(90deg, 
      transparent 0%, 
      rgba(99, 102, 241, 0.2) 20%, 
      rgba(168, 85, 247, 0.2) 50%, 
      rgba(236, 72, 153, 0.2) 80%, 
      transparent 100%
    );
  }
`;

const ContentTitle = styled(motion.h1)`
  font-size: 3rem;
  font-weight: 800;
  background: linear-gradient(135deg, 
    #1e293b 0%, 
    #475569 25%,
    #6366f1 50%,
    #8b5cf6 75%,
    #ec4899 100%
  );
  background-size: 300% 300%;
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
  margin: 0 0 1rem 0;
  letter-spacing: -0.02em;
  line-height: 1.1;
  animation: gradientFlow 8s ease infinite;
  
  @keyframes gradientFlow {
    0%, 100% { background-position: 0% 50%; }
    50% { background-position: 100% 50%; }
  }
  
  @media (max-width: 768px) {
    font-size: 2.25rem;
  }
  
  @media (max-width: 480px) {
    font-size: 1.875rem;
  }

  @media (prefers-color-scheme: dark) {
    background: linear-gradient(135deg, 
      #f8fafc 0%, 
      #e2e8f0 25%,
      #a5b4fc 50%,
      #c4b5fd 75%,
      #f9a8d4 100%
    );
    background-size: 300% 300%;
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
  }
`;

const ContentSubtitle = styled(motion.p)`
  font-size: 1.125rem;
  color: var(--text-secondary);
  margin: 0;
  font-weight: 500;
  opacity: 0.8;
  line-height: 1.6;
  max-width: 600px;
  
  @media (max-width: 768px) {
    font-size: 1rem;
  }
`;

const ContentBody = styled(motion.div)`
  background: rgba(255, 255, 255, 0.7);
  backdrop-filter: blur(20px);
  border-radius: 24px;
  box-shadow: 
    0 20px 25px -5px rgba(0, 0, 0, 0.1),
    0 10px 10px -5px rgba(0, 0, 0, 0.04),
    inset 0 1px 0 0 rgba(255, 255, 255, 0.1);
  border: 1px solid rgba(255, 255, 255, 0.2);
  overflow: hidden;
  position: relative;
  z-index: 1;
  transition: all 0.4s cubic-bezier(0.4, 0, 0.2, 1);
  
  &::before {
    content: '';
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    bottom: 0;
    background: linear-gradient(135deg, 
      rgba(99, 102, 241, 0.02) 0%,
      rgba(168, 85, 247, 0.02) 50%,
      rgba(236, 72, 153, 0.02) 100%
    );
    pointer-events: none;
  }
  
  &::after {
    content: '';
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 3px;
    background: linear-gradient(90deg, 
      #667eea 0%, 
      #764ba2 25%,
      #f093fb 50%,
      #f5576c 75%,
      #4facfe 100%
    );
    background-size: 300% 100%;
    animation: shimmer 3s ease-in-out infinite;
  }
  
  @keyframes shimmer {
    0%, 100% { background-position: 0% 0%; }
    50% { background-position: 100% 0%; }
  }
  
  &:hover {
    transform: translateY(-4px);
    box-shadow: 
      0 32px 64px -12px rgba(0, 0, 0, 0.15),
      0 20px 25px -5px rgba(0, 0, 0, 0.1),
      inset 0 1px 0 0 rgba(255, 255, 255, 0.1);
  }

  @media (prefers-color-scheme: dark) {
    background: rgba(15, 23, 42, 0.7);
    border-color: rgba(51, 65, 85, 0.3);
    
    &:hover {
      background: rgba(15, 23, 42, 0.8);
    }
  }
`;

const ContentWrapper = styled.div`
  padding: 2.5rem;
  position: relative;
  z-index: 1;
  min-height: 60vh;
  
  @media (max-width: 1200px) {
    padding: 2rem;
  }
  
  @media (max-width: 768px) {
    padding: 1.5rem;
    min-height: 50vh;
  }
`;

const FloatingElements = styled.div`
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  pointer-events: none;
  z-index: 0;
  overflow: hidden;
  
  &::before,
  &::after {
    content: '';
    position: absolute;
    border-radius: 50%;
    background: linear-gradient(135deg, rgba(99, 102, 241, 0.1), rgba(168, 85, 247, 0.1));
    animation: float 20s infinite ease-in-out;
  }
  
  &::before {
    width: 300px;
    height: 300px;
    top: -150px;
    right: -150px;
    animation-delay: -10s;
  }
  
  &::after {
    width: 200px;
    height: 200px;
    bottom: -100px;
    left: -100px;
    animation-delay: -5s;
  }
  
  @keyframes float {
    0%, 100% { 
      transform: translate(0px, 0px) rotate(0deg); 
    }
    33% { 
      transform: translate(30px, -30px) rotate(120deg); 
    }
    66% { 
      transform: translate(-20px, 20px) rotate(240deg); 
    }
  }
`;

const TabIndicator = styled(motion.div)`
  position: absolute;
  top: -1px;
  left: 0;
  right: 0;
  height: 4px;
  background: linear-gradient(90deg, 
    #667eea 0%, 
    #764ba2 25%,
    #f093fb 50%,
    #f5576c 75%,
    #4facfe 100%
  );
  background-size: 200% 100%;
  animation: flow 3s ease infinite;
  
  @keyframes flow {
    0%, 100% { background-position: 0% 0%; }
    50% { background-position: 100% 0%; }
  }
`;

const MainContent = ({ activeTab, onTabChange }) => {
  const getTabContent = () => {
    switch (activeTab) {
      case 'overview':
        return <Overview onTabChange={onTabChange} />;
      // case 'analytics': return <Analytics />;
      
      // AI Chatbot
      case 'aiChatbot': return <AIChatbot />;

      // Microservices
      case 'itinerary': return <EnhancedItinerary />;
      case 'hotels': return <Hotels />;
      case 'weather': return <Weather />;
      case 'mood': return <Mood />;
      case 'taskScheduler': return <TaskScheduler />;
      case 'fitness': return <FitnessPlanner />;
      case 'transport': return <TransportPlanner />;

      // Embedded chatbot
      default: return <Overview onTabChange={onTabChange} />;
    }
  };

  const getTabTitle = () => {
    switch (activeTab) {
      case 'overview': return 'Overview';
      case 'aiChatbot': return 'AI Assistant';
      case 'itinerary': return 'Itinerary Planner';
      case 'hotels': return 'Hotel Booking';
      case 'weather': return 'Real-time Weather';
      case 'mood': return 'Mood Recommender';
      case 'taskScheduler': return 'Task Scheduler';
      case 'fitness': return 'Health & Fitness';
      case 'transport': return 'Transport Routes';
      default: return 'Overview';
    }
  };

  const getTabSubtitle = () => {
    switch (activeTab) {
      case 'overview': return 'Monitor cross-service signals and launch quick automations';
      case 'aiChatbot': return 'Chat with AI assistant powered by n8n workflow automation';
      case 'itinerary': return 'Plan day-by-day trips with smart suggestions';
      case 'hotels': return 'Search and shortlist hotels that fit your needs';
      case 'weather': return 'Live weather and alerts for your destinations';
      case 'mood': return 'AI-curated places and activities based on your mood';
      case 'taskScheduler': return 'AI-powered task scheduling with Google Calendar integration';
      case 'fitness': return 'Diet-friendly restaurants and jogging routes near you';
      case 'transport': return 'Multi-modal (walk, drive, transit) route suggestions';
      default: return 'Monitor cross-service signals and launch quick automations';
    }
  };

  return (
    <ContentContainer>
      <FloatingElements />
      
      <ContentHeader
        initial={{ opacity: 0, y: -20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6, ease: [0.4, 0, 0.2, 1] }}
      >
        <ContentTitle
          initial={{ opacity: 0, y: -30 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, delay: 0.2, ease: [0.4, 0, 0.2, 1] }}
        >
          {getTabTitle()}
        </ContentTitle>
        <ContentSubtitle
          initial={{ opacity: 0, y: -20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, delay: 0.4, ease: [0.4, 0, 0.2, 1] }}
        >
          {getTabSubtitle()}
        </ContentSubtitle>
      </ContentHeader>

      <ContentBody
        initial={{ opacity: 0, y: 30, scale: 0.95 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ duration: 0.8, delay: 0.3, ease: [0.4, 0, 0.2, 1] }}
      >
        <TabIndicator
          layoutId="activeTab"
          transition={{ duration: 0.3, ease: [0.4, 0, 0.2, 1] }}
        />
        
        <ContentWrapper>
          <AnimatePresence mode="wait">
            <motion.div
              key={activeTab}
              initial={{ opacity: 0, y: 20, scale: 0.98 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: -20, scale: 0.98 }}
              transition={{ 
                duration: 0.4, 
                ease: [0.4, 0, 0.2, 1] 
              }}
            >
              {getTabContent()}
            </motion.div>
          </AnimatePresence>
        </ContentWrapper>
      </ContentBody>
    </ContentContainer>
  );
};

export default MainContent;