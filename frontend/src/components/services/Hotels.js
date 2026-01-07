import React from 'react';
import styled from 'styled-components';
import { motion } from 'framer-motion';
import ReactMarkdown from 'react-markdown';
import { HiHome } from 'react-icons/hi';

const Container = styled(motion.div)`
  max-width: 900px;
  margin: 0 auto;
  padding: 2rem;
`;

const Header = styled.div`
  text-align: center;
  margin-bottom: 2rem;
`;

const Title = styled.h1`
  font-size: 2rem;
  color: var(--text-primary);
  margin-bottom: 0.5rem;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
`;

const Subtitle = styled.p`
  color: var(--text-secondary);
  font-size: 1rem;
`;

const Card = styled(motion.div)`
  background: white;
  border-radius: 16px;
  padding: 2rem;
  box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
  margin-bottom: 2rem;
`;

const SearchSection = styled.div`
  margin-bottom: 2rem;
`;

const Label = styled.label`
  display: block;
  margin-bottom: 0.5rem;
  font-weight: 600;
  color: var(--text-primary);
`;

const Input = styled.input`
  width: 100%;
  padding: 0.75rem;
  border: 2px solid #e5e7eb;
  border-radius: 8px;
  font-size: 1rem;
  transition: border-color 0.3s;
  
  &:focus {
    outline: none;
    border-color: var(--primary-color);
  }
`;

const SearchButton = styled.button`
  width: 100%;
  margin-top: 1rem;
  padding: 0.75rem 1.5rem;
  background: var(--primary-color);
  color: white;
  border: none;
  border-radius: 8px;
  font-size: 1rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.3s;
  
  &:hover {
    background: var(--primary-dark);
  }
  
  &:disabled {
    background: #9ca3af;
    cursor: not-allowed;
  }
`;

const ResponseContainer = styled.div`
  margin-top: 2rem;
  padding: 1.5rem;
  background: #f9fafb;
  border-radius: 12px;
  border: 1px solid #e5e7eb;
  
  h1, h2, h3, h4, h5, h6 {
    color: var(--text-primary);
    margin: 1.5rem 0 1rem 0;
    font-weight: 600;
  }
  
  h1 { font-size: 2rem; }
  h2 { font-size: 1.5rem; }
  h3 { font-size: 1.25rem; }
  
  p {
    color: var(--text-secondary);
    line-height: 1.6;
    margin: 0.75rem 0;
  }
  
  a {
    color: var(--primary-color);
    text-decoration: none;
    font-weight: 500;
    
    &:hover {
      text-decoration: underline;
    }
  }
  
  ul, ol {
    margin: 1rem 0;
    padding-left: 1.5rem;
  }
  
  li {
    margin: 0.5rem 0;
    line-height: 1.6;
    color: var(--text-secondary);
  }
  
  strong {
    color: var(--text-primary);
    font-weight: 600;
  }
  
  code {
    background: rgba(37, 99, 235, 0.1);
    padding: 2px 6px;
    border-radius: 4px;
    font-family: 'Courier New', monospace;
    font-size: 0.9em;
  }
  
  pre {
    background: #1e293b;
    color: #e2e8f0;
    padding: 1rem;
    border-radius: 8px;
    overflow-x: auto;
    margin: 1rem 0;
  }
  
  pre code {
    background: transparent;
    color: inherit;
    padding: 0;
  }
  
  blockquote {
    border-left: 4px solid var(--primary-color);
    padding-left: 1rem;
    margin: 1rem 0;
    color: var(--text-secondary);
    font-style: italic;
  }
`;

const ErrorMessage = styled.div`
  padding: 1rem;
  background: #fee;
  color: #c00;
  border-radius: 8px;
  margin-top: 1rem;
`;

const LoadingSpinner = styled.div`
  text-align: center;
  padding: 2rem;
  color: var(--text-secondary);
  font-size: 1.1rem;
`;

export default function Hotels() {
  const [queryText, setQueryText] = React.useState("");
  const [textResponse, setTextResponse] = React.useState("");
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState("");

  const searchWithWebhook = async () => {
    if (!queryText.trim()) {
      setError("Please enter a search query");
      return;
    }
    
    setLoading(true);
    setError("");
    setTextResponse("");
    
    try {
      const webhookUrl = 'http://localhost:5678/webhook/trigger';
      const response = await fetch(`${webhookUrl}?query=${encodeURIComponent(queryText)}`);
      
      if (!response.ok) {
        throw new Error('Webhook request failed');
      }
      
      const contentType = response.headers.get('content-type');
      let data;
      
      if (contentType && contentType.includes('application/json')) {
        const jsonData = await response.json();
        console.log('JSON Response from webhook:', jsonData);
        data = jsonData.output || jsonData.text || jsonData.message || JSON.stringify(jsonData);
      } else {
        data = await response.text();
        console.log('Text Response from webhook:', data);
      }
      
      setTextResponse(data);
    } catch (err) {
      console.error('Webhook error:', err);
      setError(err.message || 'Failed to fetch hotels');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Container
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.5 }}
    >
      <Header>
        <Title>
          <HiHome size={32} />
          Hotel Search
        </Title>
        <Subtitle>Find the perfect hotel for your stay</Subtitle>
      </Header>

      <Card>
        <SearchSection>
          <Label>What are you looking for?</Label>
          <Input
            type="text"
            value={queryText}
            onChange={(e) => setQueryText(e.target.value)}
            onKeyPress={(e) => e.key === 'Enter' && searchWithWebhook()}
            placeholder="e.g., hotels near Richmond Circle Bangalore"
          />
          <SearchButton onClick={searchWithWebhook} disabled={loading}>
            {loading ? 'Searching...' : 'Search Hotels'}
          </SearchButton>
        </SearchSection>

        {loading && (
          <LoadingSpinner>
            🔍 Searching for hotels...
          </LoadingSpinner>
        )}

        {error && (
          <ErrorMessage>{error}</ErrorMessage>
        )}

        {textResponse && (
          <ResponseContainer>
            <ReactMarkdown>{textResponse}</ReactMarkdown>
          </ResponseContainer>
        )}
      </Card>
    </Container>
  );
}
