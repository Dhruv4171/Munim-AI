import React from 'react';
import ConfirmationCard from './ConfirmationCard';
import DashboardCard from './DashboardCard';
import SpendingCard from './SpendingCard';
import SavingsCard from './SavingsCard';
import GoalCard from './GoalCard';
import QuickReplies from './QuickReplies';
import RewardCard from './RewardCard';

export default function CardRenderer({ card, onAction }) {
  if (!card || !card.type) return null;

  switch (card.type) {
    case 'confirmation':
      return <ConfirmationCard data={card.data} onAction={onAction} />;
    case 'dashboard':
      return <DashboardCard data={card.data} onAction={onAction} />;
    case 'spending_by_category':
      return <SpendingCard data={card.data} onAction={onAction} />;
    case 'savings_summary':
      return <SavingsCard data={card.data} onAction={onAction} />;
    case 'goal_progress':
      return <GoalCard data={card.data} onAction={onAction} />;
    case 'reward':
    case 'rewards_summary':
      return <RewardCard data={card.data} onAction={onAction} />;
    case 'quick_replies':
      return <QuickReplies data={card.data} onAction={onAction} />;
    default:
      return null;
  }
}
