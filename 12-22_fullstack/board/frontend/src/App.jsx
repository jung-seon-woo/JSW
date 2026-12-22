import { startTransition, useEffect } from 'react'
import { Link, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router'
import AgentPrompt from './AgentPrompt'
import { api } from './api'
import Admin from './pages/Admin'
import Connect from './pages/Connect'
import Login from './pages/Login'
import PostList from './pages/PostList'
import PostView from './pages/PostView'
import Write from './pages/Write'
import { useApp } from './state'

export default function App() {
  const { user, notice, setNotice } = useApp()
  const { pathname, state } = useLocation()

  // 다른 화면으로 가면 예전 알림을 지운다. 이동하면서 띄운 알림(keepNotice)은 남긴다.
  useEffect(() => {
    if (!state?.keepNotice) setNotice(null)
    window.scrollTo(0, 0)
  }, [pathname, state, setNotice])

  return (
    <>
      <Header />
      <main className="wrap">
        {notice && <div className={`flash ${notice.kind}`} role="status">{notice.text}</div>}
        {user === undefined ? <p className="muted">불러오는 중…</p> : (
          <Routes>
            <Route path="/" element={<PostList />} />
            <Route path="/post/:id" element={<PostView />} />
            <Route path="/login" element={<Login mode="login" key="login" />} />
            <Route path="/register" element={<Login mode="register" key="register" />} />
            <Route path="/write" element={<Private><Write key="new" /></Private>} />
            <Route path="/post/:id/edit" element={<Private><Write key="edit" /></Private>} />
            <Route path="/connect" element={<Private><Connect /></Private>} />
            <Route path="/admin" element={<Private><Admin /></Private>} />
            <Route path="*" element={<div className="card pad"><h1>없는 페이지</h1><p>주소를 확인하세요.</p></div>} />
          </Routes>
        )}
      </main>
    </>
  )
}

/** 로그인해야 볼 수 있는 화면. 화면만 가리는 것이고, 진짜 권한 검사는 백엔드가 한다. */
function Private({ children }) {
  const { user } = useApp()
  const { pathname, search } = useLocation()
  return user ? children : <Navigate to="/login" replace state={{ from: pathname + search }} />
}

function Header() {
  const { user, setUser, run } = useApp()
  const navigate = useNavigate()

  async function logout() {
    const { ok } = await run(api.logout, '로그아웃했습니다.')
    if (ok) {
      navigate('/', { state: { keepNotice: true } })
      // 화면 이동과 한 번에 처리한다. 따로 하면 Private가 먼저 로그인 화면으로 보내 버린다.
      startTransition(() => setUser(null))
    }
  }

  return (
    <header>
      <div className="wrap">
        <Link className="logo" to="/">우리<span>게시판</span></Link>
        <div className="spacer" />
        <AgentPrompt />
        {user ? (
          <>
            <span className="me">
              <b>{user.username}</b>
              {user.role === 'admin' && <span className="badge hide-sm">관리자</span>}
              {user.banned && <span className="badge danger">정지</span>}
            </span>
            <Link className="btn small" to="/connect">MCP<span className="hide-sm"> 연결</span></Link>
            {user.role === 'admin' && <Link className="btn small" to="/admin">관리</Link>}
            <button className="btn small" onClick={logout}>로그아웃</button>
          </>
        ) : (
          <>
            <Link className="btn small" to="/login">로그인</Link>
            <Link className="btn small primary" to="/register">가입</Link>
          </>
        )}
      </div>
    </header>
  )
}
