import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import styled from 'styled-components';
import { motion, AnimatePresence } from 'framer-motion';
import { HiHeart, HiLightningBolt, HiClipboardList, HiCheckCircle, HiSparkles, HiChevronDown, HiChevronUp } from 'react-icons/hi';
import { generateFitnessPlan } from '../services/fitnessApi';

const Container = styled.div`
  max-width: 1200px;
  margin: 0 auto;
  padding: 2rem;
`;

const Header = styled.div`
  text-align: center;
  margin-bottom: 3rem;
`;

const Title = styled.h1`
  font-size: 2.5rem;
  color: #1f2937;
  margin-bottom: 1rem;
  font-weight: 800;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 1rem;
`;

const Subtitle = styled.p`
  font-size: 1.15rem;
  color: #6b7280;
  font-weight: 500;
`;

const InputSection = styled.div`
  background: rgba(255, 255, 255, 0.98);
  backdrop-filter: blur(20px);
  border-radius: 20px;
  padding: 2.5rem;
  box-shadow: 0 10px 40px rgba(0, 0, 0, 0.15);
  margin-bottom: 2rem;
  border: 1px solid rgba(255, 255, 255, 0.5);
`;

const Label = styled.label`
  display: block;
  font-size: 1.1rem;
  font-weight: 600;
  color: #374151;
  margin-bottom: 0.75rem;
`;

const TextArea = styled.textarea`
  width: 100%;
  padding: 1rem;
  border: 2px solid #e5e7eb;
  border-radius: 12px;
  font-size: 1.05rem;
  font-family: inherit;
  color: #1f2937;
  resize: vertical;
  min-height: 100px;
  transition: all 0.3s ease;

  &:focus {
    outline: none;
    border-color: #667eea;
    box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.1);
  }

  &::placeholder {
    color: #9ca3af;
  }
`;

const ExampleQueries = styled.div`
  margin-top: 1rem;
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
`;

const ExampleChip = styled.button`
  background: #eff6ff;
  color: #1e40af;
  border: 1px solid #bfdbfe;
  border-radius: 20px;
  padding: 0.5rem 1rem;
  font-size: 0.9rem;
  cursor: pointer;
  transition: all 0.2s ease;

  &:hover {
    background: #dbeafe;
    transform: translateY(-2px);
  }
`;

const GenerateButton = styled(motion.button)`
  width: 100%;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
  border: none;
  border-radius: 12px;
  padding: 1rem 2rem;
  font-size: 1.1rem;
  font-weight: 600;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.75rem;
  margin-top: 1.5rem;
  box-shadow: 0 4px 15px rgba(102, 126, 234, 0.4);

  &:hover {
    transform: translateY(-2px);
    box-shadow: 0 6px 20px rgba(102, 126, 234, 0.5);
  }

  &:disabled {
    opacity: 0.6;
    cursor: not-allowed;
    transform: none;
  }
`;

const ResultsContainer = styled(motion.div)`
  background: rgba(255, 255, 255, 0.98);
  backdrop-filter: blur(20px);
  border-radius: 20px;
  padding: 2.5rem;
  box-shadow: 0 10px 40px rgba(0, 0, 0, 0.15);
  margin-bottom: 2rem;
`;

const SectionTitle = styled.h2`
  font-size: 1.8rem;
  color: #1f2937;
  margin-bottom: 1rem;
  font-weight: 700;
  display: flex;
  align-items: center;
  gap: 0.75rem;
`;

const GoalBadge = styled.span`
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
  padding: 0.5rem 1.5rem;
  border-radius: 25px;
  font-size: 0.9rem;
  font-weight: 600;
  display: inline-block;
  margin-bottom: 1.5rem;
`;

const Summary = styled.p`
  font-size: 1.1rem;
  color: #4b5563;
  line-height: 1.7;
  margin-bottom: 2rem;
  padding: 1.5rem;
  background: #f9fafb;
  border-radius: 12px;
  border-left: 4px solid #667eea;
`;

const WorkoutGrid = styled.div`
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(350px, 1fr));
  gap: 1.5rem;
  margin-top: 1.5rem;
`;

const WorkoutCard = styled(motion.div)`
  background: #ffffff;
  border: 2px solid #e5e7eb;
  border-radius: 12px;
  padding: 1.5rem;
  transition: all 0.3s ease;

  &:hover {
    border-color: #667eea;
    box-shadow: 0 4px 15px rgba(102, 126, 234, 0.2);
    transform: translateY(-4px);
  }
`;

const DayLabel = styled.div`
  font-size: 1rem;
  font-weight: 700;
  color: #667eea;
  margin-bottom: 0.75rem;
  text-transform: uppercase;
  letter-spacing: 0.5px;
`;

const ExerciseText = styled.p`
  font-size: 1rem;
  color: #374151;
  line-height: 1.6;
  margin: 0;
`;

const DietSection = styled.div`
  margin-top: 2rem;
`;

const MealGrid = styled.div`
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 1.5rem;
  margin-top: 1.5rem;
`;

const MealCard = styled.div`
  background: #ffffff;
  border: 2px solid #e5e7eb;
  border-radius: 12px;
  padding: 1.5rem;
`;

const MealType = styled.h3`
  font-size: 1.2rem;
  color: #1f2937;
  margin-bottom: 1rem;
  font-weight: 700;
  text-transform: capitalize;
`;

const MealList = styled.ul`
  list-style: none;
  padding: 0;
  margin: 0;
`;

const MealItem = styled.li`
  padding: 0.5rem 0;
  color: #4b5563;
  display: flex;
  align-items: flex-start;
  gap: 0.5rem;

  &:before {
    content: "•";
    color: #667eea;
    font-weight: bold;
    font-size: 1.2rem;
  }
`;

const MacrosCard = styled.div`
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
  border-radius: 12px;
  padding: 1.5rem;
  margin-top: 1.5rem;
`;

const MacrosGrid = styled.div`
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
  gap: 1rem;
  margin-top: 1rem;
`;

const MacroItem = styled.div`
  text-align: center;
`;

const MacroLabel = styled.div`
  font-size: 0.9rem;
  opacity: 0.9;
  margin-bottom: 0.25rem;
`;

const MacroValue = styled.div`
  font-size: 1.3rem;
  font-weight: 700;
`;

const TipsList = styled.ul`
  list-style: none;
  padding: 0;
  margin: 1.5rem 0;
`;

const TipItem = styled.li`
  padding: 1rem;
  background: #f9fafb;
  border-radius: 8px;
  margin-bottom: 0.75rem;
  color: #374151;
  display: flex;
  align-items: flex-start;
  gap: 0.75rem;
  border-left: 3px solid #10b981;

  svg {
    flex-shrink: 0;
    margin-top: 0.15rem;
  }
`;

const WebhookTextResponse = styled.div`
  background: linear-gradient(135deg, rgba(255, 255, 255, 0.95) 0%, rgba(248, 250, 252, 0.95) 100%);
  border-radius: 20px;
  padding: 2.5rem;
  box-shadow: 
    0 10px 30px rgba(0, 0, 0, 0.08),
    0 4px 10px rgba(0, 0, 0, 0.05);
  border: 1px solid rgba(102, 126, 234, 0.1);
  backdrop-filter: blur(10px);
`;

const ResponseHeader = styled.div`
  display: flex;
  align-items: center;
  gap: 1rem;
  margin-bottom: 2rem;
  padding-bottom: 1.5rem;
  border-bottom: 3px solid;
  border-image: linear-gradient(90deg, #667eea 0%, #764ba2 100%) 1;
`;

const ResponseIcon = styled.div`
  font-size: 2.5rem;
  animation: pulse 2s ease-in-out infinite;
  
  @keyframes pulse {
    0%, 100% { transform: scale(1); }
    50% { transform: scale(1.1); }
  }
`;

const ResponseTitle = styled.h3`
  margin: 0;
  font-size: 1.75rem;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
  font-weight: 800;
  letter-spacing: -0.02em;
`;

const ResponseContent = styled.div`
  line-height: 2;
  color: #2d3748;
  font-size: 1.05rem;
  
  h1, h2, h3, h4 {
    color: #1a202c;
    margin-top: 2rem;
    margin-bottom: 1rem;
    font-weight: 700;
    padding-left: 1rem;
    position: relative;
    
    &::before {
      content: '';
      position: absolute;
      left: 0;
      top: 50%;
      transform: translateY(-50%);
      width: 4px;
      height: 70%;
      background: linear-gradient(180deg, #667eea 0%, #764ba2 100%);
      border-radius: 2px;
    }
  }
  
  ul, ol {
    margin: 1.5rem 0;
    padding-left: 2.5rem;
    
    li {
      margin: 0.75rem 0;
      line-height: 1.8;
    }
  }
  
  strong {
    color: #1a202c;
    font-weight: 700;
    background: linear-gradient(135deg, rgba(102, 126, 234, 0.1) 0%, rgba(118, 75, 162, 0.1) 100%);
    padding: 0.1rem 0.4rem;
    border-radius: 4px;
  }
  
  table {
    width: 100%;
    border-collapse: separate;
    border-spacing: 0;
    margin: 2rem 0;
    background: white;
    border-radius: 12px;
    overflow: hidden;
    box-shadow: 0 8px 20px rgba(0, 0, 0, 0.08);
    
    th {
      background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
      color: white;
      padding: 1.25rem 1.5rem;
      text-align: left;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.05em;
    }
    
    td {
      padding: 1.25rem 1.5rem;
      border-bottom: 1px solid #e2e8f0;
      color: #2d3748;
    }
    
    tr:last-child td {
      border-bottom: none;
    }
    
    tbody tr {
      transition: all 0.2s ease;
      
      &:hover {
        background: linear-gradient(135deg, rgba(102, 126, 234, 0.05) 0%, rgba(118, 75, 162, 0.05) 100%);
        transform: scale(1.01);
      }
    }
  }
  
  code {
    background: linear-gradient(135deg, rgba(102, 126, 234, 0.1) 0%, rgba(118, 75, 162, 0.1) 100%);
    padding: 0.3rem 0.6rem;
    border-radius: 6px;
    font-family: 'Monaco', 'Courier New', monospace;
    font-size: 0.9em;
    color: #667eea;
    border: 1px solid rgba(102, 126, 234, 0.2);
  }
  
  pre {
    background: linear-gradient(135deg, #1a202c 0%, #2d3748 100%);
    padding: 1.5rem;
    border-radius: 12px;
    overflow-x: auto;
    
    code {
      background: none;
      padding: 0;
      color: #a5b4fc;
      border: none;
    }
  }
  
  blockquote {
    border-left: 4px solid #667eea;
    padding: 1rem 1.5rem;
    margin: 1.5rem 0;
    background: linear-gradient(135deg, rgba(102, 126, 234, 0.05) 0%, rgba(118, 75, 162, 0.05) 100%);
    border-radius: 0 8px 8px 0;
    font-style: italic;
  }
`;

const CollapsibleSection = styled.div`
  margin-top: 2rem;
`;

const CollapsibleHeader = styled.button`
  width: 100%;
  background: #f3f4f6;
  border: none;
  border-radius: 12px;
  padding: 1rem 1.5rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
  cursor: pointer;
  transition: all 0.2s ease;

  &:hover {
    background: #e5e7eb;
  }
`;

const CollapsibleTitle = styled.h3`
  font-size: 1.2rem;
  color: #1f2937;
  font-weight: 600;
  margin: 0;
  display: flex;
  align-items: center;
  gap: 0.5rem;
`;

const CollapsibleContent = styled(motion.div)`
  padding: 1.5rem;
  background: #fafafa;
  border-radius: 0 0 12px 12px;
  margin-top: -8px;
`;

const NutritionList = styled.div`
  display: grid;
  gap: 1rem;
`;

const NutritionItem = styled.div`
  padding: 1rem;
  background: white;
  border-radius: 8px;
  border-left: 3px solid #667eea;
`;

const NutritionLabel = styled.div`
  font-weight: 600;
  color: #1f2937;
  margin-bottom: 0.25rem;
`;

const NutritionValue = styled.div`
  color: #6b7280;
  font-size: 0.95rem;
`;

const Loading = styled.div`
  text-align: center;
  padding: 3rem;
  font-size: 1.2rem;
  color: #6b7280;
`;

const Error = styled.div`
  background: #fee2e2;
  border: 2px solid #fecaca;
  color: #991b1b;
  padding: 1.5rem;
  border-radius: 12px;
  margin-top: 1rem;
`;

export default function FitnessPlanner() {
  const [query, setQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [plan, setPlan] = useState(null);
  const [expandedNutrition, setExpandedNutrition] = useState(false);

  const exampleQueries = [
    "Give me a fitness plan for fat loss",
    "I want to build muscle as a beginner",
    "Create a workout plan for strength training",
    "Help me improve my endurance"
  ];

  const handleGenerate = async () => {
    if (!query.trim()) {
      setError('Please enter your fitness goal');
      return;
    }

    setLoading(true);
    setError(null);
    setPlan(null);

    try {
      const result = await generateFitnessPlan(query);
      setPlan(result);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to generate fitness plan. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const handleExampleClick = (example) => {
    setQuery(example);
  };

  return (
    <Container>
      <Header>
        <Title>
          <HiHeart style={{ color: '#667eea' }} />
          AI Fitness Planner
          <HiSparkles style={{ color: '#764ba2' }} />
        </Title>
        <Subtitle>
          Get personalized workout and diet plans powered by AI
        </Subtitle>
      </Header>

      <InputSection>
        <Label>What's your fitness goal?</Label>
        <TextArea
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="e.g., I want to lose weight and get fit as a beginner..."
          disabled={loading}
        />
        
        <ExampleQueries>
          {exampleQueries.map((example, idx) => (
            <ExampleChip
              key={idx}
              onClick={() => handleExampleClick(example)}
              disabled={loading}
            >
              {example}
            </ExampleChip>
          ))}
        </ExampleQueries>

        <GenerateButton
          onClick={handleGenerate}
          disabled={loading}
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.98 }}
        >
          {loading ? (
            <>
              <HiLightningBolt /> Generating Your Plan...
            </>
          ) : (
            <>
              <HiSparkles /> Generate Fitness Plan
            </>
          )}
        </GenerateButton>

        {error && <Error>{error}</Error>}
      </InputSection>

      <AnimatePresence>
        {loading && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
          >
            <Loading>
              <HiLightningBolt style={{ fontSize: '3rem', color: '#667eea', marginBottom: '1rem' }} />
              <div>Creating your personalized fitness plan...</div>
            </Loading>
          </motion.div>
        )}

        {plan && (
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -20 }}
          >
            {/* Display text response from n8n webhook if available */}
            {plan.textResponse ? (
              <WebhookTextResponse>
                <ResponseHeader>
                  <ResponseIcon>💪</ResponseIcon>
                  <ResponseTitle>Your Personalized Fitness Plan</ResponseTitle>
                </ResponseHeader>
                <ResponseContent>
                  <ReactMarkdown>{plan.textResponse}</ReactMarkdown>
                </ResponseContent>
              </WebhookTextResponse>
            ) : (
              <ResultsContainer>
                <GoalBadge>
                  {plan.goal.replace(/_/g, ' ').toUpperCase()} - {plan.level.toUpperCase()}
                </GoalBadge>

                <Summary>{plan.summary}</Summary>

              {/* Workout Plan */}
              <SectionTitle>
                <HiLightningBolt style={{ color: '#667eea' }} />
                Workout Plan
              </SectionTitle>
              <WorkoutGrid>
                {plan.workout_plan.map((workout, idx) => (
                  <WorkoutCard
                    key={idx}
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: idx * 0.05 }}
                    whileHover={{ scale: 1.02 }}
                  >
                    <DayLabel>{workout.day}</DayLabel>
                    <ExerciseText>{workout.exercise}</ExerciseText>
                  </WorkoutCard>
                ))}
              </WorkoutGrid>

              {/* Diet Plan */}
              <DietSection>
                <SectionTitle>
                  <HiClipboardList style={{ color: '#10b981' }} />
                  Diet Plan
                </SectionTitle>
                
                <MealGrid>
                  {Object.entries(plan.diet_plan.meals || {}).map(([mealType, items]) => (
                    items.length > 0 && (
                      <MealCard key={mealType}>
                        <MealType>{mealType}</MealType>
                        <MealList>
                          {items.map((item, idx) => (
                            <MealItem key={idx}>{item}</MealItem>
                          ))}
                        </MealList>
                      </MealCard>
                    )
                  ))}
                </MealGrid>

                {plan.diet_plan.macros && (
                  <MacrosCard>
                    <h3 style={{ margin: '0 0 0.5rem 0', fontSize: '1.3rem' }}>
                      Daily Macros Target
                    </h3>
                    <MacrosGrid>
                      <MacroItem>
                        <MacroLabel>Protein</MacroLabel>
                        <MacroValue>{plan.diet_plan.macros.protein}</MacroValue>
                      </MacroItem>
                      <MacroItem>
                        <MacroLabel>Carbs</MacroLabel>
                        <MacroValue>{plan.diet_plan.macros.carbs}</MacroValue>
                      </MacroItem>
                      <MacroItem>
                        <MacroLabel>Fats</MacroLabel>
                        <MacroValue>{plan.diet_plan.macros.fats}</MacroValue>
                      </MacroItem>
                    </MacrosGrid>
                  </MacrosCard>
                )}
              </DietSection>

              {/* Nutrition Information */}
              {plan.nutrition_info && (
                <CollapsibleSection>
                  <CollapsibleHeader onClick={() => setExpandedNutrition(!expandedNutrition)}>
                    <CollapsibleTitle>
                      <HiCheckCircle style={{ color: '#10b981' }} />
                      Nutrition Guidelines
                    </CollapsibleTitle>
                    {expandedNutrition ? <HiChevronUp /> : <HiChevronDown />}
                  </CollapsibleHeader>
                  <AnimatePresence>
                    {expandedNutrition && (
                      <CollapsibleContent
                        initial={{ height: 0, opacity: 0 }}
                        animate={{ height: 'auto', opacity: 1 }}
                        exit={{ height: 0, opacity: 0 }}
                      >
                        <NutritionList>
                          <NutritionItem>
                            <NutritionLabel>Key Nutrients</NutritionLabel>
                            <NutritionValue>
                              {plan.nutrition_info.key_nutrients?.join(', ')}
                            </NutritionValue>
                          </NutritionItem>
                          <NutritionItem>
                            <NutritionLabel>Hydration</NutritionLabel>
                            <NutritionValue>{plan.nutrition_info.hydration}</NutritionValue>
                          </NutritionItem>
                          {plan.nutrition_info.supplements && (
                            <NutritionItem>
                              <NutritionLabel>Recommended Supplements</NutritionLabel>
                              <NutritionValue>
                                {plan.nutrition_info.supplements.join(', ')}
                              </NutritionValue>
                            </NutritionItem>
                          )}
                          <NutritionItem>
                            <NutritionLabel>Meal Timing</NutritionLabel>
                            <NutritionValue>{plan.nutrition_info.timing}</NutritionValue>
                          </NutritionItem>
                        </NutritionList>
                      </CollapsibleContent>
                    )}
                  </AnimatePresence>
                </CollapsibleSection>
              )}

              {/* Tips */}
              {plan.tips && plan.tips.length > 0 && (
                <>
                  <SectionTitle style={{ marginTop: '2rem' }}>
                    <HiCheckCircle style={{ color: '#10b981' }} />
                    Success Tips
                  </SectionTitle>
                  <TipsList>
                    {plan.tips.map((tip, idx) => (
                      <TipItem key={idx}>{tip}</TipItem>
                    ))}
                  </TipsList>
                </>
              )}

              {/* Timeline */}
              {plan.estimated_timeline && (
                <div style={{ 
                  marginTop: '2rem', 
                  padding: '1.5rem', 
                  background: '#f0fdf4',
                  borderRadius: '12px',
                  borderLeft: '4px solid #10b981'
                }}>
                  <h4 style={{ margin: '0 0 0.5rem 0', color: '#047857', fontSize: '1.1rem' }}>
                    Expected Results
                  </h4>
                  <p style={{ margin: 0, color: '#065f46' }}>{plan.estimated_timeline}</p>
                </div>
              )}

              {/* Warnings */}
              {plan.warnings && plan.warnings.length > 0 && (
                <div style={{
                  marginTop: '2rem',
                  padding: '1.5rem',
                  background: '#fef3c7',
                  borderRadius: '12px',
                  borderLeft: '4px solid #f59e0b'
                }}>
                  <h4 style={{ margin: '0 0 0.75rem 0', color: '#92400e', fontSize: '1.1rem' }}>
                    Important Notes
                  </h4>
                  <ul style={{ margin: 0, paddingLeft: '1.5rem', color: '#78350f' }}>
                    {plan.warnings.map((warning, idx) => (
                      <li key={idx} style={{ marginBottom: '0.5rem' }}>{warning}</li>
                    ))}
                  </ul>
                </div>
              )}
            </ResultsContainer>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </Container>
  );
}
