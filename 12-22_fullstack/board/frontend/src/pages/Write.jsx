import { useCallback, useState } from 'react'
import { useNavigate, useParams, useSearchParams } from 'react-router'
import { api } from '../api'
import { useApp, useLoad } from '../state'

/** 새 글 쓰기와 글 고치기. 주소에 글 번호가 있으면 고치기다. */
export default function Write() {
  const { id } = useParams()
  const { user, run } = useApp()
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const [busy, setBusy] = useState(false)
  const { data, error } = useLoad(useCallback(async () => (
    id ? { post: await api.post(id) } : { boards: await api.boards() }
  ), [id]))

  if (error) return <div className="card pad">{error.message}</div>
  if (!data) return <p className="muted">불러오는 중…</p>
  if (data.post && data.post.author !== user.username) return <div className="card pad">글 수정은 작성자 본인만 할 수 있습니다.</div>

  const boards = data.boards?.filter((b) => !b.admin_only || user.role === 'admin')
  const wanted = params.get('board')
  const initialBoard = boards?.some((b) => b.name === wanted) ? wanted : '자유'

  async function submit(e) {
    e.preventDefault()
    const form = Object.fromEntries(new FormData(e.target))
    setBusy(true)
    const { ok, result } = await run(
      () => (id ? api.updatePost(id, form) : api.createPost(form)),
      id ? '글을 고쳤습니다.' : '글을 올렸습니다.',
    )
    setBusy(false)
    if (ok) navigate(`/post/${result.id}`, { replace: true, state: { keepNotice: true } })
  }

  return (
    <form className="card pad" onSubmit={submit}>
      <h1>{id ? '글 고치기' : '글쓰기'}</h1>
      {boards && (
        <label>게시판
          <select name="board" defaultValue={initialBoard}>
            {boards.map((b) => <option key={b.name}>{b.name}</option>)}
          </select>
        </label>
      )}
      <label>제목<input name="title" required maxLength={100} defaultValue={data.post?.title} autoFocus /></label>
      <label>내용<textarea name="content" required maxLength={10000} defaultValue={data.post?.content} /></label>
      <div className="row end">
        <button type="button" className="btn" onClick={() => navigate(-1)}>취소</button>
        <button className="btn primary" disabled={busy}>{id ? '저장' : '올리기'}</button>
      </div>
    </form>
  )
}
