import { useState } from "react";
import { api, parseAmount, todayStr } from "../api";
import { Modal, Seg } from "./ui";

/** 내역 추가/수정 창. tx 가 있으면 수정 모드 */
export default function TxDialog({ meta, tx, onClose, onSaved }) {
  const [type, setType] = useState(tx?.type ?? "지출");
  const [amount, setAmount] = useState(tx ? tx.amount.toLocaleString("ko-KR") : "");
  const [catId, setCatId] = useState(tx?.category_id ?? null);
  const [date, setDate] = useState(tx?.date ?? todayStr());
  const [accId, setAccId] = useState(tx?.account_id ?? meta.accounts[0]?.id);
  const [memo, setMemo] = useState(tx?.memo ?? "");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const cats = meta.categories.filter((c) => c.type === type);
  const selectedCat = cats.some((c) => c.id === catId) ? catId : cats[0]?.id;

  const setAmountText = (text) => {
    const n = parseAmount(text);
    setAmount(n ? n.toLocaleString("ko-KR") : "");
  };
  const addAmount = (v) => setAmountText(String(parseAmount(amount) + v));
  const daysAgo = (d) => {
    const t = new Date();
    t.setDate(t.getDate() - d);
    setDate(t.toLocaleDateString("sv-SE"));
  };

  async function save(e) {
    e.preventDefault();
    const n = parseAmount(amount);
    if (!n) return setError("금액을 입력해 주세요.");
    if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) return setError("날짜를 확인해 주세요.");
    if (!selectedCat || !accId) return setError("카테고리와 결제수단을 골라 주세요.");
    setBusy(true);
    try {
      const body = { date, type, amount: n, category_id: selectedCat, account_id: Number(accId), memo };
      const res = tx
        ? await api(`/transactions/${tx.id}`, { method: "PUT", body })
        : await api("/transactions", { method: "POST", body });
      onSaved(tx ? "수정했어요" : "추가했어요", res.budget_warning);
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  async function remove() {
    if (!confirm("이 내역을 삭제할까요?")) return;
    setBusy(true);
    try {
      await api(`/transactions/${tx.id}`, { method: "DELETE" });
      onSaved("삭제했어요");
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  return (
    <Modal title={tx ? "내역 수정" : "내역 추가"} onClose={onClose}>
      <form onSubmit={save}>
        <Seg value={type} options={["지출", "수입"]} onChange={setType} />

        <div className="field-label">금액</div>
        <input className="input amount-input" inputMode="numeric" placeholder="얼마인가요?" autoFocus
          value={amount} onChange={(e) => setAmountText(e.target.value)} aria-label="금액" />
        <div className="quick">
          {[["+1천", 1000], ["+1만", 10000], ["+5만", 50000], ["+10만", 100000]].map(([l, v]) => (
            <button type="button" key={l} className="btn btn-gray btn-sm" onClick={() => addAmount(v)}>{l}</button>
          ))}
          <span style={{ flex: 1 }} />
          <button type="button" className="btn btn-gray btn-sm" onClick={() => setAmount("")}>지우기</button>
        </div>

        <div className="field-label">카테고리</div>
        <div className="cat-grid">
          {cats.map((c) => (
            <button type="button" key={c.id} className={`chip ${c.id === selectedCat ? "on" : ""}`}
              aria-pressed={c.id === selectedCat} onClick={() => setCatId(c.id)}>
              {c.name}
            </button>
          ))}
        </div>

        <div className="field-label">날짜</div>
        <div style={{ display: "flex", gap: 6 }}>
          <input className="input" type="date" value={date} onChange={(e) => setDate(e.target.value)} aria-label="날짜" />
          <button type="button" className="btn btn-gray" onClick={() => daysAgo(0)}>오늘</button>
          <button type="button" className="btn btn-gray" onClick={() => daysAgo(1)}>어제</button>
        </div>

        <div className="field-label">결제수단</div>
        <select className="select" value={accId} onChange={(e) => setAccId(Number(e.target.value))} aria-label="결제수단">
          {meta.accounts.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
        </select>

        <div className="field-label">메모</div>
        <input className="input" placeholder="어디에 썼나요? (선택)" value={memo}
          onChange={(e) => setMemo(e.target.value)} maxLength={100} aria-label="메모" />

        {error && <div className="error">{error}</div>}
        <div className="modal-actions">
          {tx && <button type="button" className="btn btn-danger" onClick={remove} disabled={busy}>삭제</button>}
          <span className="grow" />
          <button type="button" className="btn btn-gray" onClick={onClose}>취소</button>
          <button className="btn btn-blue" disabled={busy}>저장</button>
        </div>
      </form>
    </Modal>
  );
}
