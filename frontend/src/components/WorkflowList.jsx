import React, { useEffect, useState } from 'react';
import GlassCard from './GlassCard';
import StatusBadge from './StatusBadge';
import { Plus, Network, History, Activity } from 'lucide-react';
import { getApiUrl } from '../App';

const WorkflowList = ({ onNavigate, onOpenKPIs }) => {
  const [workflows, setWorkflows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const fetchWorkflows = async () => {
      try {
        const res = await fetch(getApiUrl('/api/workflows'));
        if (!res.ok) throw new Error('Failed to fetch workflows');
        const data = await res.json();
        setWorkflows(data);
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    };
    fetchWorkflows();
  }, []);

  if (loading) {
    return (
      <div style={{ padding: '24px', display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(400px, 1fr))', gap: '24px' }}>
        {[...Array(6)].map((_, i) => (
          <div key={i} className="skeleton" style={{ height: '220px', width: '100%' }} />
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <div style={{ padding: '24px' }}>
        <GlassCard style={{ borderColor: 'var(--accent-red)', padding: '24px' }}>
          <h3 style={{ color: 'var(--accent-red)' }}>Error loading workflows</h3>
          <p>{error}</p>
        </GlassCard>
      </div>
    );
  }

  if (workflows.length === 0) {
    return (
      <div style={{ height: '100%', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center' }}>
        <div style={{ background: 'rgba(99, 102, 241, 0.1)', padding: '24px', borderRadius: '50%', marginBottom: '24px' }}>
          <Plus size={48} color="var(--accent-indigo)" />
        </div>
        <h2 style={{ color: 'var(--text-secondary)' }}>Parse your first workflow</h2>
      </div>
    );
  }

  return (
    <div style={{ padding: '24px', display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(400px, 1fr))', gap: '24px' }}>
      {workflows.map(wf => (
        <GlassCard key={wf.id} style={{ padding: '24px', display: 'flex', flexDirection: 'column' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '16px' }}>
            <h3 style={{ margin: 0, fontSize: '20px' }}>{wf.name}</h3>
            <StatusBadge status={wf.status} />
          </div>
          
          <p style={{
            margin: '0 0 16px 0', 
            color: 'var(--text-secondary)',
            display: '-webkit-box',
            WebkitLineClamp: 2,
            WebkitBoxOrient: 'vertical',
            overflow: 'hidden',
            textOverflow: 'ellipsis',
            flexGrow: 1
          }}>
            {wf.description}
          </p>

          <div style={{ display: 'flex', gap: '24px', marginBottom: '24px', fontSize: '13px', color: 'var(--text-secondary)' }}>
            <div>
              <span style={{ display: 'block', fontSize: '11px', textTransform: 'uppercase', marginBottom: '4px' }}>Runs</span>
              <span className="mono" style={{ color: 'var(--text-primary)' }}>{wf.run_count}</span>
            </div>
            <div>
              <span style={{ display: 'block', fontSize: '11px', textTransform: 'uppercase', marginBottom: '4px' }}>Last Run</span>
              <StatusBadge status={wf.last_run_status || 'N/A'} />
            </div>
            <div>
              <span style={{ display: 'block', fontSize: '11px', textTransform: 'uppercase', marginBottom: '4px' }}>Created</span>
              <span className="mono">{new Date(wf.created_at).toLocaleDateString()}</span>
            </div>
          </div>

          <div style={{ display: 'flex', gap: '8px', borderTop: '1px solid var(--border-color)', paddingTop: '16px' }}>
            <button className="ghost" onClick={() => onNavigate('dag', wf.id)} style={{ flex: 1, justifyContent: 'center' }}>
              <Network size={16} /> Inspect DAG
            </button>
            <button className="ghost" onClick={() => onNavigate('runs', wf.id)} style={{ flex: 1, justifyContent: 'center' }}>
              <History size={16} /> Run History
            </button>
            <button className="ghost" onClick={() => onOpenKPIs(wf.id)} style={{ flex: 1, justifyContent: 'center' }}>
              <Activity size={16} /> KPIs
            </button>
          </div>
        </GlassCard>
      ))}
    </div>
  );
};

export default WorkflowList;
