// 백엔드(FastAPI) 호출과 자주 쓰는 계산 함수 모음

export async function api(path, { method = "GET", body, form } = {}) {
  const opts = { method, headers: {} };
  if (form) {
    opts.body = form;
  } else if (body !== undefined) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  const res = await fetch(`/api${path}`, opts);
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    let msg = data?.detail ?? `요청에 실패했어요 (${res.status})`;
    if (Array.isArray(msg)) msg = "입력값을 확인해 주세요.";
    throw new Error(msg);
  }
  return data;
}

export function qs(params) {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== "") p.set(k, v);
  }
  const s = p.toString();
  return s ? `?${s}` : "";
}

export const won = (n, sign = false) => {
  const s = `${Math.abs(n).toLocaleString("ko-KR")}원`;
  if (!sign) return n < 0 ? `-${s}` : s;
  return n > 0 ? `+${s}` : n < 0 ? `-${s}` : s;
};

export const thisMonth = () => new Date().toLocaleDateString("sv-SE").slice(0, 7);
export const todayStr = () => new Date().toLocaleDateString("sv-SE");

export function shiftMonth(month, delta) {
  const [y, m] = month.split("-").map(Number);
  const k = y * 12 + (m - 1) + delta;
  return `${String(Math.floor(k / 12)).padStart(4, "0")}-${String((k % 12) + 1).padStart(2, "0")}`;
}

export function monthEnd(month) {
  const [y, m] = month.split("-").map(Number);
  const last = new Date(y, m, 0).getDate();
  return `${month}-${String(last).padStart(2, "0")}`;
}

export const monthLabel = (month) => `${Number(month.slice(0, 4))}년 ${Number(month.slice(5))}월`;

export function koreanDay(dateStr) {
  const d = new Date(`${dateStr}T00:00:00`);
  const days = ["일", "월", "화", "수", "목", "금", "토"];
  return `${d.getMonth() + 1}월 ${d.getDate()}일 ${days[d.getDay()]}요일`;
}

export const cleanMemo = (memo) => (memo || "").replace(" [자동]", "").trim();

// 카테고리 색: 검증된 8색 팔레트를 카테고리 id 순서대로 고정 배정 (순위가 바뀌어도 색은 그대로)
export const PALETTE = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"];
export const OTHER_COLOR = "#a3acb6";

export function makeCatColor(categories) {
  const map = new Map();
  ["지출", "수입"].forEach((type) => {
    categories
      .filter((c) => c.type === type)
      .forEach((c, i) => map.set(c.id, PALETTE[i % PALETTE.length]));
  });
  return (id) => map.get(id) ?? OTHER_COLOR;
}

export function parseAmount(text) {
  const n = Number(String(text).replace(/[^\d]/g, ""));
  return Number.isFinite(n) ? n : 0;
}
