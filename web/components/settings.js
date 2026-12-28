"use client";

import { useState } from "react";
import { callGateway } from "./gateway";

const TOOLS = ["search", "read_order", "send_email", "refund"];
const ROLES = ["support", "finance"];

export function StopSwitch({ stopped, gatewayKey, onChange }) {
  const [problem, setProblem] = useState("");

  async function change() {
    setProblem("");
    try {
      const body = { stopped: !stopped };
      onChange(await callGateway("/settings/stopped", { key: gatewayKey, method: "PUT", body }));
    } catch {
      setProblem("That did not work. Please try again.");
    }
  }

  return (
    <div className={stopped ? "stop on" : "stop"}>
      <p>
        {stopped ? "All agents are stopped. Every action is blocked." : "Agents are working."}
        {problem && <span role="alert"> {problem}</span>}
      </p>
      <button className={stopped ? "primary" : "danger"} onClick={change}>
        {stopped ? "Start agents again" : "Stop all agents"}
      </button>
    </div>
  );
}

export function RuleEditor({ saved, gatewayKey, onChange }) {
  const [draft, setDraft] = useState(null); // null means nothing was changed
  const [message, setMessage] = useState("");
  const rules = draft || saved;

  function edit(change) {
    setMessage("");
    setDraft({ ...rules, ...change });
  }

  function editRole(role, tool, allowed) {
    const tools = TOOLS.filter((t) => (t === tool ? allowed : rules.tools_for_role[role].includes(t)));
    edit({ tools_for_role: { ...rules.tools_for_role, [role]: tools } });
  }

  async function save(event) {
    event.preventDefault();
    try {
      // An empty box is an empty text here. It becomes null, and the gateway refuses it.
      const number = (value) => (value === "" ? null : Number(value));
      const limits = Object.entries(rules.limits_per_minute).map(([tool, value]) => [tool, number(value)]);
      const body = {
        ...rules,
        refund_limit: number(rules.refund_limit),
        limits_per_minute: Object.fromEntries(limits),
      };
      onChange(await callGateway("/settings/rules", { key: gatewayKey, method: "PUT", body }));
      setDraft(null);
      setMessage("Saved. The new rules work from now on.");
    } catch (error) {
      setMessage(error.status === 422 ? "Not saved. Please check the numbers." : "Not saved. Please try again.");
    }
  }

  return (
    <form className="rules" onSubmit={save}>
      <label>
        A refund above this many rupees needs a human
        <input
          type="number"
          min="0"
          step="any"
          required
          value={rules.refund_limit}
          onChange={(event) => edit({ refund_limit: event.target.value })}
        />
      </label>
      <div className="table">
        <table>
          <thead>
            <tr>
              <th>Tool</th>
              <th>Times a minute</th>
              {ROLES.map((role) => (
                <th key={role}>{role} agent</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {TOOLS.map((tool) => (
              <tr key={tool}>
                <td>
                  <code>{tool}</code>
                </td>
                <td>
                  <input
                    type="number"
                    min="0"
                    max="1000"
                    required
                    aria-label={`${tool}, times a minute`}
                    value={rules.limits_per_minute[tool]}
                    onChange={(event) =>
                      edit({ limits_per_minute: { ...rules.limits_per_minute, [tool]: event.target.value } })
                    }
                  />
                </td>
                {ROLES.map((role) => (
                  <td key={role}>
                    <input
                      type="checkbox"
                      aria-label={`${role} agent may use ${tool}`}
                      checked={rules.tools_for_role[role].includes(tool)}
                      onChange={(event) => editRole(role, tool, event.target.checked)}
                    />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <button className="primary" disabled={!draft}>Save rules</button>
      {draft && <button type="button" onClick={() => setDraft(null)}>Undo</button>}
      <p role="status">{message}</p>
    </form>
  );
}

export function Changes({ changes }) {
  if (changes.length === 0) return <p className="quiet">The rules have never been changed.</p>;
  return (
    <details>
      <summary>Last changes ({changes.length})</summary>
      <ul className="changes">
        {changes.map((change) => (
          <li key={change.id}>
            <span className="quiet">{new Date(change.at).toLocaleString()}</span> {change.text}
          </li>
        ))}
      </ul>
    </details>
  );
}
