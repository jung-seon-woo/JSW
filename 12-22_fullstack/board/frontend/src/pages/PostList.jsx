import { useCallback } from 'react'
import { Link, useSearchParams } from 'react-router'
import { api } from '../api'
import { useApp, useLoad } from '../state'

export default function PostList() {
  const { user } = useApp()
  // 게시판·검색어·쪽 번호를 주소(?board=자유&page=2)에 둔다. 새로고침이나 뒤로 가기를 해도 유지된다.
  const [params] = useSearchParams()
  const board = params.get('board') ?? ''
  const q = params.get('q') ?? ''
  const page = params.get('page') ?? '1'

  const { data, error } = useLoad(useCallback(async () => {
    const query = { page, ...(board && { board }), ...(q && { q }) }
    const [boards, list] = await Promise.all([api.boards(), api.posts(query)])
    return { boards, ...list }
  }, [board, q, page]))

  const link = (next) => {
    const merged = { ...(board && { board }), ...(q && { q }), ...next }
    return `/?${new URLSearchParams(Object.entries(merged).filter(([, value]) => value))}`
  }

  if (error) return <div className="card pad"><p>{error.message}</p><Link className="link" to="/">처음으로</Link></div>
  if (!data) return <p className="muted">불러오는 중…</p>

  const current = data.boards.find((b) => b.name === board)
  return (
    <>
      <nav className="tabs" aria-label="게시판">
        <Link className={`btn small ${board ? '' : 'on'}`} to={link({ board: '' })}>전체</Link>
        {data.boards.map((b) => (
          <Link key={b.name} className={`btn small ${b.name === board ? 'on' : ''}`} to={link({ board: b.name })}>
            {b.name} <span className="muted">{b.posts}</span>
          </Link>
        ))}
      </nav>

      <div className="row toolbar">
        <Search key={q} q={q} board={board} />
        {user && <Link className="btn primary" to={`/write${board ? `?board=${encodeURIComponent(board)}` : ''}`}>글쓰기</Link>}
      </div>

      {q
        ? <p className="muted">‘{q}’ 검색 결과 {data.total}건 · <Link className="link" to={board ? `/?board=${encodeURIComponent(board)}` : '/'}>검색 지우기</Link></p>
        : current?.description && <p className="muted">{current.description}</p>}

      <section className="card">
        {data.posts.length === 0 && <p className="pad muted empty">{q ? '찾는 글이 없습니다.' : '아직 글이 없습니다. 첫 글을 써 보세요.'}</p>}
        {data.posts.map((p) => (
          <Link key={p.id} className="item" to={`/post/${p.id}`}>
            <div className="item-title">
              {p.pinned && <span className="badge pin">고정</span>}
              {p.hidden && <span className="badge danger">숨김</span>}
              <span className="badge">{p.board}</span>
              <b>{p.title}</b>
              {p.comments > 0 && <span className="count">댓글 {p.comments}</span>}
            </div>
            <div className="muted">{p.author} · {p.created_at.slice(0, 16)} · 조회 {p.views} · 추천 {p.likes}</div>
          </Link>
        ))}
      </section>

      {data.total_pages > 1 && (
        <nav className="row pager" aria-label="쪽 이동">
          {data.page > 1 && <Link className="btn small" to={link({ page: data.page - 1 })}>이전</Link>}
          <span className="muted">{data.page} / {data.total_pages}</span>
          {data.page < data.total_pages && <Link className="btn small" to={link({ page: data.page + 1 })}>다음</Link>}
        </nav>
      )}
    </>
  )
}

function Search({ q, board }) {
  const [, setParams] = useSearchParams()
  function submit(e) {
    e.preventDefault()
    const keyword = new FormData(e.target).get('q').trim()
    setParams({ ...(board && { board }), ...(keyword && { q: keyword }) })
  }
  return (
    <form className="row search" role="search" onSubmit={submit}>
      <input name="q" type="search" defaultValue={q} maxLength={100} placeholder="제목·내용·작성자 검색" aria-label="검색어" />
      <button className="btn">검색</button>
    </form>
  )
}
