const urgencyClassMap = {
  Critical: "urgency-critical",
  Urgent: "urgency-urgent",
  Standard: "urgency-standard",
};

export default function TriagePanel({ triage, partialText, onRequestTriage, busy }) {
  const urgency = triage?.urgency_level || "Standard";
  const urgencyClass = urgencyClassMap[urgency] || urgencyClassMap.Standard;

  return (
    <div className="triage-panel">
      <div className="triage-header">
        <h3>Live Triage Result</h3>
        <button className="request-button" onClick={onRequestTriage} disabled={busy}>
          {busy ? "Analyzing..." : "Run Triage"}
        </button>
      </div>

      <div className={`urgency-badge ${urgencyClass}`}>{urgency}</div>

      <div className="triage-section">
        <h4>Reasoning</h4>
        <p>{triage?.reasoning || partialText || "Waiting for model response..."}</p>
      </div>

      <div className="triage-section">
        <h4>Suggested Immediate Actions</h4>
        {triage?.suggested_immediate_actions?.length ? (
          <ul>
            {triage.suggested_immediate_actions.map((action, index) => (
              <li key={`${action}-${index}`}>{action}</li>
            ))}
          </ul>
        ) : (
          <p>No actions generated yet.</p>
        )}
      </div>
    </div>
  );
}
