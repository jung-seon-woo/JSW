import { useEffect } from "react";
import { cleanMemo, koreanDay, won } from "../api";

export function Modal({ title, onClose, children }) {
  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <div className="backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={title}>
        <h3>{title}</h3>
        {children}
      </div>
    </div>
  );
}

export function Seg({ value, options, onChange }) {
  return (
    <div className="seg" role="radiogroup">
      {options.map((o) => (
        <button key={o} type="button" role="radio" aria-checked={value === o}
          className={value === o ? "on" : ""} onClick={() => onChange(o)}>
          {o}
        </button>
      ))}
    </div>
  );
}

export function Avatar({ text, color, size = 40 }) {
  return (
    <div className="avatar" aria-hidden="true"
      style={{ width: size, height: size, background: `${color}22`, color, fontSize: size * 0.36 }}>
      {text.slice(0, 1)}
    </div>
  );
}

export function TxRow({ r, catColor, onClick, showDate }) {
  const memo = cleanMemo(r.memo);
  const sub = [showDate ? koreanDay(r.date).replace(/ .요일$/, "") : null, r.memo?.includes("[자동]") ? `${r.category} · 자동` : r.category, r.account]
    .filter(Boolean);
  return (
    <button className="tx-row" onClick={() => onClick?.(r)}>
      <Avatar text={r.category} color={catColor(r.category_id)} />
      <div className="tx-mid">
        <div className="tx-title">{memo || r.category}</div>
        <div className="tx-sub">{sub.join("  ·  ")}</div>
      </div>
      <div className={`tx-amt ${r.type === "수입" ? "blue" : ""}`}>
        {r.type === "수입" ? "+" : "-"}{won(r.amount)}
      </div>
    </button>
  );
}

export function Empty({ title, children }) {
  return (
    <div className="empty">
      <b>{title}</b>
      {children}
    </div>
  );
}
