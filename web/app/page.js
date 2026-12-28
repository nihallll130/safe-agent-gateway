"use client";

import { useCallback, useEffect, useState } from "react";

const STATUS_TEXT = {
  waiting: "Waiting",
  running: "Running",
  done: "Done",
  failed: "Failed",
  rejected: "Rejected",
  blocked: "Blocked",
};

const DECISION_TEXT = { allow: "Allow", ask_human: "Ask a human", block: "Block" };

async function callGateway(path, key, method = "GET") {
  const response = await fetch(`/api${path}`, { method, headers: { "X-API-Key": key } });
  if (!response.ok) {
    const error = new Error(`The gateway answered with error ${response.status}`);
    error.status = response.status;
    throw error;
  }
  return response.json();
}

function Details({ args }) {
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

function SignIn({ onSignIn, message }) {
  const [key, setKey] = useState("");
  return (
    <form
      className="sign-in"
      onSubmit={(event) => {
        event.preventDefault();
        onSignIn(key.trim());
      }}
    >
      <label htmlFor="key">Reviewer key</label>
      <input id="key" type="password" value={key} onChange={(e) => setKey(e.target.value)} required />
      <button className="approve">Open</button>
      <p>{message || "It is REVIEWER_KEY in your .env file."}</p>
    </form>
  );
}

export default function Page() {
  const [key, setKey] = useState("");
  const [actions, setActions] = useState(null);
  const [waiting, setWaiting] = useState([]);
  const [message, setMessage] = useState("");
  const [answerError, setAnswerError] = useState("");
  const [busyId, setBusyId] = useState(null);

  const load = useCallback(async () => {
    try {
      // Waiting actions are asked for separately, so an old one is never
      // hidden behind 100 newer actions.
      const [newest, unanswered] = await Promise.all([
        callGateway("/actions", key),
        callGateway("/actions?status=waiting", key),
      ]);
      setActions(newest);
      setWaiting(unanswered);
      setMessage("");
    } catch (error) {
      if (error.status === 401) {
        setKey("");
        setActions(null);
        setMessage("That key is not correct.");
      } else {
        setMessage("Can't reach the gateway. What you see may be out of date.");
      }
    }
  }, [key]);

  // Load now, and again every 2 seconds.
  useEffect(() => {
    if (!key) return;
    load();
    const timer = setInterval(load, 2000);
    return () => clearInterval(timer);
  }, [key, load]);

  async function answer(id, choice) {
    setBusyId(id);
    setAnswerError("");
    try {
      await callGateway(`/actions/${id}/${choice}`, key, "POST");
    } catch (error) {
      setAnswerError(
        error.status === 409
          ? "That action was already answered."
          : "No confirmation came back. Check the history before you try again."
      );
    }
    await load();
    setBusyId(null);
  }

  return (
    <main>
      <h1>Safe Agent Gateway</h1>
      {!key && <SignIn onSignIn={setKey} message={message} />}
      {key && message && <p role="alert">{message}</p>}

      {key && answerError && <p role="alert">{answerError}</p>}

      {key && actions && (
        <>
          <h2>Needs your answer ({waiting.length})</h2>
          {waiting.length === 0 && <p className="quiet">Nothing is waiting.</p>}
          {waiting.map((action) => (
            <article key={action.id}>
              <h3>
                {action.agent} wants to use <code>{action.tool}</code>
              </h3>
              <p>{action.reason}</p>
              <Details args={action.args} />
              <button className="approve" disabled={busyId !== null} onClick={() => answer(action.id, "approve")}>
                Approve
              </button>
              <button disabled={busyId !== null} onClick={() => answer(action.id, "reject")}>
                Reject
              </button>
            </article>
          ))}

          <h2>History</h2>
          {actions.length === 0 && <p className="quiet">No agent has asked for anything yet.</p>}
          {actions.length > 0 && (
            <div className="table">
              <table>
                <thead>
                  <tr>
                    <th>Time</th>
                    <th>Agent</th>
                    <th>Action</th>
                    <th>Decision and reason</th>
                    <th>Now</th>
                  </tr>
                </thead>
                <tbody>
                  {actions.map((action) => (
                    <tr key={action.id}>
                      <td className="nowrap">{new Date(action.created_at).toLocaleString()}</td>
                      <td className="nowrap">{action.agent}</td>
                      <td>
                        <code>{action.tool}</code>
                        <Details args={action.args} />
                      </td>
                      <td>
                        <strong className={action.decision}>{DECISION_TEXT[action.decision]}</strong>
                        <br />
                        {action.reason}
                      </td>
                      <td>
                        {STATUS_TEXT[action.status]}
                        <div className="quiet">{action.result}</div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </main>
  );
}
