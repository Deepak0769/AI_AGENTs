import React from 'react';
import styled from 'styled-components';
import { motion } from 'framer-motion';
import { 
  HiHome, 
  HiChartBar, 
  HiDocumentText,
  HiAnnotation,
  HiHeart,
  HiCalendar,
  HiHeart as HiFitness,
  HiChatAlt2
} from 'react-icons/hi';
import './Sidebar.css';

const SidebarContainer = styled(motion.aside)`
  width: ${props => props.$isOpen ? '280px' : '80px'};
  background: linear-gradient(180deg, 
    rgba(255, 255, 255, 0.95) 0%, 
    rgba(248, 250, 252, 0.95) 100%
  );
  backdrop-filter: blur(20px);
  border-right: 1px solid rgba(226, 232, 240, 0.8);
  box-shadow: 
    0 4px 6px -1px rgba(0, 0, 0, 0.1),
    0 2px 4px -1px rgba(0, 0, 0, 0.06),
    inset 0 1px 0 0 rgba(255, 255, 255, 0.1);
  transition: all 0.4s cubic-bezier(0.4, 0, 0.2, 1);
  overflow: hidden;
  display: flex;
  flex-direction: column;
  z-index: 20;
  position: relative;
  
  &::before {
    content: '';
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    bottom: 0;
    background: linear-gradient(135deg, 
      rgba(99, 102, 241, 0.05) 0%,
      rgba(168, 85, 247, 0.05) 50%,
      rgba(236, 72, 153, 0.05) 100%
    );
    pointer-events: none;
  }
  
  @media (max-width: 768px) {
    position: fixed;
    height: 100vh;
    transform: translateX(${props => props.$isOpen ? '0' : '-100%'});
    width: 280px;
    box-shadow: 
      0 25px 50px -12px rgba(0, 0, 0, 0.25),
      0 10px 10px -5px rgba(0, 0, 0, 0.04);
  }

  @media (prefers-color-scheme: dark) {
    background: linear-gradient(180deg, 
      rgba(15, 23, 42, 0.95) 0%, 
      rgba(2, 6, 23, 0.95) 100%
    );
    border-right-color: rgba(51, 65, 85, 0.6);
  }
`;

const SidebarHeader = styled.div`
  padding: 2rem 1.5rem 1.5rem;
  border-bottom: 1px solid rgba(226, 232, 240, 0.6);
  display: flex;
  align-items: center;
  justify-content: ${props => props.$isOpen ? 'flex-start' : 'center'};
  gap: 1rem;
  position: relative;
  
  &::after {
    content: '';
    position: absolute;
    bottom: 0;
    left: 1.5rem;
    right: 1.5rem;
    height: 1px;
    background: linear-gradient(90deg, 
      transparent 0%, 
      rgba(99, 102, 241, 0.3) 50%, 
      transparent 100%
    );
  }

  @media (prefers-color-scheme: dark) {
    border-bottom-color: rgba(51, 65, 85, 0.4);
  }
`;

const Logo = styled.div`
  width: 48px;
  height: 48px;
  background: linear-gradient(135deg, 
    #667eea 0%, 
    #764ba2 25%,
    #f093fb 50%,
    #f5576c 75%,
    #4facfe 100%
  );
  background-size: 300% 300%;
  animation: gradientShift 6s ease infinite;
  border-radius: 16px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: white;
  font-weight: 700;
  font-size: 1.375rem;
  flex-shrink: 0;
  box-shadow: 
    0 8px 25px -8px rgba(99, 102, 241, 0.4),
    0 0 0 1px rgba(255, 255, 255, 0.05);
  position: relative;
  overflow: hidden;
  
  &::before {
    content: '';
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    bottom: 0;
    background: linear-gradient(45deg, transparent 30%, rgba(255, 255, 255, 0.2) 50%, transparent 70%);
    transform: translateX(-100%);
    transition: transform 0.6s;
  }
  
  &:hover::before {
    transform: translateX(100%);
  }

  @keyframes gradientShift {
    0%, 100% { background-position: 0% 50%; }
    50% { background-position: 100% 50%; }
  }
`;

const LogoText = styled(motion.h2)`
  font-size: 1.375rem;
  font-weight: 700;
  background: linear-gradient(135deg, #667eea, #764ba2);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
  margin: 0;
  white-space: nowrap;
  letter-spacing: -0.025em;

  @media (prefers-color-scheme: dark) {
    background: linear-gradient(135deg, #a5b4fc, #c4b5fd);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
  }
`;

const SidebarNav = styled.nav`
  flex: 1;
  padding: 1.5rem 0;
  overflow-y: auto;
  scrollbar-width: thin;
  scrollbar-color: rgba(99, 102, 241, 0.3) transparent;
  
  &::-webkit-scrollbar {
    width: 4px;
  }
  
  &::-webkit-scrollbar-track {
    background: transparent;
  }
  
  &::-webkit-scrollbar-thumb {
    background: rgba(99, 102, 241, 0.3);
    border-radius: 2px;
  }
`;

const NavSection = styled.div`
  margin-bottom: 2rem;
`;

const NavSectionTitle = styled(motion.h3)`
  font-size: 0.75rem;
  font-weight: 600;
  color: var(--text-muted);
  text-transform: uppercase;
  letter-spacing: 0.1em;
  padding: 0 1.5rem 1rem;
  margin: 0;
  white-space: nowrap;
  opacity: ${props => props.$isOpen ? 0.7 : 0};
  position: relative;
  
  &::after {
    content: '';
    position: absolute;
    bottom: 0.5rem;
    left: 1.5rem;
    width: 20px;
    height: 1px;
    background: linear-gradient(90deg, currentColor, transparent);
    opacity: 0.5;
  }
`;

const NavItem = styled(motion.button)`
  width: 100%;
  background: none;
  border: none;
  padding: 0.875rem 1.5rem;
  margin: 0 0 0.25rem 0;
  display: flex;
  align-items: center;
  gap: 1rem;
  color: ${props => props.$isActive ? '#667eea' : 'var(--text-secondary)'};
  cursor: pointer;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  position: relative;
  border-radius: 0 12px 12px 0;
  
  &::before {
    content: '';
    position: absolute;
    left: 0;
    top: 50%;
    transform: translateY(-50%);
    width: ${props => props.$isActive ? '4px' : '0'};
    height: ${props => props.$isActive ? '32px' : '0'};
    background: linear-gradient(135deg, #667eea, #764ba2);
    border-radius: 0 4px 4px 0;
    transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
    box-shadow: ${props => props.$isActive ? '0 4px 12px rgba(102, 126, 234, 0.4)' : 'none'};
  }
  
  &::after {
    content: '';
    position: absolute;
    left: 0;
    top: 0;
    right: 0;
    bottom: 0;
    background: ${props => props.$isActive 
      ? 'linear-gradient(135deg, rgba(102, 126, 234, 0.1), rgba(118, 75, 162, 0.05))' 
      : 'transparent'};
    border-radius: 0 12px 12px 0;
    transition: all 0.3s ease;
  }
  
  &:hover {
    color: ${props => props.$isActive ? '#667eea' : 'var(--text-primary)'};
    transform: translateX(4px);
    
    &::after {
      background: ${props => props.$isActive 
        ? 'linear-gradient(135deg, rgba(102, 126, 234, 0.15), rgba(118, 75, 162, 0.08))' 
        : 'rgba(102, 126, 234, 0.05)'};
    }
    
    &::before {
      width: ${props => props.$isActive ? '4px' : '2px'};
      height: ${props => props.$isActive ? '32px' : '24px'};
    }
  }
  
  &:active {
    transform: translateX(2px) scale(0.98);
  }
`;

const NavIcon = styled.span`
  font-size: 1.25rem;
  flex-shrink: 0;
  width: 24px;
  text-align: center;
  position: relative;
  z-index: 1;
  transition: all 0.3s ease;
  
  ${NavItem}:hover & {
    transform: scale(1.1);
  }
  
  ${props => props.$isActive && `
    filter: drop-shadow(0 0 8px rgba(102, 126, 234, 0.6));
  `}
`;

const NavText = styled(motion.span)`
  font-weight: 500;
  white-space: nowrap;
  opacity: ${props => props.$isOpen ? 1 : 0};
  position: relative;
  z-index: 1;
  letter-spacing: -0.01em;
`;

const SidebarFooter = styled.div`
  padding: 1.5rem;
  border-top: 1px solid rgba(226, 232, 240, 0.6);
  display: flex;
  align-items: center;
  justify-content: ${props => props.$isOpen ? 'flex-start' : 'center'};
  gap: 1rem;
  position: relative;
  
  &::before {
    content: '';
    position: absolute;
    top: 0;
    left: 1.5rem;
    right: 1.5rem;
    height: 1px;
    background: linear-gradient(90deg, 
      transparent 0%, 
      rgba(99, 102, 241, 0.3) 50%, 
      transparent 100%
    );
  }

  @media (prefers-color-scheme: dark) {
    border-top-color: rgba(51, 65, 85, 0.4);
  }
`;

const UserAvatar = styled.div`
  width: 40px;
  height: 40px;
  background: linear-gradient(135deg, 
    rgba(102, 126, 234, 0.1) 0%, 
    rgba(118, 75, 162, 0.1) 100%
  );
  border: 2px solid rgba(102, 126, 234, 0.2);
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #667eea;
  font-weight: 600;
  font-size: 0.875rem;
  flex-shrink: 0;
  position: relative;
  overflow: hidden;
  transition: all 0.3s ease;
  
  &::before {
    content: '';
    position: absolute;
    top: -2px;
    left: -2px;
    right: -2px;
    bottom: -2px;
    background: linear-gradient(135deg, #667eea, #764ba2);
    border-radius: 12px;
    z-index: -1;
    opacity: 0;
    transition: opacity 0.3s ease;
  }
  
  &:hover::before {
    opacity: 0.1;
  }
`;

const UserInfo = styled(motion.div)`
  opacity: ${props => props.$isOpen ? 1 : 0};
  flex: 1;
`;

const UserName = styled.div`
  font-weight: 600;
  color: var(--text-primary);
  font-size: 0.875rem;
  letter-spacing: -0.01em;
`;

const UserRole = styled.div`
  font-size: 0.75rem;
  color: var(--text-muted);
  margin-top: 0.125rem;
  opacity: 0.8;
`;

const navigationItems = [
  {
    section: 'main',
    items: [
  { id: 'overview', icon: HiChartBar, label: 'Overview' },
      { id: 'aiChatbot', icon: HiChatAlt2, label: 'AI Assistant' },

      // Microservices
      { id: 'itinerary', icon: HiDocumentText, label: 'Itinerary Planner' },
      { id: 'hotels', icon: HiHome, label: 'Hotel Booking' },
      { id: 'weather', icon: HiAnnotation, label: 'Real-time Weather' },
      { id: 'mood', icon: HiHeart, label: 'Mood Recommender' },
      { id: 'taskScheduler', icon: HiCalendar, label: 'Task Scheduler' },
      { id: 'fitness', icon: HiFitness, label: 'Health & Fitness' },
      { id: 'transport', icon: HiDocumentText, label: 'Transport Routes' },
    ]
  }
];

const Sidebar = ({ isOpen, onToggle, activeTab, onTabChange }) => {
  return (
    <SidebarContainer
      $isOpen={isOpen}
      initial={false}
      animate={{ width: isOpen ? 280 : 80 }}
      transition={{ duration: 0.4, ease: [0.4, 0, 0.2, 1] }}
    >
      <SidebarHeader $isOpen={isOpen}>
        <Logo>AI</Logo>
        <LogoText
          initial={false}
          animate={{ opacity: isOpen ? 1 : 0 }}
          transition={{ duration: 0.3, delay: isOpen ? 0.2 : 0 }}
        >
          Dashboard
        </LogoText>
      </SidebarHeader>

      <SidebarNav>
        {navigationItems.map((section) => (
          <NavSection key={section.section}>
            <NavSectionTitle
              $isOpen={isOpen}
              initial={false}
              animate={{ opacity: isOpen ? 0.7 : 0 }}
              transition={{ duration: 0.3, delay: isOpen ? 0.1 : 0 }}
            >
              {section.section === 'main' ? 'Main' : 'Support'}
            </NavSectionTitle>
            
            {section.items.map((item, index) => (
              <NavItem
                key={item.id}
                $isActive={activeTab === item.id}
                onClick={() => onTabChange(item.id)}
                whileHover={{ x: 4 }}
                whileTap={{ scale: 0.98 }}
                initial={{ opacity: 0, x: -20 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ 
                  duration: 0.3, 
                  delay: isOpen ? index * 0.05 : 0,
                  ease: [0.4, 0, 0.2, 1]
                }}
              >
                <NavIcon $isActive={activeTab === item.id}>
                  <item.icon />
                </NavIcon>
                <NavText
                  $isOpen={isOpen}
                  initial={false}
                  animate={{ opacity: isOpen ? 1 : 0 }}
                  transition={{ duration: 0.3, delay: isOpen ? 0.2 : 0 }}
                >
                  {item.label}
                </NavText>
              </NavItem>
            ))}
          </NavSection>
        ))}
      </SidebarNav>

      <SidebarFooter $isOpen={isOpen}>
        <UserAvatar>U</UserAvatar>
        <UserInfo
          $isOpen={isOpen}
          initial={false}
          animate={{ opacity: isOpen ? 1 : 0 }}
          transition={{ duration: 0.3, delay: isOpen ? 0.2 : 0 }}
        >
          <UserName>User Name</UserName>
          <UserRole>Customer</UserRole>
        </UserInfo>
      </SidebarFooter>
    </SidebarContainer>
  );
};

export default Sidebar;