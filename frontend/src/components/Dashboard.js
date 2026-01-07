import React, { useState } from 'react';
import styled from 'styled-components';
import Sidebar from './Sidebar';
import Header from './Header';
import MainContent from './MainContent';
import BottomNav from './BottomNav';
import './Dashboard.css';

const DashboardContainer = styled.div`
  display: flex;
  min-height: 100vh;
  background: var(--bg-secondary);
`;

const MainArea = styled.div`
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
`;

const ContentArea = styled.div`
  flex: 1;
  display: flex;
  overflow: hidden;
`;

const Dashboard = () => {
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [activeTab, setActiveTab] = useState('overview');

  const toggleSidebar = () => {
    setSidebarOpen(!sidebarOpen);
  };

  const fallbackTabs = {
    support: 'overview',
    settings: 'overview'
  };

  const handleTabChange = (tab) => {
    const normalized = fallbackTabs[tab] || tab;
    setActiveTab(normalized);
  };

  return (
    <DashboardContainer>
      <Sidebar 
        isOpen={sidebarOpen} 
        onToggle={toggleSidebar}
        activeTab={activeTab}
        onTabChange={handleTabChange}
      />
      
      <MainArea>
        <Header 
          onSidebarToggle={toggleSidebar}
        />
        
        <ContentArea>
          <MainContent activeTab={activeTab} onTabChange={handleTabChange} />
        </ContentArea>
        <BottomNav activeTab={activeTab} onTabChange={handleTabChange} />
      </MainArea>
    </DashboardContainer>
  );
};

export default Dashboard;
