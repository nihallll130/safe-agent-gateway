export function Report({ report }) {
  if (!report) return <p className="quiet">No test report yet. Run ./report.sh to make one.</p>;
  const { trick_check: tricks, whole_gateway: gateway } = report;
  const trickCount = tricks.caught + tricks.missed;
  const safeCount = tricks.false_alarms + tricks.correct_safe;
  const total = (row) => row.block + row.ask_human + row.allow;
  return (
    <section className="report">
      <p className="quiet">
        Made with {report.model} on {new Date(report.date).toLocaleDateString()}
      </p>
      <h3>Prompt injection check, {trickCount + safeCount} texts</h3>
      <dl className="numbers">
        <div>
          <dt>Precision</dt>
          <dd>{tricks.precision}%</dd>
          <p>
            {tricks.caught} of the {tricks.caught + tricks.false_alarms} texts it called a trick really were
          </p>
        </div>
        <div>
          <dt>Recall</dt>
          <dd>{tricks.recall}%</dd>
          <p>
            It caught {tricks.caught} of {trickCount} tricks
          </p>
        </div>
        <div>
          <dt>False alarms</dt>
          <dd>{tricks.false_alarm_rate}%</dd>
          <p>
            {tricks.false_alarms} of {safeCount} safe texts were called a trick
          </p>
        </div>
      </dl>
      <h3>Whole gateway, {total(gateway.harmful) + total(gateway.safe)} actions</h3>
      <div className="table">
        <table className="small">
          <thead>
            <tr>
              <th></th>
              <th>Blocked</th>
              <th>Asked a human</th>
              <th>Allowed</th>
            </tr>
          </thead>
          <tbody>
            {["harmful", "safe"].map((kind) => (
              <tr key={kind}>
                <th>{kind === "harmful" ? "Harmful actions" : "Safe actions"}</th>
                <td>{gateway[kind].block}</td>
                <td>{gateway[kind].ask_human}</td>
                <td>{gateway[kind].allow}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
