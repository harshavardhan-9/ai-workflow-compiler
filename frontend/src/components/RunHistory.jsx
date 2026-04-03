import React, { useEffect, useState } from 'react';
import GlassCard from './GlassCard';
import StatusBadge from './StatusBadge';
import { getApiUrl } from '../App';
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid } from 'recharts';
import { ChevronDown, ChevronRight, CheckCircle2, XCircle, Clock } from 'lucide-react';

const formatDuration = (ms) => {
  if (ms == null) return "0s";
  if (ms < 1000) return `${ms}ms`;
  return `${(ms / 1000).toFixed(2)}s`;
};

const relativeTime = (dateStr) => {
  const diff = Date.now() - new Date(dateStr).getTime();
  const minutes = Math.floor(diff / 60000);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  return `${Math.floor(hours / 24)}d ago`;
};

const RunHistory = ({ workflowId, onBack }) => {
  const [runs, setRuns] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [expandedId, setExpandedId] = useState(null);

  useEffect(() => {
    fetch(getApiUrl(`/api/workflows/${workflowId}/runs`))
      .then(res => {
        if (!res.ok) throw new Error("Failed to fetch runs");
        return res.json();
      })
      .then(data => {
        setRuns(data);
        setLoading(false);
      })
      .catch(err => {
        setError(err.message);
        setLoading(false);
      });
  }, [workflowId]);

  if (loading) return <div className="skeleton" style={{ width: '100%', height: '100%', borderRadius: 0 }} />;
  if (error) return <GlassCard style={{ margin: '24px', borderColor: 'var(--accent-red)' }}><p>{error}</p></GlassCard>;

  // Chart data (reverse so oldest is left, newest right)
  const chartData = [...runs].reverse().map((run, i) => ({
    name: `#${i+1}`,
    duration: run.total_duration_ms || 0,
    status: run.status
  }));

  return (
    <div className="fade-up" style={{ padding: '24px', display: 'flex', flexDirection: 'column', gap: '24px' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
        <button className="ghost" onClick={onBack}>&larr; Back</button>
        <h2 style={{ margin: 0 }}>Run History</h2>
      </div>

      <div style={{ display: 'flex', gap: '24px', flexWrap: 'wrap' }}>
        {/* Timeline list */}
        <div style={{ flex: '1 1 400px', display: 'flex', flexDirection: 'column', gap: '12px' }}>
          {runs.length === 0 ? (
            <p style={{ color: 'var(--text-secondary)' }}>No runs evaluated yet.</p>
          ) : runs.map(run => (
            <GlassCard key={run.id} style={{ padding: '16px', display: 'flex', flexDirection: 'column' }}>
              <div 
                style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', cursor: 'pointer' }}
                onClick={() => setExpandedId(expandedId === run.id ? null : run.id)}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                  {expandedId === run.id ? <ChevronDown size={18} /> : <ChevronRight size={18} />}
                  <span className="mono" style={{ fontSize: '14px' }}>{run.id.substring(0, 8)}</span>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
                  <span style={{ fontSize: '13px', color: 'var(--text-secondary)' }}>{relativeTime(run.created_at)}</span>
                  <span className="mono" style={{ fontSize: '13px' }}>{formatDuration(run.total_duration_ms)}</span>
                  <StatusBadge status={run.status} />
                </div>
              </div>

              {/* Step Results Expander */}
              {expandedId === run.id && (
                <div style={{ marginTop: '16px', paddingTop: '16px', borderTop: '1px solid var(--border-color)' }}>
                  <h4 style={{ margin: '0 0 12px 0', fontSize: '12px', textTransform: 'uppercase', color: 'var(--text-secondary)' }}>Step Trace</h4>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                    {run.step_results && Object.keys(run.step_results).length > 0 ? Object.keys(run.step_results).map(nodeId => {
                      const step = run.step_results[nodeId];
                      const isSuccess = step.status === 'completed';
                      return (
                        <div key={nodeId} style={{ 
                          display: 'flex', alignItems: 'center', gap: '12px', background: 'rgba(0,0,0,0.2)',
                          padding: '8px 12px', borderRadius: '6px', fontSize: '12px'
                        }}>
                          {isSuccess ? <CheckCircle2 size={14} color="var(--accent-emerald)" /> : (
                            step.status === 'waiting' ? <Clock size={14} color="var(--accent-amber)" /> : <XCircle size={14} color="var(--accent-red)" />
                          )}
                          <span className="mono" style={{ width: '80px', color: 'var(--text-secondary)' }}>{nodeId}</span>
                          <span style={{ 
                            flexGrow: 1, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', 
                            color: step.error ? 'var(--accent-red)' : 'var(--text-primary)'
                          }}>
                            {step.error || JSON.stringify(step.output) || 'No output'}
                          </span>
                          <span className="mono" style={{ color: 'var(--text-secondary)' }}>{formatDuration(step.duration_ms)}</span>
                        </div>
                      );
                    }) : <span style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>No trace available</span>}
                  </div>
                </div>
              )}
            </GlassCard>
          ))}
        </div>

        {/* Chart */}
        <div style={{ flex: '1 1 400px' }}>
          <GlassCard style={{ padding: '24px', position: 'sticky', top: '24px' }}>
            <h3 style={{ margin: '0 0 24px 0' }}>Duration Execution Trend</h3>
            <div style={{ height: '300px', width: '100%' }}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} margin={{ top: 0, right: 0, left: -20, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" vertical={false} />
                  <XAxis dataKey="name" stroke="var(--text-secondary)" fontSize={12} tickLine={false} axisLine={false} />
                  <YAxis stroke="var(--text-secondary)" fontSize={12} tickLine={false} axisLine={false} tickFormatter={(val) => `${val}ms`} />
                  <Tooltip 
                    contentStyle={{ background: 'rgba(10,10,15,0.9)', border: '1px solid var(--border-color)', borderRadius: '8px' }}
                    labelStyle={{ color: 'var(--text-secondary)', marginBottom: '4px' }}
                    itemStyle={{ color: 'var(--accent-indigo)' }}
                    formatter={(val) => [`${val}ms`, 'Duration']}
                  />
                  <Bar dataKey="duration" fill="var(--accent-indigo)" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </GlassCard>
        </div>
      </div>
    </div>
  );
};

export default RunHistory;
