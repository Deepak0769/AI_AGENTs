import React, { useState, useEffect, useRef } from 'react';
import styled from 'styled-components';
import { motion, AnimatePresence } from 'framer-motion';
import ReactMarkdown from 'react-markdown';
import { HiPaperAirplane, HiTrash, HiSparkles } from 'react-icons/hi';

const ChatContainer = styled.div`
  display: flex;
  flex-direction: column;
  height: calc(100vh - 250px);
  max-width: 1200px;
  margin: 0 auto;
  position: relative;
`;

const ChatHeader = styled.div`
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 1.5rem;
  background: linear-gradient(135deg, 
    rgba(99, 102, 241, 0.1) 0%,
    rgba(168, 85, 247, 0.1) 100%
  );
  border-radius: 20px 20px 0 0;
  border: 1px solid rgba(99, 102, 241, 0.2);
  border-bottom: none;
  backdrop-filter: blur(10px);
`;

const ChatTitle = styled.div`
  display: flex;
  align-items: center;
  gap: 0.75rem;
  
  h2 {
    margin: 0;
    font-size: 1.5rem;
    font-weight: 700;
    background: linear-gradient(135deg, #6366f1 0%, #a855f7 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
  }
  
  svg {
    font-size: 1.75rem;
    color: #6366f1;
    animation: sparkle 2s ease-in-out infinite;
  }
  
  @keyframes sparkle {
    0%, 100% { transform: scale(1) rotate(0deg); opacity: 1; }
    50% { transform: scale(1.1) rotate(180deg); opacity: 0.8; }
  }
`;

const ClearButton = styled(motion.button)`
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.75rem 1.25rem;
  background: rgba(239, 68, 68, 0.1);
  color: #ef4444;
  border: 1px solid rgba(239, 68, 68, 0.3);
  border-radius: 12px;
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.3s ease;
  
  &:hover {
    background: rgba(239, 68, 68, 0.2);
    transform: translateY(-2px);
    box-shadow: 0 4px 12px rgba(239, 68, 68, 0.2);
  }
  
  svg {
    font-size: 1rem;
  }
`;

const MessagesContainer = styled.div`
  flex: 1;
  overflow-y: auto;
  padding: 2rem;
  background: rgba(248, 250, 252, 0.5);
  border-left: 1px solid rgba(99, 102, 241, 0.2);
  border-right: 1px solid rgba(99, 102, 241, 0.2);
  
  &::-webkit-scrollbar {
    width: 8px;
  }
  
  &::-webkit-scrollbar-track {
    background: rgba(241, 245, 249, 0.5);
  }
  
  &::-webkit-scrollbar-thumb {
    background: rgba(99, 102, 241, 0.3);
    border-radius: 4px;
    
    &:hover {
      background: rgba(99, 102, 241, 0.5);
    }
  }
`;

const MessageBubble = styled(motion.div)`
  display: flex;
  margin-bottom: 1.5rem;
  justify-content: ${props => props.$isUser ? 'flex-end' : 'flex-start'};
`;

const MessageContent = styled.div`
  max-width: 70%;
  padding: 1rem 1.5rem;
  border-radius: ${props => props.$isUser 
    ? '20px 20px 4px 20px' 
    : '20px 20px 20px 4px'};
  background: ${props => props.$isUser 
    ? 'linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%)'
    : 'rgba(255, 255, 255, 0.9)'};
  color: ${props => props.$isUser ? '#ffffff' : '#1e293b'};
  border: 1px solid ${props => props.$isUser 
    ? 'rgba(99, 102, 241, 0.3)' 
    : 'rgba(226, 232, 240, 0.8)'};
  box-shadow: ${props => props.$isUser 
    ? '0 4px 12px rgba(99, 102, 241, 0.3)'
    : '0 4px 12px rgba(0, 0, 0, 0.05)'};
  backdrop-filter: blur(10px);
  word-wrap: break-word;
  
  strong {
    display: block;
    margin-bottom: 0.5rem;
    font-size: 0.75rem;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    opacity: 0.9;
  }
  
  p {
    margin: 0;
    line-height: 1.6;
  }
  
  /* Markdown styling */
  h1, h2, h3, h4, h5, h6 {
    margin: 0.5rem 0;
    color: ${props => props.$isUser ? '#ffffff' : '#1e293b'};
  }
  
  ul, ol {
    margin: 0.5rem 0;
    padding-left: 1.5rem;
  }
  
  code {
    background: ${props => props.$isUser 
      ? 'rgba(255, 255, 255, 0.2)' 
      : 'rgba(99, 102, 241, 0.1)'};
    padding: 0.2rem 0.4rem;
    border-radius: 4px;
    font-size: 0.9em;
    font-family: 'Consolas', 'Monaco', monospace;
  }
  
  pre {
    background: ${props => props.$isUser 
      ? 'rgba(255, 255, 255, 0.2)' 
      : 'rgba(99, 102, 241, 0.1)'};
    padding: 1rem;
    border-radius: 8px;
    overflow-x: auto;
    margin: 0.5rem 0;
    
    code {
      background: none;
      padding: 0;
    }
  }
`;

const InputContainer = styled.div`
  display: flex;
  gap: 1rem;
  padding: 1.5rem;
  background: linear-gradient(135deg, 
    rgba(248, 250, 252, 0.95) 0%,
    rgba(241, 245, 249, 0.95) 100%
  );
  border-radius: 0 0 20px 20px;
  border: 1px solid rgba(99, 102, 241, 0.2);
  border-top: none;
  backdrop-filter: blur(10px);
`;

const Input = styled.textarea`
  flex: 1;
  padding: 1rem 1.5rem;
  background: rgba(255, 255, 255, 0.9);
  border: 2px solid rgba(99, 102, 241, 0.2);
  border-radius: 16px;
  font-size: 1rem;
  color: #1e293b;
  resize: none;
  font-family: inherit;
  transition: all 0.3s ease;
  min-height: 60px;
  max-height: 150px;
  
  &:focus {
    outline: none;
    border-color: #6366f1;
    box-shadow: 0 0 0 3px rgba(99, 102, 241, 0.1);
  }
  
  &::placeholder {
    color: #94a3b8;
  }
`;

const SendButton = styled(motion.button)`
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 1rem 1.5rem;
  background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%);
  color: white;
  border: none;
  border-radius: 16px;
  font-size: 1rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.3s ease;
  min-width: 120px;
  
  &:hover:not(:disabled) {
    transform: translateY(-2px);
    box-shadow: 0 8px 20px rgba(99, 102, 241, 0.4);
  }
  
  &:active:not(:disabled) {
    transform: translateY(0);
  }
  
  &:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }
  
  svg {
    margin-left: 0.5rem;
    font-size: 1.25rem;
  }
`;

const TypingIndicator = styled(motion.div)`
  display: flex;
  gap: 0.5rem;
  padding: 1rem 1.5rem;
  
  span {
    width: 8px;
    height: 8px;
    background: #6366f1;
    border-radius: 50%;
    animation: bounce 1.4s infinite ease-in-out;
    
    &:nth-child(1) { animation-delay: -0.32s; }
    &:nth-child(2) { animation-delay: -0.16s; }
  }
  
  @keyframes bounce {
    0%, 80%, 100% { transform: scale(0); }
    40% { transform: scale(1); }
  }
`;

const ErrorMessage = styled(motion.div)`
  padding: 1rem 1.5rem;
  background: rgba(239, 68, 68, 0.1);
  border: 1px solid rgba(239, 68, 68, 0.3);
  border-radius: 12px;
  color: #ef4444;
  margin-bottom: 1rem;
  font-size: 0.875rem;
`;

const AIChatbot = () => {
  const [messages, setMessages] = useState([
    { text: '👋 Hello! I\'m your AI assistant. How can I help you today?', sender: 'bot' }
  ]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const messagesEndRef = useRef(null);

  // Load messages from localStorage on mount
  useEffect(() => {
    try {
      const savedMessages = localStorage.getItem('aiChatMessages');
      if (savedMessages) {
        const parsedMessages = JSON.parse(savedMessages);
        if (Array.isArray(parsedMessages) && parsedMessages.length > 0) {
          setMessages(parsedMessages);
        }
      }
    } catch (error) {
      console.error('Error loading chat messages from localStorage:', error);
    }
  }, []);

  // Save messages to localStorage whenever they change
  useEffect(() => {
    try {
      localStorage.setItem('aiChatMessages', JSON.stringify(messages));
    } catch (error) {
      console.error('Error saving chat messages to localStorage:', error);
    }
  }, [messages]);

  // Auto-scroll to bottom when new messages arrive
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const clearChat = () => {
    const initialMessage = { text: '👋 Hello! I\'m your AI assistant. How can I help you today?', sender: 'bot' };
    setMessages([initialMessage]);
    localStorage.removeItem('aiChatMessages');
  };

  const handleSend = async () => {
    if (!input.trim() || isLoading) return;

    const userMessage = { text: input, sender: 'user' };
    setMessages(prev => [...prev, userMessage]);
    setInput('');
    setIsLoading(true);

    try {
      const query = encodeURIComponent(input);
      const response = await fetch(`http://localhost:5678/webhook/trigger?query=${query}`, {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
        },
      });

      if (response.ok) {
        const data = await response.json();
        let botText = data.output || data.message || 'No response from bot.';
        
        // Handle potential JSON wrapper in response
        if (typeof botText === 'string') {
          // Check if the response is wrapped in markdown code block with JSON
          if (botText.startsWith('```json\n') && botText.endsWith('\n```')) {
            const jsonContent = botText.slice(8, -4);
            try {
              const parsed = JSON.parse(jsonContent);
              botText = parsed.output || parsed.message || botText;
            } catch (parseError) {
              console.warn('Failed to parse wrapped JSON response:', parseError);
            }
          }
        }
        
        const botResponse = { text: botText, sender: 'bot' };
        setMessages(prev => [...prev, botResponse]);
      } else {
        const errorResponse = { 
          text: `❌ Error: ${response.status} ${response.statusText}. Please check if the n8n webhook is running.`, 
          sender: 'bot' 
        };
        setMessages(prev => [...prev, errorResponse]);
      }
    } catch (error) {
      console.error('Chat error:', error);
      const errorResponse = { 
        text: `❌ Connection Error: ${error.message}. Please ensure the n8n webhook is running at http://localhost:5678/webhook/trigger`, 
        sender: 'bot' 
      };
      setMessages(prev => [...prev, errorResponse]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <ChatContainer>
      <ChatHeader>
        <ChatTitle>
          <HiSparkles />
          <h2>AI Assistant</h2>
        </ChatTitle>
        <ClearButton
          onClick={clearChat}
          whileHover={{ scale: 1.05 }}
          whileTap={{ scale: 0.95 }}
        >
          <HiTrash />
          Clear Chat
        </ClearButton>
      </ChatHeader>

      <MessagesContainer>
        <AnimatePresence>
          {messages.map((msg, idx) => (
            <MessageBubble
              key={`${msg.sender}-${idx}`}
              $isUser={msg.sender === 'user'}
              initial={{ opacity: 0, y: 20, scale: 0.95 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, scale: 0.95 }}
              transition={{ duration: 0.3, ease: [0.4, 0, 0.2, 1] }}
            >
              <MessageContent $isUser={msg.sender === 'user'}>
                <strong>{msg.sender === 'user' ? 'You' : 'AI Assistant'}</strong>
                {msg.sender === 'bot' ? (
                  <ReactMarkdown>{msg.text}</ReactMarkdown>
                ) : (
                  <p>{msg.text}</p>
                )}
              </MessageContent>
            </MessageBubble>
          ))}
        </AnimatePresence>
        
        {isLoading && (
          <MessageBubble $isUser={false}>
            <MessageContent $isUser={false}>
              <strong>AI Assistant</strong>
              <TypingIndicator
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
              >
                <span></span>
                <span></span>
                <span></span>
              </TypingIndicator>
            </MessageContent>
          </MessageBubble>
        )}
        
        <div ref={messagesEndRef} />
      </MessagesContainer>

      <InputContainer>
        <Input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyPress={handleKeyPress}
          placeholder="Type your message here... (Press Enter to send)"
          disabled={isLoading}
        />
        <SendButton
          onClick={handleSend}
          disabled={!input.trim() || isLoading}
          whileHover={{ scale: 1.05 }}
          whileTap={{ scale: 0.95 }}
        >
          {isLoading ? 'Sending...' : 'Send'}
          <HiPaperAirplane />
        </SendButton>
      </InputContainer>
    </ChatContainer>
  );
};

export default AIChatbot;
