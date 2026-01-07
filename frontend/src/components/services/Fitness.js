import React from 'react';
import styled from 'styled-components';
import { motion, AnimatePresence } from 'framer-motion';
import { HiHeart, HiShare, HiClipboardCopy, HiMap, HiLightningBolt, HiChevronDown, HiClipboardList, HiCheckCircle } from 'react-icons/hi';
import { getDietRestaurants, getJoggingRoutes, getDietPlan } from '../../services/fitnessApi';

const Wrapper = styled.div`
  padding: 2rem;
`;

const Card = styled(motion.div)`
  background: var(--glass);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-xl);
  padding: 2rem;
  color: var(--text-primary);
  box-shadow: var(--shadow-lg);
`;

const Title = styled.h2`
  margin: 0 0 1rem 0;
  color: var(--text-primary);
  font-weight: 700;
`;

const Row = styled.div`
  display: flex;
  gap: 0.6rem;
  margin: 1rem 0;
  flex-wrap: wrap;
`;

const Input = styled.input`
  flex: 1;
  min-width: 180px;
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-lg);
  padding: 0.6rem 0.8rem;
  background: rgba(255, 255, 255, 0.7);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  
  &:focus {
    outline: none;
    border-color: var(--primary-color);
    box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.1);
    background: rgba(255, 255, 255, 0.9);
  }
  
  @media (prefers-color-scheme: dark) {
    background: rgba(255, 255, 255, 0.1);
    color: white;
    
    &:focus {
      background: rgba(255, 255, 255, 0.15);
    }
  }
`;

const Button = styled.button`
  background: var(--primary-color);
  color: #fff;
  border: 1px solid var(--primary-color);
  border-radius: var(--radius-lg);
  padding: 0.6rem 1rem;
  cursor: pointer;
  transition: all 0.25s ease;
  font-weight: 500;
  
  &:hover {
    background: var(--primary-dark);
    border-color: var(--primary-dark);
    opacity: 0.9;
    transform: translateY(-2px);
    box-shadow: 0 4px 12px rgba(37, 99, 235, 0.25);
  }
  
  &:active {
    transform: translateY(0);
  }
`;

const Grid = styled.div`
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: 18px;
  margin-top: 1rem;
`;

const Item = styled(motion.div)`
  background: rgba(255, 255, 255, 0.7);
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-lg);
  padding: 16px;
  box-shadow: var(--shadow-md);
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  
  @media (prefers-color-scheme: dark) {
    background: rgba(255, 255, 255, 0.1);
  }
`;

const Actions = styled.div`
  display: flex;
  gap: 8px;
  margin-top: 10px;
  flex-wrap: wrap;
`;

const Action = styled.button`
  background: rgba(255, 255, 255, 0.7);
  color: var(--text-primary);
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-md);
  padding: 6px 10px;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
  transition: all 0.2s ease;
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  
  &:hover {
    background: var(--primary-color);
    color: white;
    border-color: var(--primary-color);
    transform: scale(1.05);
  }
  
  @media (prefers-color-scheme: dark) {
    background: rgba(255, 255, 255, 0.1);
    color: white;
  }
`;

const Select = styled.select`
  flex: 1;
  min-width: 180px;
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-lg);
  padding: 0.6rem 0.8rem;
  background: rgba(255, 255, 255, 0.7);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  
  &:focus {
    outline: none;
    border-color: var(--primary-color);
    box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.1);
    background: rgba(255, 255, 255, 0.9);
  }
  
  @media (prefers-color-scheme: dark) {
    background: rgba(255, 255, 255, 0.1);
    color: white;
    
    &:focus {
      background: rgba(255, 255, 255, 0.15);
    }
  }
`;

const SectionTitle = styled.div`
  font-weight: 700;
  font-size: 1.1rem;
  margin: 1rem 0 0.5rem;
  color: var(--text-primary);
  display: flex;
  align-items: center;
  gap: 6px;
`;

const Collapsible = styled.div`
  background: rgba(255, 255, 255, 0.7);
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-lg);
  overflow: hidden;
  margin-top: 10px;
  box-shadow: var(--shadow-sm);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  
  @media (prefers-color-scheme: dark) {
    background: rgba(255, 255, 255, 0.1);
  }
`;

const CollapsibleHeader = styled.div`
  padding: 0.8rem 1rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
  cursor: pointer;
  font-weight: 600;
  color: var(--text-primary);
  background: rgba(255, 255, 255, 0.5);
  backdrop-filter: blur(5px);
  -webkit-backdrop-filter: blur(5px);
  
  @media (prefers-color-scheme: dark) {
    background: rgba(255, 255, 255, 0.05);
  }
`;

const CollapsibleBody = styled(motion.div)`
  padding: 0.8rem 1rem;
  background: rgba(255, 255, 255, 0.3);
  backdrop-filter: blur(5px);
  -webkit-backdrop-filter: blur(5px);
  
  @media (prefers-color-scheme: dark) {
    background: rgba(255, 255, 255, 0.03);
  }
`;

const ProgressBar = styled.div`
  height: 10px;
  background: rgba(255, 255, 255, 0.7);
  border-radius: var(--radius-md);
  overflow: hidden;
  border: 1px solid var(--glass-border);
  backdrop-filter: blur(5px);
  -webkit-backdrop-filter: blur(5px);
  
  div {
    height: 100%;
    background: var(--primary-color);
  }
  
  @media (prefers-color-scheme: dark) {
    background: rgba(255, 255, 255, 0.1);
  }
`;

// Action History Section
const ActionHistorySection = styled(Card)`
  margin-top: 2rem;
`;

const ActionItem = styled.div`
  padding: 1rem;
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-lg);
  margin-bottom: 1rem;
  background: rgba(255, 255, 255, 0.7);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  
  &:last-child {
    margin-bottom: 0;
  }
  
  @media (prefers-color-scheme: dark) {
    background: rgba(255, 255, 255, 0.1);
  }
`;

const ActionHeader = styled.div`
  display: flex;
  align-items: center;
  gap: 0.75rem;
  margin-bottom: 0.5rem;
`;

const ActionTitle = styled.h4`
  margin: 0;
  font-weight: 600;
  color: var(--text-primary);
`;

const ActionTime = styled.span`
  font-size: 0.75rem;
  color: var(--text-secondary);
  margin-left: auto;
`;

const ActionResult = styled.p`
  margin: 0.5rem 0 0;
  font-size: 0.875rem;
  color: var(--text-secondary);
  line-height: 1.5;
`;

export default function Fitness() {
  const [city, setCity] = React.useState('Bengaluru');
  const [area, setArea] = React.useState('MG Road');
  const [diet, setDiet] = React.useState('high-protein');
  const [restaurants, setRestaurants] = React.useState([]);
  const [routes, setRoutes] = React.useState([]);
  const [loadingR, setLoadingR] = React.useState(false);
  const [loadingT, setLoadingT] = React.useState(false);
  const [goal, setGoal] = React.useState('muscle_gain');
  const [veg, setVeg] = React.useState(true);
  const [budget, setBudget] = React.useState('');
  const [plan, setPlan] = React.useState(null);
  const [loadingP, setLoadingP] = React.useState(false);
  const [openMeal, setOpenMeal] = React.useState(null);

  const fetchRestaurants = async () => {
    setLoadingR(true);
    try {
      const res = await getDietRestaurants({ city, hotel_area: area, diet });
      setRestaurants(res);
      console.log('Diet-friendly picks updated');
    } catch {
      console.error('Failed to load restaurants');
    } finally {
      setLoadingR(false);
    }
  };

  const fetchRoutes = async () => {
    setLoadingT(true);
    try {
      const res = await getJoggingRoutes({ city, hotel_area: area });
      setRoutes(res);
      console.log('Jogging routes updated');
    } catch {
      console.error('Failed to load routes');
    } finally {
      setLoadingT(false);
    }
  };

  const fetchPlan = async () => {
    setLoadingP(true);
    try {
      const res = await getDietPlan({
        goal,
        veg,
        budget: Number(budget) || 0
      });
      setPlan(res);
      console.log('Diet plan updated');
    } catch {
      console.error('Failed to load plan');
    } finally {
      setLoadingP(false);
    }
  };

  return (
    <Wrapper>
      <Card initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }}>
        <Title><HiHeart /> Fitness & Diet Assistant</Title>
        
        {/* Diet Plan Section */}
        <SectionTitle><HiLightningBolt /> Diet Plan</SectionTitle>
        <Row>
          <Select value={goal} onChange={(e) => setGoal(e.target.value)}>
            <option value="muscle_gain">Muscle Gain</option>
            <option value="weight_loss">Weight Loss</option>
            <option value="maintenance">Maintenance</option>
          </Select>
          <Input
            type="number"
            placeholder="Daily Budget (₹)"
            value={budget}
            onChange={(e) => setBudget(e.target.value)}
          />
          <Button onClick={() => setVeg(!veg)}>
            {veg ? 'Veg' : 'Non-Veg'}
          </Button>
          <Button onClick={fetchPlan} disabled={loadingP}>
            {loadingP ? 'Planning...' : 'Get Plan'}
          </Button>
        </Row>

        {plan && (
          <div>
            <div style={{ fontWeight: 600, margin: '1rem 0 0.5rem' }}>
              Daily Calorie Target: {plan.calories} kcal
            </div>
            <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', margin: '0.5rem 0' }}>
              <div>Protein: {plan.protein}g</div>
              <div>Carbs: {plan.carbs}g</div>
              <div>Fat: {plan.fat}g</div>
            </div>
            <div style={{ margin: '0.5rem 0' }}>
              <div style={{ fontSize: '0.9rem', marginBottom: 4 }}>Progress</div>
              <ProgressBar>
                <div style={{ width: `${(plan.protein / 150) * 100}%` }} />
              </ProgressBar>
            </div>
            
            <Collapsible>
              <CollapsibleHeader onClick={() => setOpenMeal(openMeal === 'breakfast' ? null : 'breakfast')}>
                Breakfast
                <HiChevronDown style={{ transform: openMeal === 'breakfast' ? 'rotate(180deg)' : 'rotate(0)', transition: 'transform 0.3s' }} />
              </CollapsibleHeader>
              <AnimatePresence>
                {openMeal === 'breakfast' && (
                  <CollapsibleBody
                    initial={{ height: 0, opacity: 0 }}
                    animate={{ height: 'auto', opacity: 1 }}
                    exit={{ height: 0, opacity: 0 }}
                  >
                    <ul style={{ margin: 0, paddingLeft: '1.2rem' }}>
                      {plan.meals.breakfast.map((item, i) => (
                        <li key={i} style={{ margin: '0.3rem 0' }}>{item}</li>
                      ))}
                    </ul>
                  </CollapsibleBody>
                )}
              </AnimatePresence>
            </Collapsible>
            
            <Collapsible>
              <CollapsibleHeader onClick={() => setOpenMeal(openMeal === 'lunch' ? null : 'lunch')}>
                Lunch
                <HiChevronDown style={{ transform: openMeal === 'lunch' ? 'rotate(180deg)' : 'rotate(0)', transition: 'transform 0.3s' }} />
              </CollapsibleHeader>
              <AnimatePresence>
                {openMeal === 'lunch' && (
                  <CollapsibleBody
                    initial={{ height: 0, opacity: 0 }}
                    animate={{ height: 'auto', opacity: 1 }}
                    exit={{ height: 0, opacity: 0 }}
                  >
                    <ul style={{ margin: 0, paddingLeft: '1.2rem' }}>
                      {plan.meals.lunch.map((item, i) => (
                        <li key={i} style={{ margin: '0.3rem 0' }}>{item}</li>
                      ))}
                    </ul>
                  </CollapsibleBody>
                )}
              </AnimatePresence>
            </Collapsible>
            
            <Collapsible>
              <CollapsibleHeader onClick={() => setOpenMeal(openMeal === 'dinner' ? null : 'dinner')}>
                Dinner
                <HiChevronDown style={{ transform: openMeal === 'dinner' ? 'rotate(180deg)' : 'rotate(0)', transition: 'transform 0.3s' }} />
              </CollapsibleHeader>
              <AnimatePresence>
                {openMeal === 'dinner' && (
                  <CollapsibleBody
                    initial={{ height: 0, opacity: 0 }}
                    animate={{ height: 'auto', opacity: 1 }}
                    exit={{ height: 0, opacity: 0 }}
                  >
                    <ul style={{ margin: 0, paddingLeft: '1.2rem' }}>
                      {plan.meals.dinner.map((item, i) => (
                        <li key={i} style={{ margin: '0.3rem 0' }}>{item}</li>
                      ))}
                    </ul>
                  </CollapsibleBody>
                )}
              </AnimatePresence>
            </Collapsible>
            
            <div style={{ marginTop: 12, display: 'flex', gap: 8 }}>
              <Button onClick={() => {
                const data = { goal, veg, budget, plan };
                const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
                const url = URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = `diet-plan-${goal}.json`;
                a.click();
                URL.revokeObjectURL(url);
              }}>
                Export JSON
              </Button>
            </div>
          </div>
        )}

        {/* Diet Restaurants Section */}
        <SectionTitle><HiHeart /> Diet-Friendly Restaurants</SectionTitle>
        <Row>
          <Input
            placeholder="City"
            value={city}
            onChange={(e) => setCity(e.target.value)}
          />
          <Input
            placeholder="Area"
            value={area}
            onChange={(e) => setArea(e.target.value)}
          />
          <Select value={diet} onChange={(e) => setDiet(e.target.value)}>
            <option value="high-protein">High Protein</option>
            <option value="low-carb">Low Carb</option>
            <option value="keto">Keto</option>
            <option value="vegan">Vegan</option>
          </Select>
          <Button onClick={fetchRestaurants} disabled={loadingR}>
            {loadingR ? 'Searching...' : 'Find Restaurants'}
          </Button>
        </Row>

        <Grid>
          {restaurants.slice(0, 4).map((r, i) => (
            <Item key={i} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.1 }}>
              <div>
                <div style={{ fontWeight: 600, fontSize: '1.1rem' }}>{r.name}</div>
                <div style={{ color: 'var(--text-secondary)', margin: '0.3rem 0' }}>{r.cuisine}</div>
                <div style={{ fontSize: '0.9rem' }}>⭐ {r.rating} • ₹{r.price_for_two}</div>
                <div style={{ fontSize: '0.9rem', marginTop: '0.3rem' }}>{r.location}</div>
              </div>
            </Item>
          ))}
        </Grid>

        {/* Jogging Routes Section */}
        <SectionTitle><HiMap /> Jogging Routes</SectionTitle>
        <Row>
          <Input
            placeholder="City"
            value={city}
            onChange={(e) => setCity(e.target.value)}
          />
          <Input
            placeholder="Area"
            value={area}
            onChange={(e) => setArea(e.target.value)}
          />
          <Button onClick={fetchRoutes} disabled={loadingT}>
            {loadingT ? 'Finding...' : 'Find Routes'}
          </Button>
        </Row>

        <Grid>
          {routes.slice(0, 4).map((r, i) => (
            <Item key={i} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.1 }}>
              <div>
                <div style={{ fontWeight: 600, fontSize: '1.1rem' }}>{r.name}</div>
                <div style={{ color: 'var(--text-secondary)', margin: '0.3rem 0' }}>Distance: {r.distance} km</div>
                <div style={{ fontSize: '0.9rem' }}>⏱️ {r.duration_min} min • ⭐ {r.rating}</div>
                <div style={{ fontSize: '0.9rem', marginTop: '0.3rem' }}>{r.landmarks}</div>
              </div>
            </Item>
          ))}
        </Grid>
      </Card>
    </Wrapper>
  );
}