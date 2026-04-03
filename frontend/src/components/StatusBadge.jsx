import React from 'react';

const colors = {
  active: 'var(--accent-emerald)',
  completed: 'var(--accent-emerald)',
  archived: 'var(--text-secondary)',
  failed: 'var(--accent-red)',
  waiting: 'var(--accent-amber)',
};

const StatusBadge = ({ status }) => {
  const color = colors[status?.toLowerCase()] || 'white';
  return (
    <span style={{
      display: 'inline-flex', alignItems: 'center', padding: '4px 10px',
      borderRadius: '16px', fontSize: '11px', fontWeight: 600,
      border: `1px solid ${color}`, color, background: `rgba(255,255,255,0.02)`
    }}>
      {status?.toUpperCase() || "UNKNOWN"}
    </span>
  );
};
export default StatusBadge;
