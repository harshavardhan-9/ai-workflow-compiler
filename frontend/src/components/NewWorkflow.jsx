import React, { useState } from 'react';
import GlassCard from './GlassCard';
import { getApiUrl } from '../App';

const NewWorkflow = ({ onCancel, onSuccess }) => {
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleParse = async () => {
    if (!name.trim() || !description.trim()) {
      setError("Name and description are required.");
      return;
    }
    
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(getApiUrl('/api/workflows/parse'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, description })
      });
      
      const data = await res.json();
      
      if (!res.ok) {
        throw new Error(data.detail || 'Parsing failed');
      }
      
      onSuccess(data.id, data.dag);
    } catch (err) {
      setError(err.message);
      setLoading(false);
    }
  };

  return (
    <div className="slide-left" style={{
      position: 'absolute', top: 0, right: 0, bottom: 0, width: '100%', maxWidth: '600px',
      background: 'rgba(10, 10, 15, 0.95)', borderLeft: '1px solid var(--border-color)',
      padding: '32px', display: 'flex', flexDirection: 'column', zIndex: 10
    }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '32px' }}>
        <h2 style={{ margin: 0 }}>Create New Workflow</h2>
        <button className="ghost" onClick={onCancel}>Cancel</button>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '24px', flexGrow: 1 }}>
        <div>
          <label style={{ display: 'block', marginBottom: '8px', fontFamily: 'var(--font-heading)', color: 'var(--text-secondary)' }}>
            Workflow Name
          </label>
          <input 
            type="text" 
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="e.g. Daily Data Aggregator"
            style={{
              width: '100%', padding: '12px 16px', borderRadius: '8px',
              background: 'rgba(255,255,255,0.05)', border: '1px solid var(--border-color)',
              color: 'var(--text-primary)', fontSize: '16px', outline: 'none'
            }}
          />
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', flexGrow: 1 }}>
          <label style={{ display: 'block', marginBottom: '8px', fontFamily: 'var(--font-heading)', color: 'var(--text-secondary)' }}>
            Workflow Description
          </label>
          <textarea 
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Describe your workflow in plain English..."
            style={{
              width: '100%', padding: '16px', borderRadius: '8px', minHeight: '160px',
              background: 'rgba(255,255,255,0.05)', border: '1px solid var(--border-color)',
              color: 'var(--text-primary)', fontSize: '16px', outline: 'none', resize: 'vertical',
              flexGrow: 1
            }}
          />
        </div>

        {error && (
          <GlassCard style={{ borderColor: 'var(--accent-red)', padding: '16px' }}>
            <span style={{ color: 'var(--accent-red)' }}>{error}</span>
          </GlassCard>
        )}

        <button 
          className="primary" 
          disabled={loading}
          onClick={handleParse}
          style={{ width: '100%', padding: '16px', justifyContent: 'center', fontSize: '16px', marginTop: 'auto' }}
        >
          {loading ? (
            <span style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
              <span style={{ 
                width: '8px', height: '8px', borderRadius: '50%', background: 'white',
                animation: 'shimmer 1s infinite'
              }} />
              Parsing...
            </span>
          ) : 'Parse & Generate'}
        </button>
      </div>
    </div>
  );
};

export default NewWorkflow;
