import React from 'react';
import styled from 'styled-components';
import { motion } from 'framer-motion';
import { HiHome, HiChatAlt2, HiEmojiHappy } from 'react-icons/hi';

const Container = styled.div`
  position: fixed;
  left: 0;
  right: 0;
  bottom: 16px;
  display: none;
  justify-content: center;
  z-index: 50;

  @media (max-width: 768px) {
    display: flex;
  }
`;

const Bar = styled.div`
  width: min(92%, 420px);
  height: 68px;
  background: var(--glass);
  backdrop-filter: saturate(180%) blur(14px);
  -webkit-backdrop-filter: saturate(180%) blur(14px);
  border: 1px solid var(--glass-border);
  border-radius: 22px;
  box-shadow: var(--shadow-lg);
  display: flex;
  align-items: center;
  justify-content: space-around;
  position: relative;
  overflow: hidden;
`;

const ActiveBubble = styled(motion.div)`
  position: absolute;
  bottom: 6px;
  width: 58px;
  height: 58px;
  border-radius: 50%;
  background: linear-gradient(135deg, #ffdeab, #ffd38a);
  box-shadow: 0 12px 20px rgba(0, 0, 0, 0.18);
`;

const Wave = styled(motion.div)`
  position: absolute;
  bottom: 0;
  left: 0;
  right: 0;
  height: 30px;
  border-top-left-radius: 24px;
  border-top-right-radius: 24px;
  background: var(--bg-primary);
`;

const Item = styled.button`
  width: 64px;
  height: 64px;
  border: none;
  background: none;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 1.25rem;
  color: ${({ $active }) =>
    $active ? 'var(--primary-color)' : 'var(--text-secondary)'};
  cursor: pointer;
  transition: color 0.25s ease;

  &:hover {
    color: var(--primary-color);
  }
`;

const iconOrder = ['overview', 'aiChatbot', 'mood'];
const xPositions = [28, 138, 248];

export default function BottomNav({ activeTab, onTabChange }) {
  const index = Math.max(0, iconOrder.indexOf(activeTab));

  return (
    <Container>
      <Bar>
        <Wave />
        <ActiveBubble
          layout
          transition={{ type: 'spring', stiffness: 350, damping: 28 }}
          style={{ x: xPositions[index] ?? 24 }}
        />
        <Item
          $active={activeTab === 'overview'}
          onClick={() => onTabChange('overview')}
          aria-label="Home"
        >
          <HiHome />
        </Item>
        <Item
          $active={activeTab === 'aiChatbot'}
          onClick={() => onTabChange('aiChatbot')}
          aria-label="AI Chatbot"
        >
          <HiChatAlt2 />
        </Item>
        <Item
          $active={activeTab === 'mood'}
          onClick={() => onTabChange('mood')}
          aria-label="Mood"
        >
          <HiEmojiHappy />
        </Item>
      </Bar>
    </Container>
  );
}
