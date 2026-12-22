import { useState } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router'
import { api } from '../api'
import { useApp } from '../state'

export default function Login({ mode }) {
  const { user, setUser, run, notify } = useApp()
  const { state } = useLocation()
  const navigate = useNavigate()
  const [busy, setBusy] = useState(false)
  const register = mode === 'register'
  const next = state?.from ?? '/'

  if (user && !busy) return <Navigate to={next} replace state={{ keepNotice: true }} />

  async function submit(e) {
    e.preventDefault()
    const { username, password, password2 } = Object.fromEntries(new FormData(e.target))
    if (register && password !== password2) return notify('비밀번호 확인이 다릅니다.', 'error')
    setBusy(true)
    const { ok, result } = await run(() => (register ? api.register : api.login)(username, password))
    if (ok) {
      setUser(result.user)
      const first = register && result.user.role === 'admin' ? ' 첫 가입자라 관리자가 되었습니다.' : ''
      notify(register ? `가입했습니다.${first}` : `${result.user.username}님, 환영합니다.`)
      navigate(next, { replace: true, state: { keepNotice: true } })
    }
    setBusy(false)
  }

  return (
    <form className="card pad narrow" onSubmit={submit}>
      <h1>{register ? '가입' : '로그인'}</h1>
      <label>아이디<input name="username" required minLength={2} maxLength={20} autoComplete="username" autoFocus /></label>
      {register && <p className="muted hint">2~20자, 한글·영문·숫자·밑줄(_)</p>}
      <label>비밀번호<input name="password" type="password" required minLength={register ? 8 : undefined} autoComplete={register ? 'new-password' : 'current-password'} /></label>
      {register && <>
        <p className="muted hint">8자 이상</p>
        <label>비밀번호 확인<input name="password2" type="password" required autoComplete="new-password" /></label>
      </>}
      <button className="btn primary wide" disabled={busy}>{register ? '가입하기' : '로그인'}</button>
      <p className="muted">
        {register
          ? <>계정이 있나요? <Link className="link" to="/login" state={state}>로그인</Link></>
          : <>처음인가요? <Link className="link" to="/register" state={state}>가입</Link></>}
      </p>
    </form>
  )
}
