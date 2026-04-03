import React, { useState } from 'react';
import WorkflowList from './components/WorkflowList';
import NewWorkflow from './components/NewWorkflow';
import DAGInspector from './components/DAGInspector';
import RunHistory from './components/RunHistory';
import Background from './components/Background';
import KPIPanel from './components/KPIPanel';

export const getApiUrl = (path) => {
  const baseUrl = import.meta.env.VITE_API_URL || 'http://localhost:8000';
  return `${baseUrl}${path}`;
};

function App() {
  // Views: "list" | "new" | "dag" | "runs" 
  const [currentView, setCurrentView] = useState('list');
  const [selectedWorkflowId, setSelectedWorkflowId] = useState(null);
  const [selectedDAG, setSelectedDAG] = useState(null);
  const [showKPIs, setShowKPIs] = useState(false);
  const [kpiWorkflowId, setKpiWorkflowId] = useState(null);

  const navigateTo = (view, workflowId = null, dag = null) => {
    setSelectedWorkflowId(workflowId);
    setSelectedDAG(dag);
    setCurrentView(view);
  };

  const openKPIs = (workflowId) => {
    setKpiWorkflowId(workflowId);
    setShowKPIs(true);
  };

  return (
    <div style={{ position: 'relative', width: '100%', height: '100vh', overflow: 'hidden' }}>
      <Background />
      
      {/* Header */}
      <header style={{
        position: 'absolute', top: 0, left: 0, right: 0, height: '60px', zIndex: 10,
        display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0 24px',
        background: 'rgba(10, 10, 15, 0.4)', backdropFilter: 'blur(10px)', borderBottom: '1px solid var(--border-color)'
      }}>
        <div style={{
          fontFamily: 'var(--font-heading)', fontSize: '20px', fontWeight: 600, color: 'var(--text-primary)', cursor: 'pointer'
        }} onClick={() => navigateTo('list')}>
          Workflow Engine
        </div>
        {currentView === 'list' && (
          <button className="primary" onClick={() => navigateTo('new')}>
            + New Workflow
          </button>
        )}
      </header>

      {/* Main Content Area */}
      <main style={{ position: 'absolute', top: '60px', bottom: 0, left: 0, right: 0, overflow: 'auto', zIndex: 1 }}>
        {currentView === 'list' && (
          <WorkflowList onNavigate={navigateTo} onOpenKPIs={openKPIs} />
        )}
        {currentView === 'new' && (
          <NewWorkflow onCancel={() => navigateTo('list')} onSuccess={(id, dag) => navigateTo('dag', id, dag)} />
        )}
        {currentView === 'dag' && (
          <DAGInspector workflowId={selectedWorkflowId} initialDAG={selectedDAG} onBack={() => navigateTo('list')} />
        )}
        {currentView === 'runs' && (
          <RunHistory workflowId={selectedWorkflowId} onBack={() => navigateTo('list')} />
        )}
      </main>

      {/* KPI Overlay */}
      {showKPIs && (
        <KPIPanel workflowId={kpiWorkflowId} onClose={() => setShowKPIs(false)} />
      )}
    </div>
  );
}

export default App;
