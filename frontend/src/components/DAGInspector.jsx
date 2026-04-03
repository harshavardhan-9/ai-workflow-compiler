import React, { useEffect, useState, useMemo } from 'react';
import ReactFlow, { Background, MiniMap, Controls, Handle, Position } from 'reactflow';
import 'reactflow/dist/style.css';
import GlassCard from './GlassCard';
import { getApiUrl } from '../App';

const TYPE_COLORS = {
  trigger: 'var(--accent-emerald)',
  llm_call: 'var(--accent-indigo)',
  condition: 'var(--accent-amber)',
  api_action: '#3b82f6', // blue
  human_step: '#ec4899', // pink
  end: 'var(--text-secondary)' // gray
};

const TYPE_EMOJIS = {
  trigger: '⚡', llm_call: '🤖', condition: '🔀', api_action: '🌐', human_step: '👤', end: '⬛'
};

const CustomNode = ({ data, selected }) => {
  return (
    <div className="glass-panel" style={{
      padding: '12px 16px', display: 'flex', alignItems: 'center', gap: '8px',
      borderColor: selected ? 'var(--accent-indigo)' : 'var(--border-color)',
      boxShadow: selected ? '0 0 12px rgba(99,102,241,0.4)' : 'none',
      background: 'rgba(10,10,15,0.7)',
    }}>
      <Handle type="target" position={Position.Top} style={{ background: 'var(--text-secondary)' }} />
      <span style={{ fontSize: '18px' }}>{TYPE_EMOJIS[data.type] || '⚙️'}</span>
      <span style={{ fontFamily: 'var(--font-heading)', fontSize: '14px', fontWeight: 500 }}>{data.label}</span>
      <Handle type="source" position={Position.Bottom} style={{ background: 'var(--text-secondary)' }} />
    </div>
  );
};

const nodeTypes = { custom: CustomNode };

const layoutNodesAndEdges = (dagNodes, dagEdges = []) => {
  // Simple rank-based layout
  const inDegree = {};
  const graph = {};
  const nodesMap = {};
  
  dagNodes.forEach(n => {
    inDegree[n.node_id] = 0;
    graph[n.node_id] = [];
    nodesMap[n.node_id] = n;
  });

  dagEdges.forEach(([u, v]) => {
    if (graph[u]) graph[u].push(v);
    if (inDegree[v] !== undefined) inDegree[v] += 1;
  });
  
  const queue = dagNodes.filter(n => inDegree[n.node_id] === 0).map(n => n.node_id);
  const layers = {};
  queue.forEach(id => layers[id] = 0);
  
  while (queue.length > 0) {
    const cur = queue.shift();
    graph[cur].forEach(neighbor => {
      layers[neighbor] = Math.max(layers[neighbor] || 0, layers[cur] + 1);
      inDegree[neighbor] -= 1;
      if (inDegree[neighbor] === 0) {
        queue.push(neighbor);
      }
    });
  }

  // Handle cycles or disconnected nodes
  dagNodes.forEach(n => {
    if (layers[n.node_id] === undefined) layers[n.node_id] = 0;
  });

  // Group by layer
  const layerGroups = {};
  Object.keys(layers).forEach(id => {
    const l = layers[id];
    if (!layerGroups[l]) layerGroups[l] = [];
    layerGroups[l].push(id);
  });

  const rfNodes = [];
  const spacingX = 250;
  const spacingY = 120;

  Object.keys(layerGroups).forEach(l => {
    const ids = layerGroups[l];
    const y = parseInt(l) * spacingY;
    const startX = -((ids.length - 1) * spacingX) / 2;
    ids.forEach((id, i) => {
      rfNodes.push({
        id,
        type: 'custom',
        position: { x: startX + i * spacingX, y },
        data: { label: nodesMap[id].label, type: nodesMap[id].type, raw: nodesMap[id] }
      });
    });
  });

  const rfEdges = dagEdges.map(([source, target], i) => ({
    id: `e-${source}-${target}-${i}`,
    source,
    target,
    animated: true,
    style: { stroke: 'var(--accent-indigo)', strokeWidth: 2 }
  }));
  
  // implicit dependencies via node.depends_on if dagEdges is empty
  if (rfEdges.length === 0) {
      dagNodes.forEach(n => {
          if (n.depends_on) {
              n.depends_on.forEach(dep => {
                  rfEdges.push({
                      id: `e-${dep}-${n.node_id}`,
                      source: dep,
                      target: n.node_id,
                      animated: true,
                      style: { stroke: 'var(--accent-indigo)', strokeWidth: 2 }
                  });
              });
          }
      });
  }

  return { rfNodes, rfEdges };
};

const DAGInspector = ({ workflowId, initialDAG, onBack }) => {
  const [dag, setDag] = useState(initialDAG);
  const [loading, setLoading] = useState(!initialDAG);
  const [error, setError] = useState(null);
  
  const [nodes, setNodes] = useState([]);
  const [edges, setEdges] = useState([]);
  const [selectedNodeId, setSelectedNodeId] = useState(null);
  
  const [runContextStr, setRunContextStr] = useState('{\n  "user_query": "Test"\n}');
  const [running, setRunning] = useState(false);
  const [runResult, setRunResult] = useState(null);

  useEffect(() => {
    if (!dag && workflowId) {
      fetch(getApiUrl(`/api/workflows/${workflowId}`))
        .then(res => {
          if(!res.ok) throw new Error('Failed to fetch workflow details');
          return res.json();
        })
        .then(data => {
          setDag(data.dag_json);
          setLoading(false);
        })
        .catch(err => {
          setError(err.message);
          setLoading(false);
        });
    }
  }, [dag, workflowId]);

  useEffect(() => {
    if (dag) {
      const { rfNodes, rfEdges } = layoutNodesAndEdges(dag.nodes || [], dag.edges || []);
      setNodes(rfNodes);
      setEdges(rfEdges);
    }
  }, [dag]);

  const handleRun = async () => {
    setRunning(true);
    setRunResult(null);
    let parsedCtx = {};
    try {
      parsedCtx = JSON.parse(runContextStr);
    } catch {
      setRunResult({ error: "Invalid JSON in run context" });
      setRunning(false);
      return;
    }
    
    try {
      const res = await fetch(getApiUrl(`/api/workflows/${workflowId}/run`), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ run_context: parsedCtx })
      });
      const data = await res.json();
      setRunResult(data);
    } catch (err) {
      setRunResult({ error: err.message });
    } finally {
      setRunning(false);
    }
  };

  if (loading) {
    return <div className="skeleton" style={{ width: '100%', height: '100%', borderRadius: 0 }} />;
  }

  if (error) {
    return <GlassCard style={{ margin: '24px', borderColor: 'var(--accent-red)' }}><p>{error}</p></GlassCard>;
  }

  return (
    <div className="fade-up" style={{ display: 'flex', flexDirection: 'column', height: '100%', background: 'var(--bg-color)' }}>
      <div style={{ padding: '16px 24px', display: 'flex', alignItems: 'center', gap: '16px', borderBottom: '1px solid var(--border-color)' }}>
        <button className="ghost" onClick={onBack}>&larr; Back</button>
        <h2 style={{ margin: 0, fontSize: '18px' }}>DAG Inspector</h2>
      </div>

      <div style={{ display: 'flex', flexGrow: 1, overflow: 'hidden' }}>
        {/* Left Panel */}
        <div style={{ width: '35%', borderRight: '1px solid var(--border-color)', display: 'flex', flexDirection: 'column', overflowY: 'auto' }}>
          <div style={{ padding: '16px' }}>
            <h3 style={{ fontSize: '14px', color: 'var(--text-secondary)', textTransform: 'uppercase', marginBottom: '8px' }}>Nodes</h3>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
              {(dag?.nodes || []).map(node => {
                const configKeys = Object.keys(node.config || {});
                return (
                  <GlassCard 
                    key={node.node_id} 
                    onClick={() => setSelectedNodeId(node.node_id)}
                    style={{ 
                      padding: '12px', cursor: 'pointer', 
                      borderColor: selectedNodeId === node.node_id ? 'var(--accent-indigo)' : 'var(--border-color)'
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '8px' }}>
                      <span style={{ fontFamily: 'var(--font-heading)', fontWeight: 600 }}>{node.label}</span>
                      <span style={{ 
                        fontSize: '10px', textTransform: 'uppercase', padding: '2px 6px', borderRadius: '4px',
                        background: 'rgba(255,255,255,0.1)', color: TYPE_COLORS[node.type] || 'white'
                      }}>
                        {node.type}
                      </span>
                    </div>
                    {configKeys.length > 0 && (
                      <div className="mono" style={{ fontSize: '11px', color: 'var(--text-secondary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                        {configKeys[0]}: {String(node.config[configKeys[0]])}
                      </div>
                    )}
                  </GlassCard>
                );
              })}
            </div>
          </div>
        </div>

        {/* Right Panel */}
        <div style={{ width: '65%', position: 'relative' }}>
          <ReactFlow 
            nodes={nodes.map(n => ({...n, selected: n.id === selectedNodeId}))} 
            edges={edges} 
            nodeTypes={nodeTypes}
            onNodeClick={(_, node) => setSelectedNodeId(node.id)}
            onPaneClick={() => setSelectedNodeId(null)}
            fitView
          >
            <Background color="rgba(255,255,255,0.03)" gap={24} />
            <MiniMap 
              nodeColor="#6366f1" 
              maskColor="rgba(0,0,0,0.5)" 
              style={{ background: 'rgba(10,10,15,0.8)', borderColor: 'var(--border-color)' }}
            />
            <Controls style={{ display: 'flex', flexDirection: 'column' }} />
          </ReactFlow>

          {/* Bottom Bar overlay for run */}
          <div style={{ 
            position: 'absolute', bottom: '24px', left: '24px', right: '24px', 
            background: 'var(--surface-color)', backdropFilter: 'blur(10px)',
            border: '1px solid var(--border-color)', borderRadius: '12px', padding: '16px',
            display: 'flex', gap: '16px', alignItems: 'flex-start'
          }}>
            <div style={{ flexGrow: 1 }}>
              <label style={{ fontSize: '11px', textTransform: 'uppercase', color: 'var(--text-secondary)', marginBottom: '4px', display: 'block' }}>Run Context (JSON)</label>
              <textarea 
                value={runContextStr} 
                onChange={e => setRunContextStr(e.target.value)}
                className="mono"
                style={{
                  width: '100%', height: '60px', background: 'rgba(0,0,0,0.3)', border: '1px solid var(--border-color)',
                  color: 'var(--text-primary)', fontSize: '12px', padding: '8px', borderRadius: '6px', resize: 'none'
                }}
              />
            </div>
            <button 
              className="primary" 
              onClick={handleRun} 
              disabled={running}
              style={{ background: 'var(--accent-emerald)', alignSelf: 'center', height: '40px' }}
            >
              {running ? 'Running...' : 'Run Workflow'}
            </button>
            
            {runResult && (
              <div className="mono" style={{ 
                flexBasis: '30%', height: '60px', overflowY: 'auto', fontSize: '11px',
                background: runResult.error || runResult.status === 'failed' ? 'rgba(239, 68, 68, 0.1)' : 'rgba(16, 185, 129, 0.1)', 
                padding: '8px', borderRadius: '6px', border: `1px solid ${runResult.error || runResult.status === 'failed' ? 'var(--accent-red)' : 'var(--accent-emerald)'}`
              }}>
                {runResult.error ? `Error: ${runResult.error}` : `Status: ${runResult.status}\nDuration: ${runResult.total_duration_ms?.toFixed(2)}ms`}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default DAGInspector;
