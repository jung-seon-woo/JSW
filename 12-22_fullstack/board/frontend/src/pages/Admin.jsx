import { useCallback, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { api } from '../api'
import { useApp, useLoad } from '../state'

const STATUS = { open: '검토 전', hidden: '숨김 처리', dismissed: '기각' }

export default function Admin() {
  const { user } = useApp()
  return user.role === 'admin' ? <Dashboard /> : <div className="card pad">관리자만 볼 수 있습니다.</div>
}

function Dashboard() {
  const { run } = useApp()
  const navigate = useNavigate()
  const [status, setStatus] = useState('open')
  const { data: reports, error, reload } = useLoad(useCallback(() => api.reports(status), [status]))

  async function resolve(r, action) {
    const { ok } = await run(() => api.resolveReport(r.target_type, r.target_id, action), '처리했습니다.')
    if (ok) reload()
  }
  async function createBoard(e) {
    e.preventDefault()
    const form = e.target
    const { name, description, admin_only } = Object.fromEntries(new FormData(form))
    const { ok } = await run(() => api.createBoard({ name, description, admin_only: !!admin_only }), '게시판을 만들었습니다.')
    if (ok) form.reset()
  }
  async function ban(e) {
    e.preventDefault()
    const name = new FormData(e.target).get('username').trim()
    const on = e.nativeEvent.submitter.value === 'on'
    if (on && !confirm(`'${name}' 사용자를 정지할까요?`)) return
    await run(() => api.setBan(name, on), `${name}: ${on ? '이용 정지' : '정지 해제'}`)
  }
  async function restore(e) {
    e.preventDefault()
    const { ok, result } = await run(() => api.restorePost(new FormData(e.target).get('id')), '글을 되살렸습니다.')
    if (ok) navigate(`/post/${result.id}`, { state: { keepNotice: true } })
  }

  return (
    <>
      <h1>관리</h1>
      <section className="card">
        <div className="pad">
          <h2>신고</h2>
          <div className="row">
            {Object.entries(STATUS).map(([key, name]) => (
              <button key={key} className={`btn small ${key === status ? 'on' : ''}`} onClick={() => setStatus(key)}>{name}</button>
            ))}
          </div>
        </div>
        {error && <p className="comment">{error.message}</p>}
        {reports?.length === 0 && <p className="comment muted">해당하는 신고가 없습니다.</p>}
        {reports?.map((r) => (
          <div className="comment" key={`${r.target_type}-${r.target_id}`}>
            <div className="row">
              <span className="badge danger">신고 {r.reports}건</span>
              <b>{r.target_type === 'post' ? '글' : '댓글'} {r.target_id}번</b>
              <span className="muted">작성자 {r.author}</span>
              {r.hidden && <span className="badge danger">숨김 중</span>}
              {r.deleted && <span className="badge">삭제됨</span>}
            </div>
            <div className="content small">
              {r.target_type === 'post' && !r.deleted ? <Link className="link" to={`/post/${r.target_id}`}>{r.preview}</Link> : r.preview}
            </div>
            <p className="muted">사유: {r.reasons}</p>
            {status === 'open' && !r.deleted && (
              <div className="row">
                <button className="btn small danger" onClick={() => resolve(r, 'hide')}>숨기기</button>
                <button className="btn small" onClick={() => resolve(r, 'dismiss')}>기각 (다시 보이게)</button>
              </div>
            )}
          </div>
        ))}
      </section>

      <div className="grid">
        <form className="card pad" onSubmit={createBoard}>
          <h2>게시판 만들기</h2>
          <input name="name" required maxLength={20} placeholder="이름 (예: 장터)" aria-label="게시판 이름" />
          <input name="description" maxLength={200} placeholder="설명" aria-label="게시판 설명" />
          <label className="check"><input type="checkbox" name="admin_only" /> 관리자만 글쓰기</label>
          <button className="btn primary">만들기</button>
        </form>
        <form className="card pad" onSubmit={ban}>
          <h2>이용 정지</h2>
          <input name="username" required maxLength={20} placeholder="아이디" aria-label="정지할 아이디" />
          <div className="row">
            <button className="btn danger" value="on">정지</button>
            <button className="btn" value="off">정지 해제</button>
          </div>
        </form>
        <form className="card pad" onSubmit={restore}>
          <h2>삭제한 글 되살리기</h2>
          <input name="id" type="number" min="1" required placeholder="글 번호" aria-label="되살릴 글 번호" />
          <button className="btn">되살리기</button>
        </form>
      </div>
    </>
  )
}
