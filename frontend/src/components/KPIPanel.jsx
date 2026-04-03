import React, { useEffect, useState } from 'react';
import GlassCard from './GlassCard';
import { getApiUrl } from '../App';
import { ResponsiveContainer, BarChart, Bar, XAxis, Tooltip, CartesianGrid } from 'recharts';
import { X, Activity, DollarSign, Clock, AlertTriangle } from 'lucide-react';

const KPIPanel = ({ workflowId, onClose }) => {
  const [kpis, setKpis] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetch(getApiUrl(`/api/workflows/${workflowId}/kpis`))
      .then(res => {
        if (!res.ok) throw new Error("Failed to fetch KPIs");
        return res.json();
      })
      .then(data => {
        setKpis(data);
        setLoading(false);
      })
      .catch(err => {
        setError(err.message);
        setLoading(false);
      });
  }, [workflowId]);

  const chartData = kpis?.failure_breakdown 
    ? Object.entries(kpis.failure_breakdown).map(([nodeId, count]) => ({
        name: nodeId.length > 10 ? nodeId.substring(0, 10) + '...' : nodeId,
        rawName: nodeId,
        count
      }))
    : [];

  return (
    <div style={{
      position: 'fixed', top: 0, left: 0, right: 0, bottom: 0,
      background: 'rgba(0, 0, 0, 0.6)', zIndex: 100,
      display: 'flex', justifyContent: 'flex-end'
    }}>
      <div className="slide-left" style={{
        width: '480px', height: '100%', background: 'rgba(10, 10, 15, 0.95)',
        borderLeft: '1px solid var(--border-color)', backdropFilter: 'blur(20px)',
        padding: '24px', display: 'flex', flexDirection: 'column', overflowY: 'auto'
      }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '32px' }}>
          <h2 style={{ margin: 0, display: 'flex', alignItems: 'center', gap: '8px' }}>
            <Activity size={24} color="var(--accent-indigo)" /> Metrics & KPIs
          </h2>
          <button className="ghost" onClick={onClose} style={{ padding: '8px' }}><X size={20} /></button>
        </div>

        {loading ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <div className="skeleton" style={{ height: '100px' }} />
            <div className="skeleton" style={{ height: '100px' }} />
            <div className="skeleton" style={{ height: '200px' }} />
          </div>
        ) : error ? (
          <GlassCard style={{ borderColor: 'var(--accent-red)', padding: '16px' }}>
            <p style={{ color: 'var(--accent-red)', margin: 0 }}>{error}</p>
          </GlassCard>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
            {/* Metric Cards Grid */}
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px' }}>
              <GlassCard style={{ padding: '16px' }}>
                <span style={{ fontSize: '12px', color: 'var(--text-secondary)', textTransform: 'uppercase' }}>Total Runs</span>
                <div style={{ fontSize: '28px', fontFamily: 'var(--font-heading)', marginTop: '8px' }}>
                  {kpis.total_runs}
                </div>
              </GlassCard>
              
              <GlassCard style={{ padding: '16px' }}>
                <span style={{ fontSize: '12px', color: 'var(--text-secondary)', textTransform: 'uppercase' }}>Success Rate</span>
                <div style={{ fontSize: '28px', fontFamily: 'var(--font-heading)', marginTop: '8px', color: 'var(--accent-emerald)' }}>
                  {kpis.success_rate_pct?.toFixed(1) || 0}%
                </div>
              </GlassCard>

              <GlassCard style={{ padding: '16px' }}>
                <span style={{ fontSize: '12px', color: 'var(--text-secondary)', textTransform: 'uppercase', display: 'flex', alignItems: 'center', gap: '4px' }}>
                  <Clock size={14} /> Avg Duration
                </span>
                <div style={{ fontSize: '24px', fontFamily: 'var(--font-heading)', marginTop: '8px' }}>
                  {kpis.avg_duration_ms < 1000 ? `${Math.round(kpis.avg_duration_ms)}ms` : `${(kpis.avg_duration_ms / 1000).toFixed(2)}s`}
                </div>
              </GlassCard>

              <GlassCard style={{ padding: '16px' }}>
                <span style={{ fontSize: '12px', color: 'var(--text-secondary)', textTransform: 'uppercase', display: 'flex', alignItems: 'center', gap: '4px' }}>
                  <DollarSign size={14} /> Cost Total
                </span>
                <div style={{ fontSize: '24px', fontFamily: 'var(--font-heading)', marginTop: '8px', color: 'var(--text-primary)' }}>
                  ${(kpis.cost_usd_total || 0).toFixed(3)}
                </div>
              </GlassCard>
            </div>

            {/* Most Common Failure */}
            {kpis.most_common_failure_step && (
              <GlassCard style={{ padding: '16px', background: 'rgba(245, 158, 11, 0.05)', borderColor: 'rgba(245, 158, 11, 0.3)' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: 'var(--accent-amber)', marginBottom: '8px' }}>
                  <AlertTriangle size={18} />
                  <span style={{ fontSize: '13px', fontWeight: 600, textTransform: 'uppercase' }}>Most Common Failure</span>
                </div>
                <div className="mono" style={{ fontSize: '14px' }}>{kpis.most_common_failure_step}</div>
              </GlassCard>
            )}

            {/* Chart */}
            {chartData.length > 0 && (
              <div style={{ marginTop: '8px' }}>
                <h3 style={{ fontSize: '14px', textTransform: 'uppercase', color: 'var(--text-secondary)', marginBottom: '16px' }}>Failure Breakdown</h3>
                <div style={{ height: '220px', width: '100%' }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={chartData} margin={{ top: 0, right: 0, left: -20, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" vertical={false} />
                      <XAxis dataKey="name" stroke="var(--text-secondary)" fontSize={11} tickLine={false} axisLine={false} />
                      <Tooltip 
                        contentStyle={{ background: 'rgba(10,10,15,0.9)', border: '1px solid var(--border-color)', borderRadius: '8px' }}
                        labelStyle={{ color: 'var(--text-secondary)', marginBottom: '4px' }}
                        itemStyle={{ color: 'var(--accent-red)' }}
                        formatter={(val, name, props) => [val, 'Failures']}
                        labelFormatter={(label, payload) => payload?.[0]?.payload?.rawName || label}
                      />
                      <Bar dataKey="count" fill="var(--accent-red)" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

export default KPIPanel;
