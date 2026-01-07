import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import styled from 'styled-components';
import { motion } from 'framer-motion';
import { 
  HiMenu, 
  HiChatAlt2, 
  HiBell, 
  HiUser,
  HiLogout,
  HiMoon,
  HiSun
} from 'react-icons/hi';
import './Header.css';

const HeaderContainer = styled(motion.header)`
  background: var(--bg-primary);
  backdrop-filter: blur(12px);
  border-bottom: 1px solid var(--border-color);
  padding: 1rem 2rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
  box-shadow: var(--shadow-md);
  z-index: 20;
  position: sticky;
  top: 0;
`;

const LeftSection = styled.div`
  display: flex;
  align-items: center;
  gap: 1.25rem;
`;

const MenuButton = styled(motion.button)`
  background: linear-gradient(135deg, var(--bg-secondary), transparent);
  border: none;
  font-size: 1.6rem;
  color: var(--text-secondary);
  cursor: pointer;
  padding: 0.6rem;
  border-radius: var(--radius-lg);
  transition: all 0.25s ease;

  &:hover {
    background: var(--primary-glow, rgba(0, 132, 255, 0.1));
    color: var(--primary-color);
    transform: rotate(10deg) scale(1.1);
  }
`;

const Title = styled.h1`
  font-size: 1.6rem;
  font-weight: 700;
  color: var(--text-primary);
  margin: 0;
  letter-spacing: -0.5px;
  background: linear-gradient(90deg, var(--primary-color), var(--secondary-color));
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;

  @media (max-width: 768px) {
    font-size: 1.3rem;
  }
`;

const RightSection = styled.div`
  display: flex;
  align-items: center;
  gap: 1.2rem;
`;

const ActionButton = styled(motion.button)`
  background: none;
  border: none;
  font-size: 1.35rem;
  color: var(--text-secondary);
  cursor: pointer;
  padding: 0.6rem;
  border-radius: var(--radius-lg);
  transition: all 0.25s ease;
  position: relative;

  &:hover {
    background: var(--bg-hover, rgba(0,0,0,0.05));
    color: var(--primary-color);
    transform: translateY(-2px) scale(1.1);
    box-shadow: var(--shadow-sm);
  }
`;

const ChatbotToggle = styled(ActionButton)`
  background: ${props => props.isActive ? 'var(--primary-color)' : 'transparent'};
  color: ${props => props.isActive ? 'white' : 'var(--text-secondary)'};
  box-shadow: ${props => props.isActive ? '0px 4px 12px rgba(0, 132, 255, 0.4)' : 'none'};

  &:hover {
    background: ${props => props.isActive ? 'var(--primary-dark)' : 'var(--bg-hover)'};
    color: ${props => props.isActive ? 'white' : 'var(--primary-color)'};
    transform: translateY(-2px) scale(1.1);
  }
`;

const NotificationBadge = styled(motion.span)`
  position: absolute;
  top: -2px;
  right: -2px;
  background: var(--danger-color);
  color: white;
  font-size: 0.7rem;
  padding: 0.2rem 0.45rem;
  border-radius: 50%;
  min-width: 1.3rem;
  text-align: center;
  font-weight: 600;
  box-shadow: 0px 2px 6px rgba(0,0,0,0.2);
`;

const UserMenu = styled(motion.div)`
  position: absolute;
  top: 60px;
  right: 20px;
  background: white;
  border-radius: 12px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.15);
  padding: 12px;
  min-width: 220px;
  z-index: 1000;
`;

const UserInfo = styled.div`
  padding: 12px;
  border-bottom: 1px solid var(--border-color);
  margin-bottom: 8px;
  
  .user-avatar {
    width: 40px;
    height: 40px;
    border-radius: 50%;
    margin-bottom: 8px;
    object-fit: cover;
  }
  
  .user-name {
    font-weight: 600;
    color: #333;
    font-size: 14px;
    margin-bottom: 4px;
  }
  
  .user-email {
    font-size: 12px;
    color: #666;
  }
`;

const MenuItem = styled.button`
  width: 100%;
  padding: 12px 16px;
  background: none;
  border: none;
  text-align: left;
  cursor: pointer;
  border-radius: 8px;
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 14px;
  color: #333;
  transition: background 0.2s ease;

  &:hover {
    background: var(--bg-secondary);
  }

  svg {
    font-size: 18px;
  }
`;

const Header = ({ onSidebarToggle }) => {
  const navigate = useNavigate();
  const [dark, setDark] = useState(false);
  const [showUserMenu, setShowUserMenu] = useState(false);
  const [userName, setUserName] = useState('');
  const [userEmail, setUserEmail] = useState('');
  const [userPicture, setUserPicture] = useState('');

  useEffect(() => {
    const root = document.documentElement;
    if (dark) root.classList.add('dark'); else root.classList.remove('dark');
  }, [dark]);

  useEffect(() => {
    // Load user info from localStorage
    const name = localStorage.getItem('user_name');
    const email = localStorage.getItem('user_email');
    const picture = localStorage.getItem('user_picture');
    
    if (name) setUserName(name);
    if (email) setUserEmail(email);
    if (picture) setUserPicture(picture);
  }, []);

  const handleLogout = () => {
    localStorage.removeItem('auth_token');
    localStorage.removeItem('user_id');
    localStorage.removeItem('user_email');
    localStorage.removeItem('user_name');
    localStorage.removeItem('user_picture');
    localStorage.removeItem('google_access_token');
    navigate('/login');
  };

  return (
    <HeaderContainer
      initial={{ y: -70, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ type: 'spring', stiffness: 120 }}
    >
      <LeftSection>
        <MenuButton
          onClick={onSidebarToggle}
          whileTap={{ scale: 0.9 }}
        >
          <HiMenu />
        </MenuButton>

        <Title>
          Dashboard
        </Title>
      </LeftSection>
      
      <RightSection>
        <ActionButton
          onClick={() => setDark(v => !v)}
          whileTap={{ rotate: 180, scale: 0.9 }}
          aria-label="Toggle theme"
        >
          {dark ? <HiSun /> : <HiMoon />}
        </ActionButton>

        <ActionButton
          whileTap={{ scale: 0.9 }}
        >
          <HiBell />
          <NotificationBadge
            initial={{ scale: 0 }}
            animate={{ scale: 1 }}
            transition={{ type: 'spring', stiffness: 200 }}
          >
            3
          </NotificationBadge>
        </ActionButton>

        <ActionButton 
          whileTap={{ scale: 0.9 }}
          onClick={() => setShowUserMenu(!showUserMenu)}
        >
          {userPicture ? (
            <img 
              src={userPicture} 
              alt="User" 
              style={{ 
                width: '32px', 
                height: '32px', 
                borderRadius: '50%',
                objectFit: 'cover'
              }} 
            />
          ) : (
            <HiUser />
          )}
        </ActionButton>

        {showUserMenu && (
          <UserMenu
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
          >
            {(userName || userEmail) && (
              <UserInfo>
                {userPicture && (
                  <img src={userPicture} alt="User" className="user-avatar" />
                )}
                {userName && <div className="user-name">{userName}</div>}
                {userEmail && <div className="user-email">{userEmail}</div>}
              </UserInfo>
            )}
            <MenuItem onClick={handleLogout}>
              <HiLogout />
              Logout
            </MenuItem>
          </UserMenu>
        )}
      </RightSection>
    </HeaderContainer>
  );
};

export default Header;
