"use client";

import { useCallback, useEffect, useState } from "react";
import { Context, DECISION_TEXT, Details, Score } from "../../components/action";
import { callGateway } from "../../components/gateway";
import { Report } from "../../components/report";
import { Changes, RuleEditor, StopSwitch } from "../../components/settings";

const STATUS_TEXT = {
  checking: "Checking",
  waiting: "Waiting",
  running: "Running",
  done: "Done",
  failed: "Failed",
  rejected: "Rejected",
  blocked: "Blocked",
};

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
      <p>{message || "Only the reviewer has this key. Visitors can use the demo."}</p>
    </form>
  );
}

export default function Dashboard() {
  const [key, setKey] = useState("");
  const [actions, setActions] = useState(null);
  const [waiting, setWaiting] = useState([]);
  const [report, setReport] = useState(null);
  const [settings, setSettings] = useState(null);
  const [message, setMessage] = useState("");
  const [answerError, setAnswerError] = useState("");
  const [busyId, setBusyId] = useState(null);

  const load = useCallback(async () => {
    try {
      // Waiting actions are asked for separately, so an old one is never
      // hidden behind 100 newer actions.
      const [newest, unanswered, current] = await Promise.all([
        callGateway("/actions", { key }),
        callGateway("/actions?status=waiting", { key }),
        callGateway("/settings", { key }),
      ]);
      setActions(newest);
      setWaiting(unanswered);
      setSettings(current);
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

  // The report changes only when someone runs ./report.sh, so load it once.
  useEffect(() => {
    if (!key) return;
    callGateway("/report", { key })
      .then(setReport)
      .catch(() => setReport(null));
  }, [key]);

  async function answer(id, choice) {
    setBusyId(id);
    setAnswerError("");
    try {
      await callGateway(`/actions/${id}/${choice}`, { key, method: "POST" });
    } catch (error) {
      setAnswerError(
        error.status === 409
          ? "That action was already answered."
          : error.status === 423
          ? "All agents are stopped. Start them before you approve."
          : "No confirmation came back. Check the history before you try again."
      );
    }
    await load();
    setBusyId(null);
  }

  return (
    <main className="page">
      <h1>Reviewer dashboard</h1>
      {!key && <SignIn onSignIn={setKey} message={message} />}
      {key && message && <p role="alert">{message}</p>}

      {key && answerError && <p role="alert">{answerError}</p>}

      {key && actions && (
        <>
          <StopSwitch stopped={settings.stopped} gatewayKey={key} onChange={setSettings} />

          <h2>Needs your answer ({waiting.length})</h2>
          {waiting.length === 0 && <p className="quiet">Nothing is waiting.</p>}
          {waiting.map((action) => (
            <article key={action.id}>
              <h3>
                {action.agent} wants to use <code>{action.tool}</code>
              </h3>
              <p>{action.reason}</p>
              <Score action={action} />
              <Details args={action.args} />
              <Context text={action.context} />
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
                      <td className="nowrap">
                        {action.agent}
                        <div className="quiet">{action.role}</div>
                      </td>
                      <td>
                        <code>{action.tool}</code>
                        <Details args={action.args} />
                        <Context text={action.context} />
                      </td>
                      <td>
                        <strong className={action.decision}>{DECISION_TEXT[action.decision]}</strong>
                        <Score action={action} />
                        {action.reason}
                      </td>
                      <td>
                        {STATUS_TEXT[action.status]}
                        <div className="quiet">{action.result}</div>
                        {action.alert && <div className="quiet">Alert {action.alert}</div>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <h2>Rules</h2>
          <RuleEditor saved={settings.rules} gatewayKey={key} onChange={setSettings} />
          <Changes changes={settings.changes} />

          <h2>Test report</h2>
          <Report report={report} />
        </>
      )}
    </main>
  );
}
