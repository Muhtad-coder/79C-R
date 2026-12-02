const { useState, useEffect, useCallback } = React;

const api = async (path, opts) => {
  const r = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  if (!r.ok) throw new Error(`${r.status} ${r.statusText}`);
  return r.json();
};

function TryBox({ threshold, onError }) {
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      setResult(await api("/api/classify", {
        method: "POST",
        body: JSON.stringify({ subject, body }),
      }));
    } catch (err) {
      onError(String(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="card">
      <h2>Try a message without sending mail</h2>
      <form onSubmit={submit}>
        <input value={subject} onChange={(e) => setSubject(e.target.value)}
               placeholder="Subject" />
        <textarea rows={5} value={body} onChange={(e) => setBody(e.target.value)}
                  placeholder="Paste the body of an email here…" />
        <button className="primary" disabled={busy}>
          {busy ? "Classifying…" : "Classify"}
        </button>
      </form>

      {result && !result.ok && <p className="err">{result.error}</p>}
      {result && result.ok && (
        <p className="verdict">
          <strong>{result.department}</strong>
          <span className="mono">confidence {result.confidence.toFixed(3)}</span>
          {result.routed ? (
            <>
              <span className="pill forwarded">would forward</span>
              {result.target && <span className="from">to {result.target}</span>}
            </>
          ) : (
            <>
              <span className="pill review">would hold for review</span>
              <span className="from">below the {threshold.toFixed(3)} threshold</span>
            </>
          )}
        </p>
      )}
    </div>
  );
}

function Row({ row, departments, onCorrect }) {
  return (
    <tr>
      <td className="hide-sm" style={{ whiteSpace: "nowrap" }}>
        {(row.received_at || "").slice(0, 22)}
      </td>
      <td className="from">{row.sender}</td>
      <td className="subj">{row.subject}</td>
      <td>
        {row.final_department || row.predicted}
        <br />
        <span className={`pill ${row.status}`}>{row.status}</span>
      </td>
      <td className="mono">{(row.confidence ?? 0).toFixed(3)}</td>
      <td>
        <select value="" onChange={(e) => e.target.value && onCorrect(row.id, e.target.value)}>
          <option value="">reassign…</option>
          {departments.map((d) => <option key={d} value={d}>{d}</option>)}
        </select>
      </td>
    </tr>
  );
}

function App() {
  const [state, setState] = useState(null);
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async (s) => {
    try {
      setState(await api(`/api/state?status=${encodeURIComponent(s ?? status)}`));
      setError("");
    } catch (err) {
      setError(String(err));
    }
  }, [status]);

  useEffect(() => { load(status); }, [status, load]);

  const check = async () => {
    setBusy(true); setNotice("");
    try {
      const r = await api("/api/check", { method: "POST" });
      setNotice(r.ok
        ? `Read ${r.read} · forwarded ${r.forwarded} · held ${r.review}`
        : "");
      if (!r.ok) setError(r.error);
      await load(status);
    } catch (err) {
      setError(String(err));
    } finally {
      setBusy(false);
    }
  };

  const correct = async (id, department) => {
    await api("/api/correct", {
      method: "POST",
      body: JSON.stringify({ message_id: id, department }),
    });
    load(status);
  };

  if (!state) {
    return <div className="wrap"><p className="empty">{error || "Loading…"}</p></div>;
  }

  const filters = [["", "All"], ["forwarded", "Forwarded"],
                   ["review", "Review queue"], ["corrected", "Corrected"]];

  return (
    <div className="wrap">
      <h1>Mail router</h1>
      <p className="sub">
        Classifier: <strong>{state.classifier}</strong> · messages below{" "}
        {state.threshold.toFixed(3)} confidence wait for review
      </p>

      <TryBox threshold={state.threshold} onError={setError} />

      <div className="bar">
        <button className="primary" onClick={check} disabled={busy}>
          {busy ? "Checking…" : "Check mail now"}
        </button>
        {filters.map(([value, label]) => (
          <button key={value} className={`chip ${status === value ? "on" : ""}`}
                  onClick={() => setStatus(value)}>{label}</button>
        ))}
        <span className="counts">
          {state.stats.total || 0} total · {state.stats.forwarded || 0} forwarded ·{" "}
          {state.stats.review || 0} awaiting review
        </span>
      </div>

      {notice && <p className="sub">{notice}</p>}
      {error && <p className="err">{error}</p>}

      {state.rows.length === 0 ? (
        <div className="empty">
          No messages yet. Send one to the shared inbox, then press “Check mail now”.
        </div>
      ) : (
        <table>
          <thead>
            <tr>
              <th className="hide-sm">Received</th>
              <th>Sender</th><th>Subject</th><th>Department</th>
              <th className="mono">Confidence</th><th>Correct</th>
            </tr>
          </thead>
          <tbody>
            {state.rows.map((row) => (
              <Row key={row.id} row={row} departments={state.departments} onCorrect={correct} />
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

ReactDOM.createRoot(document.getElementById("root")).render(<App />);
