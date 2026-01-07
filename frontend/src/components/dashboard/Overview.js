import React from 'react';
import styled from 'styled-components';
import { motion } from 'framer-motion';
import {
  HiLightningBolt,
  HiDocumentText,
  HiHome,
  HiAnnotation,
  HiHeart,
  HiCheckCircle,
  HiCalendar,
  HiTrendingUp,
  HiClipboardList
} from 'react-icons/hi';
import { useTask } from '../../contexts/TaskContext';

const Wrapper = styled.div`
  padding: 2.5rem;
  display: flex;
  flex-direction: column;
  gap: 2rem;
`;

const HeroCard = styled(motion.div)`
  background: linear-gradient(135deg, rgba(99, 102, 241, 0.85), rgba(59, 130, 246, 0.9));
  border-radius: 28px;
  padding: 2.5rem;
  color: white;
  position: relative;
  overflow: hidden;
  box-shadow: var(--shadow-xl);

  &::after {
    content: '';
    position: absolute;
    inset: 0;
    background: radial-gradient(circle at top right, rgba(255, 255, 255, 0.35), transparent 55%);
    pointer-events: none;
  }
`;

const HeroTitle = styled.h2`
  font-size: clamp(1.8rem, 2.4vw, 2.6rem);
  margin: 0 0 0.75rem;
  font-weight: 700;
  letter-spacing: -0.02em;
`;

const HeroSubtitle = styled.p`
  margin: 0;
  max-width: 540px;
  line-height: 1.6;
  opacity: 0.92;
`;

const HeroActions = styled.div`
  margin-top: 1.8rem;
  display: flex;
  flex-wrap: wrap;
  gap: 0.85rem;
`;

const HeroButton = styled.button`
  background: rgba(15, 23, 42, 0.12);
  border: 1px solid rgba(255, 255, 255, 0.35);
  color: white;
  border-radius: 14px;
  padding: 0.75rem 1.4rem;
  font-weight: 600;
  display: inline-flex;
  align-items: center;
  gap: 0.55rem;
  cursor: pointer;
  backdrop-filter: blur(8px);
  transition: all 0.25s ease;

  &:hover {
    background: rgba(15, 23, 42, 0.2);
    transform: translateY(-3px);
    border-color: rgba(255, 255, 255, 0.6);
  }
`;

const StatsGrid = styled.div`
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 1.5rem;
`;

const StatCard = styled(motion.div)`
  background: var(--glass);
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-xl);
  padding: 1.6rem;
  box-shadow: var(--shadow-lg);
  display: flex;
  align-items: flex-start;
  gap: 1rem;
  backdrop-filter: blur(14px);
`;

const StatIcon = styled.div`
  width: 44px;
  height: 44px;
  border-radius: 16px;
  background: rgba(99, 102, 241, 0.12);
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--primary-color);
  flex-shrink: 0;
`;

const StatContent = styled.div`
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
`;

const StatLabel = styled.span`
  font-size: 0.85rem;
  color: var(--text-secondary);
  letter-spacing: 0.02em;
  text-transform: uppercase;
`;

const StatValue = styled.span`
  font-size: 1.6rem;
  font-weight: 700;
  color: var(--text-primary);
`;

const StatDelta = styled.span`
  font-size: 0.8rem;
  color: var(--success-color);
`;

const SectionsGrid = styled.div`
  display: grid;
  gap: 1.5rem;
  grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
`;

const SectionCard = styled(motion.div)`
  background: var(--glass);
  border: 1px solid var(--glass-border);
  border-radius: 22px;
  padding: 1.8rem;
  box-shadow: var(--shadow-lg);
  backdrop-filter: blur(14px);
  min-height: 280px;
  display: flex;
  flex-direction: column;
`;

const SectionHeader = styled.div`
  display: flex;
  align-items: center;
  gap: 0.75rem;
  margin-bottom: 1.4rem;
`;

const SectionTitle = styled.h3`
  margin: 0;
  font-size: 1.2rem;
  font-weight: 600;
  color: var(--text-primary);
`;

const SectionHint = styled.p`
  margin: 0 0 1.4rem;
  font-size: 0.9rem;
  color: var(--text-secondary);
`;

const QuickGrid = styled.div`
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 1rem;
`;

const FeatureCard = styled(motion.button)`
  background: rgba(255, 255, 255, 0.7);
  border: 1px solid var(--glass-border);
  border-radius: 18px;
  padding: 1rem;
  text-align: left;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 0.6rem;
  transition: all 0.25s ease;
  color: var(--text-primary);
  backdrop-filter: blur(10px);

  &:hover {
    transform: translateY(-6px);
    box-shadow: 0 18px 32px rgba(102, 126, 234, 0.15);
    border-color: rgba(99, 102, 241, 0.3);
  }
`;

const FeatureIcon = styled.span`
  width: 38px;
  height: 38px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 1.15rem;
  color: var(--primary-color);
  background: rgba(99, 102, 241, 0.12);
`;

const FeatureTitle = styled.span`
  font-weight: 600;
`;

const FeatureDescription = styled.span`
  font-size: 0.85rem;
  color: var(--text-secondary);
`;

const ActivityList = styled.div`
  display: flex;
  flex-direction: column;
  gap: 1rem;
  flex: 1;
`;

const ActivityItem = styled.div`
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  padding: 0.75rem 0.85rem;
  border-radius: 14px;
  border: 1px solid rgba(148, 163, 184, 0.2);
  background: rgba(255, 255, 255, 0.65);
  backdrop-filter: blur(8px);
`;

const ActivityTitle = styled.span`
  font-weight: 600;
  color: var(--text-primary);
`;

const ActivityMeta = styled.span`
  font-size: 0.8rem;
  color: var(--text-secondary);
`;

const EmptyState = styled.div`
  flex: 1;
  border: 1px dashed rgba(148, 163, 184, 0.45);
  border-radius: 18px;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 2rem;
  font-size: 0.9rem;
  color: var(--text-secondary);
  background: rgba(255, 255, 255, 0.4);
  backdrop-filter: blur(6px);
`;

const TaskList = styled.div`
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
`;

const TaskItem = styled.div`
  border-radius: 16px;
  border: 1px solid rgba(148, 163, 184, 0.25);
  background: rgba(255, 255, 255, 0.7);
  padding: 0.9rem 1rem;
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 1rem;
  backdrop-filter: blur(10px);
`;

const TaskInfo = styled.div`
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
`;

const TaskTitle = styled.span`
  font-weight: 600;
`;

const TaskMeta = styled.span`
  font-size: 0.8rem;
  color: var(--text-secondary);
`;

const TaskStatus = styled.span`
  font-size: 0.75rem;
  padding: 0.3rem 0.65rem;
  border-radius: 999px;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  background: rgba(34, 197, 94, 0.12);
  color: rgba(22, 163, 74, 0.9);
`;

const suggestionsLimit = 3;

const serviceCards = [
  {
    id: 'itinerary',
    icon: <HiDocumentText />,
    title: 'Itinerary AI',
    description: 'Build smart day-by-day travel plans with local insights.'
  },
  {
    id: 'hotels',
    icon: <HiHome />,
    title: 'Stay Curator',
    description: 'Compare hotels with walkability, pricing, and vibe filters.'
  },
  {
    id: 'weather',
    icon: <HiAnnotation />,
    title: 'Weather Sentinel',
    description: 'Track micro-climate alerts and severe weather flags.'
  },
  {
    id: 'fitness',
    icon: <HiHeart />,
    title: 'Fitness Companion',
    description: 'Blend meal macros, jogging loops, and recovery guidance.'
  },
  {
    id: 'taskScheduler',
    icon: <HiCalendar />,
    title: 'Task Scheduler',
    description: 'Sync tasks, reminders, and productivity nudges in minutes.'
  }
];

const Overview = ({ onTabChange }) => {
  const { tasks, analytics, suggestions } = useTask();

  const upcomingTasks = React.useMemo(() => {
    return [...tasks]
      .sort((a, b) => new Date(a.due_date || a.created_at) - new Date(b.due_date || b.created_at))
      .slice(0, 3);
  }, [tasks]);

  const productivity = analytics?.productivityScore ?? 0;
  const completedTasks = analytics?.completedTasks ?? 0;
  const pendingTasks = analytics?.pendingTasks ?? 0;
  const recentActions = [];

  const quickStats = [
    {
      label: 'Services Online',
      value: serviceCards.length,
      delta: 'All agents healthy',
      icon: <HiLightningBolt />
    },
    {
      label: 'Tasks Completed',
      value: completedTasks,
      delta: `${productivity}% productivity`,
      icon: <HiCheckCircle />
    },
    {
      label: 'Recent Actions',
      value: tasks.length,
      delta: pendingTasks ? `${pendingTasks} open tasks` : 'Nothing pending',
      icon: <HiClipboardList />
    }
  ];

  const handleNavigate = (tab) => {
    if (onTabChange) {
      onTabChange(tab);
    }
  };

  const suggestionItems = (suggestions || []).slice(0, suggestionsLimit);

  return (
    <Wrapper>
      <HeroCard
        initial={{ opacity: 0, y: 24 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6, ease: [0.4, 0, 0.2, 1] }}
      >
        <HeroTitle>
          Welcome back!
        </HeroTitle>
        <HeroSubtitle>
          Orchestrate autonomous travel microservices, monitor live agent health, and jump back into ongoing plans without losing context.
        </HeroSubtitle>
        <HeroActions>
          <HeroButton onClick={() => handleNavigate('itinerary')}>
            <HiDocumentText /> Plan a smart itinerary
          </HeroButton>
          <HeroButton onClick={() => handleNavigate('chatbot')}>
            <HiAnnotation /> Ask the autonomous guide
          </HeroButton>
        </HeroActions>
      </HeroCard>

      <StatsGrid>
        {quickStats.map((stat, index) => (
          <StatCard
            key={stat.label}
            initial={{ opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.45, delay: index * 0.1 }}
          >
            <StatIcon>{stat.icon}</StatIcon>
            <StatContent>
              <StatLabel>{stat.label}</StatLabel>
              <StatValue>{stat.value}</StatValue>
              <StatDelta>{stat.delta}</StatDelta>
            </StatContent>
          </StatCard>
        ))}
      </StatsGrid>

      <SectionsGrid>
        <SectionCard
          initial={{ opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.45 }}
        >
          <SectionHeader>
            <HiTrendingUp color="var(--primary-color)" size={22} />
            <SectionTitle>Quick Actions</SectionTitle>
          </SectionHeader>
          <SectionHint>
            Launch a specialist agent with preserved context and ready-to-use defaults.
          </SectionHint>
          <QuickGrid>
            {serviceCards.map((card) => (
              <FeatureCard
                key={card.id}
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                onClick={() => handleNavigate(card.id)}
              >
                <FeatureIcon>{card.icon}</FeatureIcon>
                <FeatureTitle>{card.title}</FeatureTitle>
                <FeatureDescription>{card.description}</FeatureDescription>
              </FeatureCard>
            ))}
          </QuickGrid>
        </SectionCard>

        <SectionCard
          initial={{ opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.45, delay: 0.1 }}
        >
          <SectionHeader>
            <HiClipboardList color="var(--primary-color)" size={22} />
            <SectionTitle>Recent Activity</SectionTitle>
          </SectionHeader>
          <SectionHint>
            The latest actions executed across services by you or the AI orchestrator.
          </SectionHint>
          {recentActions.length ? (
            <ActivityList>
              {recentActions.map((action) => {
                const title = action.action || action.type || 'Activity recorded';
                const source = action.serviceType || action.type || 'general';
                const detailSource = action.result || action.summary;
                const dataPreview = !detailSource && action.data ? JSON.stringify(action.data) : null;
                const body = detailSource || dataPreview || '';

                return (
                  <ActivityItem key={action.id}>
                    <ActivityTitle>{title}</ActivityTitle>
                    <ActivityMeta>
                      {new Date(action.timestamp).toLocaleTimeString()} • {source}
                    </ActivityMeta>
                    {body && (
                      <ActivityMeta style={{ lineHeight: 1.4 }}>
                        {body.slice(0, 140)}{body.length > 140 ? '…' : ''}
                      </ActivityMeta>
                    )}
                  </ActivityItem>
                );
              })}
            </ActivityList>
          ) : (
            <EmptyState>No activity yet. Trigger a service to see the audit trail.</EmptyState>
          )}
        </SectionCard>

        <SectionCard
          initial={{ opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.45, delay: 0.2 }}
        >
          <SectionHeader>
            <HiCalendar color="var(--primary-color)" size={22} />
            <SectionTitle>Upcoming Tasks</SectionTitle>
          </SectionHeader>
          <SectionHint>
            Keep your automation queue aligned with travel objectives and personal errands.
          </SectionHint>
          {upcomingTasks.length ? (
            <TaskList>
              {upcomingTasks.map((task) => (
                <TaskItem key={task.id}>
                  <TaskInfo>
                    <TaskTitle>{task.description}</TaskTitle>
                    <TaskMeta>
                      Due {task.due_date ? new Date(task.due_date).toLocaleString() : 'soon'} • {task.category || 'general'}
                    </TaskMeta>
                    {task.notes && (
                      <TaskMeta style={{ lineHeight: 1.4 }}>
                        {task.notes.slice(0, 120)}{task.notes.length > 120 ? '…' : ''}
                      </TaskMeta>
                    )}
                  </TaskInfo>
                  <TaskStatus>{task.status || 'scheduled'}</TaskStatus>
                </TaskItem>
              ))}
            </TaskList>
          ) : (
            <EmptyState>
              No scheduled tasks yet. Use the Task Scheduler to plan reminders and delegations.
            </EmptyState>
          )}
        </SectionCard>

        <SectionCard
          initial={{ opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.45, delay: 0.3 }}
        >
          <SectionHeader>
            <HiHeart color="var(--primary-color)" size={22} />
            <SectionTitle>AI Suggestions</SectionTitle>
          </SectionHeader>
          <SectionHint>
            Lightweight nudges from the orchestration layer based on current context.
          </SectionHint>
          {suggestionItems.length ? (
            <TaskList>
              {suggestionItems.map((suggestion, index) => (
                <TaskItem key={index}>
                  <TaskInfo>
                    <TaskTitle>{suggestion}</TaskTitle>
                    <TaskMeta>Tap any card above to hand this off to the right agent.</TaskMeta>
                  </TaskInfo>
                  <TaskStatus>idea</TaskStatus>
                </TaskItem>
              ))}
            </TaskList>
          ) : (
            <EmptyState>
              Suggestions populate after the AI observes recent planner activity.
            </EmptyState>
          )}
        </SectionCard>
      </SectionsGrid>
    </Wrapper>
  );
};

export default Overview;
