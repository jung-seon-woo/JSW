import { useCallback, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { api } from '../api'
import { useApp, useLoad } from '../state'

/** 같은 브라우저 탭에서는 글마다 조회수를 한 번만 올린다. */
async function countViewOnce(id) {
  const seen = JSON.parse(sessionStorage.getItem('seen') ?? '[]')
  if (seen.includes(id)) return
  sessionStorage.setItem('seen', JSON.stringify([...seen, id].slice(-200)))
  await api.addView(id).catch(() => {}) // 조회수는 실패해도 글은 보여준다
}

export default function PostView() {
  const { id } = useParams()
  const { user, run } = useApp()
  const navigate = useNavigate()
  const { data: post, error, reload } = useLoad(useCallback(async () => {
    await countViewOnce(id)
    return api.post(id)
  }, [id]))

  if (error) return <div className="card pad"><h1>글을 찾을 수 없습니다</h1><p>{error.message}</p><Link className="link" to="/">목록으로</Link></div>
  if (!post) return <p className="muted">불러오는 중…</p>

  const isAdmin = user?.role === 'admin'
  const isMine = user?.username === post.author
  const act = async (action, okText) => (await run(action, okText)).ok && reload()

  async function remove() {
    if (!confirm('이 글을 삭제할까요?')) return
    const { ok } = await run(() => api.deletePost(id), '글을 삭제했습니다.')
    if (ok) navigate('/', { state: { keepNotice: true } })
  }

  return (
    <>
      <article className="card pad">
        <div className="row">
          <Link className="badge" to={`/?board=${encodeURIComponent(post.board)}`}>{post.board}</Link>
          {post.pinned && <span className="badge pin">고정</span>}
          {post.hidden && <span className="badge danger">숨김 (작성자·관리자만 보임)</span>}
        </div>
        <h1>{post.title}</h1>
        <p className="muted">
          {post.author} · {post.created_at.slice(0, 16)}{post.updated_at && ' (수정됨)'} · 조회 {post.views}
        </p>
        <div className="content">{post.content}</div>
        {post.videos.map((src) => <video key={src} src={src} controls preload="metadata" />)}
        <div className="row actions">
          {user && !isMine
            ? <button className={`btn ${post.liked_by_me ? 'on' : ''}`} aria-pressed={post.liked_by_me} onClick={() => act(() => api.setLike(id, !post.liked_by_me))}>👍 추천 {post.likes}</button>
            : <span className="muted">👍 추천 {post.likes}</span>}
          <div className="spacer" />
          {isAdmin && <button className="btn small" onClick={() => act(() => api.setPin(id, !post.pinned), post.pinned ? '고정을 풀었습니다.' : '고정했습니다.')}>{post.pinned ? '고정 풀기' : '고정'}</button>}
          {isMine && <Link className="btn small" to={`/post/${id}/edit`}>수정</Link>}
          {(isMine || isAdmin) && <button className="btn small danger" onClick={remove}>삭제</button>}
          {user && !isMine && <Report type="post" id={post.id} />}
        </div>
      </article>

      <section className="card comments">
        <h2 className="pad">댓글 {post.comments.length}</h2>
        {post.comments.map((c) => (
          <div className="comment" key={c.id}>
            <div className="row">
              <b>{c.author}</b><span className="muted">{c.created_at.slice(0, 16)}</span>
              {c.hidden && <span className="badge danger">숨김</span>}
              <div className="spacer" />
              {(isAdmin || c.author === user?.username) && (
                <button className="btn small danger" onClick={() => confirm('댓글을 삭제할까요?') && act(() => api.deleteComment(c.id), '댓글을 삭제했습니다.')}>삭제</button>
              )}
              {user && c.author !== user.username && <Report type="comment" id={c.id} />}
            </div>
            <div className="content small">{c.content}</div>
          </div>
        ))}
        {user
          ? <CommentForm onSubmit={(text) => run(() => api.addComment(id, text))} onDone={reload} />
          : <p className="comment muted"><Link className="link" to="/login" state={{ from: `/post/${id}` }}>로그인</Link>하면 댓글을 쓸 수 있습니다.</p>}
      </section>
      <p><Link className="btn" to="/">목록으로</Link></p>
    </>
  )
}

function CommentForm({ onSubmit, onDone }) {
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  async function submit(e) {
    e.preventDefault()
    setBusy(true) // 두 번 눌러 같은 댓글이 두 개 달리는 것을 막는다
    const { ok } = await onSubmit(text)
    setBusy(false)
    if (ok) {
      setText('')
      onDone()
    }
  }
  return (
    <form className="comment" onSubmit={submit}>
      <textarea className="short" required maxLength={1000} value={text} onChange={(e) => setText(e.target.value)} placeholder="댓글을 입력하세요" aria-label="댓글" />
      <div className="row end"><button className="btn primary" disabled={busy}>댓글 쓰기</button></div>
    </form>
  )
}

function Report({ type, id }) {
  const { run } = useApp()
  async function report() {
    const reason = prompt('신고 사유를 입력하세요. (200자까지)')?.trim()
    if (reason) await run(() => api.report(type, id, reason), '신고했습니다. 관리자가 검토합니다.')
  }
  return <button className="btn small" onClick={report}>신고</button>
}
