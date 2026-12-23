import { ActionSingle } from '@gemeente-denhaag/action';
import { StatusBadge } from '@utrecht/component-library-react';
import { AnyComponent as AC } from 'preact';

const STATUSES = ['info', 'warning', 'failure', 'success'] as const;

export type ActionStatus = (typeof STATUSES)[number];

const toStatus = (value?: string): ActionStatus =>
  STATUSES.includes(value as ActionStatus) ? (value as ActionStatus) : 'info';

const BADGE_STATUS: Record<ActionStatus, string> = {
  info: 'neutral',
  warning: 'warning',
  failure: 'danger',
  success: 'success',
};

export interface IActionProps {
  message: string;
  actionUrl: string;
  label?: string;
  status?: ActionStatus;
}

const Action: AC<IActionProps> = ({ actionUrl, message, label, status }) => {
  const badge = label ? (
    <StatusBadge status={BADGE_STATUS[toStatus(status)]}>{label}</StatusBadge>
  ) : undefined;

  return (
    <ActionSingle link={actionUrl} details={badge}>
      <strong>{message}</strong>
    </ActionSingle>
  );
};

export default Action;
