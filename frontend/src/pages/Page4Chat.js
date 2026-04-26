import { useState, useEffect, useRef } from 'react';
import { api } from '../api/client';
import { SimpleBarChart, SimpleScatter, HeatmapChart } from '../components/Charts';
import { MessageSquare, AlertCircle, Send, Sparkles, ArrowRight } from 'lucide-react';

const SUGGESTIONS = [
  'What is the average value of numeric columns?',
  'Show correlation matrix',
  'Show top 10 rows',
  'How many missing values are there?',
  'Plot distribution of the first column',
  'Describe the dataset statistics',
];

function renderMarkdown(text) {
  return text
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/`(.+?)`/g, '<code style="background:var(--bg);padding:2px 6px;border-radius:4px;font-size:12px;color:var(--accent2)">$1</code>')
    .replace(/\n/g, '<br/>');
}

export default function Page4Chat({ dataset, onNav }) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [columns, setColumns] = useState(null);
  const chatRef = useRef();

  const fid = dataset?.file_id;

  useEffect(() => {
    if (!fid) return;
    api.getChatColumns(fid).then(d => {
      setColumns(d);
      setMessages([{
        role: 'assistant',
        content: `Hello! I'm your AI Dataset Assistant.\n\n**Dataset loaded:** ${dataset.filename}\n**Columns detected:** ${d.columns.slice(0, 8).join(', ')}${d.columns.length > 8 ? '…' : ''}\n\nAsk me anything about your data!`,
        data: null
      }]);
    });
  }, [fid]);

  useEffect(() => {
    if (chatRef.current) {
      chatRef.current.scrollTop = chatRef.current.scrollHeight;
    }
  }, [messages]);

  const sendMessage = async (text) => {
    if (!text.trim() || !fid || loading) return;
    const userMsg = { role: 'user', content: text };
    setMessages(prev => [...prev, userMsg]);
    setInput('');
    setLoading(true);
    try {
      const history = messages.map(m => ({ role: m.role, content: m.content }));
      const result = await api.sendChat(fid, history, text);
      setMessages(prev => [...prev, { role: 'assistant', content: result.text || 'Analysis complete.', data: result }]);
    } catch (e) {
      setMessages(prev => [...prev, { role: 'assistant', content: 'Error processing your request. Please try again.', data: null }]);
    }
    setLoading(false);
  };

  const handleKey = (e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage(input); } };

  if (!dataset) return <div className="card"><p style={{ color: 'var(--text2)' }}>Please upload a dataset first.</p></div>;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: 'calc(100vh - 100px)' }}>
      <div className="page-header flex-between" style={{ flexShrink: 0 }}>
        <div>
          <h1 className="page-title flex gap-12"><MessageSquare className="sidebar-icon" size={32} /> AI Dataset Assistant</h1>
          <p className="page-sub">Ask questions about your dataset and receive intelligent analysis.</p>
        </div>
        <button className="btn btn-primary flex gap-8" onClick={() => onNav(5)}>Explorer <ArrowRight size={18} /></button>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '240px 1fr', gap: 16, flex: 1, minHeight: 0 }}>
        {/* Sidebar */}
        <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 8, overflow: 'auto' }}>
          <div className="section-title" style={{ fontSize: 13 }}>Suggested Questions</div>
          {SUGGESTIONS.map((s, i) => (
            <button key={i} className="btn btn-secondary" style={{ fontSize: 12, textAlign: 'left', padding: '8px 12px', lineHeight: 1.4 }} onClick={() => sendMessage(s)}>
              {s}
            </button>
          ))}
          {columns && (
            <div className="mt-8">
              <div className="section-title" style={{ fontSize: 12 }}>Columns</div>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4 }}>
                {columns.columns.map(c => (
                  <span key={c} className="badge badge-blue" style={{ fontSize: 10, cursor: 'pointer' }} onClick={() => setInput(prev => prev + c + ' ')}>
                    {c}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Chat window */}
        <div style={{ display: 'flex', flexDirection: 'column', minHeight: 0 }}>
          <div ref={chatRef} style={{ flex: 1, overflowY: 'auto', padding: '8px', display: 'flex', flexDirection: 'column', gap: 4 }}>
            {messages.map((msg, i) => (
              <div key={i}>
                <div className={`chat-row${msg.role === 'user' ? ' user' : ''}`}>
                  <div className={`chat-avatar ${msg.role}`}>{msg.role === 'user' ? '👤' : '🤖'}</div>
                  <div className={`chat-bubble ${msg.role === 'user' ? 'chat-user' : 'chat-ai'}`}>
                    <div dangerouslySetInnerHTML={{ __html: renderMarkdown(msg.content) }} />
                  </div>
                </div>
                {msg.data && msg.data.table && (
                  <div style={{ marginLeft: 44, marginBottom: 8 }}>
                    <div className="data-table-wrap">
                      <table className="data-table">
                        <thead><tr>{msg.data.table.columns.map(c => <th key={c}>{c}</th>)}</tr></thead>
                        <tbody>
                          {msg.data.table.rows.map((row, ri) => (
                            <tr key={ri}>{row.map((cell, ci) => <td key={ci}>{cell}</td>)}</tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}
                {msg.data && msg.data.chart && (
                  <div style={{ marginLeft: 44, marginBottom: 8 }}>
                    <div className="card-sm">
                      {msg.data.chart.type === 'bar' && (
                        <SimpleBarChart data={{ labels: msg.data.chart.data.labels, values: msg.data.chart.data.values }} height={220} />
                      )}
                      {msg.data.chart.type === 'heatmap' && (
                        <HeatmapChart matrix={msg.data.chart.data.matrix.flat().map
                          ? (() => {
                            const cols = msg.data.chart.data.cols;
                            const m = msg.data.chart.data.matrix;
                            return cols.flatMap((row, i) => cols.map((col, j) => ({ y: row, x: col, value: m[i][j] })));
                          })()
                          : []}
                          columns={msg.data.chart.data.cols}
                        />
                      )}
                    </div>
                  </div>
                )}
              </div>
            ))}
            {loading && (
              <div className="chat-row">
                <div className="chat-avatar ai">🤖</div>
                <div className="chat-bubble chat-ai" style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
                  <div style={{ width: 6, height: 6, borderRadius: '50%', background: 'var(--accent)', animation: 'pulse 1s infinite' }} />
                  <div style={{ width: 6, height: 6, borderRadius: '50%', background: 'var(--accent)', animation: 'pulse 1s 0.2s infinite' }} />
                  <div style={{ width: 6, height: 6, borderRadius: '50%', background: 'var(--accent)', animation: 'pulse 1s 0.4s infinite' }} />
                  <span style={{ marginLeft: 4, fontSize: 13, color: 'var(--text2)' }}>Analyzing…</span>
                </div>
              </div>
            )}
          </div>

          <div className="card" style={{ flexShrink: 0, display: 'flex', gap: 12, padding: 12 }}>
            <textarea
              className="input"
              style={{ resize: 'none', height: 48, lineHeight: 1.6 }}
              placeholder="Ask anything about your dataset…"
              value={input}
              onChange={e => setInput(e.target.value)}
              onKeyDown={handleKey}
            />
            <button className="btn btn-primary" style={{ flexShrink: 0, height: 48 }} onClick={() => sendMessage(input)} disabled={loading || !input.trim()}>
              Send ↑
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
