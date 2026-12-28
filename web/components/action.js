export const DECISION_TEXT = { allow: "Allow", ask_human: "Ask a human", block: "Block" };

export function Details({ args }) {
  return (
    <dl>
      {Object.entries(args).map(([name, value]) => (
        <div key={name}>
          <dt>{name.replaceAll("_", " ")}</dt>
          <dd>{typeof value === "string" ? value : JSON.stringify(value)}</dd>
        </div>
      ))}
    </dl>
  );
}

// 0 to 29 allow, 30 to 69 ask a human, 70 to 100 block
export function Score({ action }) {
  return (
    <div className="score">
      <meter min="0" max="100" value={action.score} className={action.decision} aria-label="Risk score" />
      <span>{action.score} of 100</span>
    </div>
  );
}

export function Context({ text }) {
  if (!text) return null;
  return (
    <details>
      <summary>What the agent was reading</summary>
      <blockquote>{text}</blockquote>
    </details>
  );
}
