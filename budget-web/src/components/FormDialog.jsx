import { useState } from "react";
import { Modal } from "./ui";

/**
 * 간단한 입력 창.
 * fields: [{ key, label, type: "text"|"number"|"select", options: [{value,label}], initial, placeholder }]
 * onSubmit(values) 가 에러를 던지면 메시지를 보여 줍니다.
 */
export default function FormDialog({ title, fields, onSubmit, onDelete, onClose, okText = "저장" }) {
  const [values, setValues] = useState(() =>
    Object.fromEntries(fields.map((f) => [f.key, f.initial ?? (f.type === "select" ? f.options[0]?.value : "")])),
  );
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(fn) {
    setBusy(true);
    setError("");
    try {
      await fn();
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  return (
    <Modal title={title} onClose={onClose}>
      <form onSubmit={(e) => { e.preventDefault(); run(() => onSubmit(values)); }}>
        {fields.map((f, i) => (
          <div key={f.key}>
            <div className="field-label">{f.label}</div>
            {f.type === "select" ? (
              <select className="select" value={values[f.key]} aria-label={f.label}
                onChange={(e) => setValues({ ...values, [f.key]: e.target.value })}>
                {f.options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
              </select>
            ) : (
              <input className="input" autoFocus={i === 0} placeholder={f.placeholder} aria-label={f.label}
                inputMode={f.type === "number" ? "numeric" : undefined}
                value={values[f.key]} onChange={(e) => setValues({ ...values, [f.key]: e.target.value })} />
            )}
          </div>
        ))}
        {error && <div className="error">{error}</div>}
        <div className="modal-actions">
          {onDelete && (
            <button type="button" className="btn btn-danger" disabled={busy}
              onClick={() => confirm("삭제할까요?") && run(onDelete)}>삭제</button>
          )}
          <span className="grow" />
          <button type="button" className="btn btn-gray" onClick={onClose}>취소</button>
          <button className="btn btn-blue" disabled={busy}>{okText}</button>
        </div>
      </form>
    </Modal>
  );
}
