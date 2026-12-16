import { useState } from "react";
import { OTHER_COLOR, PALETTE, won } from "../api";

/** 카테고리 비중 도넛. 상위 7개 + 나머지는 '기타'로 묶습니다. */
export function Donut({ data }) {
  const [hover, setHover] = useState(null);
  const total = data.reduce((s, d) => s + d.total, 0);
  if (!total) return <div className="empty"><b>내역이 없어요</b></div>;

  const top = data.slice(0, 7).map((d, i) => ({ ...d, color: PALETTE[i] }));
  const rest = data.slice(7).reduce((s, d) => s + d.total, 0);
  if (rest) top.push({ id: "other", name: "기타", total: rest, color: OTHER_COLOR });

  const R = 80, r = 52, C = 100;
  const gap = top.length > 1 ? 0.012 : 0; // 조각 사이 여백 (라디안)
  let a0 = -Math.PI / 2;
  const arcs = top.map((d) => {
    const sweep = (d.total / total) * Math.PI * 2;
    const s = a0 + gap, e = a0 + sweep - gap;
    a0 += sweep;
    const large = e - s > Math.PI ? 1 : 0;
    const p = (rad, ang) => `${C + rad * Math.cos(ang)} ${C + rad * Math.sin(ang)}`;
    const path = top.length === 1
      ? `M ${C} ${C - R} A ${R} ${R} 0 1 1 ${C - 0.01} ${C - R} L ${C - 0.01} ${C - r} A ${r} ${r} 0 1 0 ${C} ${C - r} Z`
      : `M ${p(R, s)} A ${R} ${R} 0 ${large} 1 ${p(R, e)} L ${p(r, e)} A ${r} ${r} 0 ${large} 0 ${p(r, s)} Z`;
    return { ...d, path };
  });
  const focus = hover ? arcs.find((a) => a.id === hover) : null;

  return (
    <div className="donut-wrap">
      <svg viewBox="0 0 200 200" width="200" height="200" role="img"
        aria-label={`카테고리 비중: ${arcs.map((a) => `${a.name} ${Math.round((a.total / total) * 100)}%`).join(", ")}`}>
        {arcs.map((a) => (
          <path key={a.id} d={a.path} fill={a.color} opacity={hover && hover !== a.id ? 0.35 : 1}
            onMouseEnter={() => setHover(a.id)} onMouseLeave={() => setHover(null)} />
        ))}
        <text x={C} y={C - 4} textAnchor="middle" fontSize="13" fill="#8b95a1" fontWeight="600">
          {focus ? focus.name : "합계"}
        </text>
        <text x={C} y={C + 16} textAnchor="middle" fontSize="15" fill="#191f28" fontWeight="800">
          {won(focus ? focus.total : total)}
        </text>
      </svg>
      <ul className="legend">
        {arcs.map((a) => (
          <li key={a.id} onMouseEnter={() => setHover(a.id)} onMouseLeave={() => setHover(null)}
            style={{ opacity: hover && hover !== a.id ? 0.5 : 1 }}>
            <span className="dot" style={{ background: a.color }} />
            <span>{a.name}</span>
            <span className="muted">{Math.round((a.total / total) * 100)}%</span>
            <span className="amt">{won(a.total)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

const INCOME_COLOR = PALETTE[0];
const EXPENSE_COLOR = PALETTE[1];

/** 월별 수입·지출 막대 (마우스를 올리면 금액) + 표 보기 */
export function TrendBars({ trend, current }) {
  const [hover, setHover] = useState(null);
  const [asTable, setAsTable] = useState(false);
  const max = Math.max(1, ...trend.flatMap((t) => [t.income, t.expense]));
  const W = 560, H = 220, top = 16, bottom = 28, left = 8;
  const plotH = H - top - bottom;
  const slot = (W - left) / trend.length;
  const bw = Math.min(22, slot / 3.2);
  const y = (v) => top + plotH - (v / max) * plotH;
  const ticks = [0.5, 1].map((f) => max * f);

  return (
    <>
      <div className="card-head">
        <div className="legend-inline">
          <span><i style={{ background: INCOME_COLOR }} />수입</span>
          <span><i style={{ background: EXPENSE_COLOR }} />지출</span>
        </div>
        <button className="btn btn-ghost btn-sm" onClick={() => setAsTable(!asTable)}>
          {asTable ? "차트로 보기" : "표로 보기"}
        </button>
      </div>
      {asTable ? (
        <table className="table">
          <thead><tr><th>월</th><th>수입</th><th>지출</th><th>차액</th></tr></thead>
          <tbody>
            {trend.map((t) => (
              <tr key={t.month}>
                <td>{t.month}</td><td>{won(t.income)}</td><td>{won(t.expense)}</td>
                <td className={t.income - t.expense < 0 ? "red" : ""}>{won(t.income - t.expense, true)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <div style={{ position: "relative" }}>
          <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="월별 수입과 지출 막대 차트">
            {ticks.map((v) => (
              <g key={v}>
                <line x1={left} x2={W} y1={y(v)} y2={y(v)} stroke="#e5e8eb" strokeDasharray="3 4" />
                <text x={W} y={y(v) - 4} textAnchor="end" fontSize="11" fill="#8b95a1">
                  {Math.round(v / 10000).toLocaleString()}만
                </text>
              </g>
            ))}
            <line x1={left} x2={W} y1={top + plotH} y2={top + plotH} stroke="#d1d6db" />
            {trend.map((t, i) => {
              const cx = left + slot * i + slot / 2;
              const bars = [[t.income, INCOME_COLOR, cx - bw - 1], [t.expense, EXPENSE_COLOR, cx + 1]];
              return (
                <g key={t.month} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}>
                  <rect x={cx - slot / 2} y={top} width={slot} height={plotH} fill={hover === i ? "#f2f4f6" : "transparent"} />
                  {bars.map(([v, color, x]) => {
                    const h = Math.max(v ? 2 : 0, (v / max) * plotH);
                    const rr = Math.min(4, h / 2, bw / 2);
                    const yy = top + plotH - h;
                    // 위쪽만 둥근 막대
                    return (
                      <path key={color} fill={color}
                        d={`M ${x} ${top + plotH} V ${yy + rr} Q ${x} ${yy} ${x + rr} ${yy} H ${x + bw - rr} Q ${x + bw} ${yy} ${x + bw} ${yy + rr} V ${top + plotH} Z`} />
                    );
                  })}
                  <text x={cx} y={H - 8} textAnchor="middle" fontSize="12"
                    fill={t.month === current ? "#191f28" : "#8b95a1"} fontWeight={t.month === current ? 800 : 500}>
                    {Number(t.month.slice(5))}월
                  </text>
                </g>
              );
            })}
          </svg>
          {hover !== null && (
            <div className="chart-tip"
              style={{ left: `${((left + slot * hover + slot / 2) / W) * 100}%`, top: `${(y(Math.max(trend[hover].income, trend[hover].expense)) / H) * 100}%` }}>
              {trend[hover].month} · 수입 {won(trend[hover].income)} · 지출 {won(trend[hover].expense)}
            </div>
          )}
        </div>
      )}
    </>
  );
}
