// 여러 화면이 함께 쓰는 상태: 로그인한 사용자, 알림 문구, 데이터 불러오기

import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api } from './api'

const AppContext = createContext(null)
export const useApp = () => useContext(AppContext)

export function AppProvider({ children }) {
  const [user, setUser] = useState(undefined) // undefined = 확인 중, null = 손님
  const [notice, setNotice] = useState(null)

  useEffect(() => {
    api.me().then(({ user }) => setUser(user), (e) => {
      setUser(null)
      setNotice({ kind: 'error', text: e.message })
    })
  }, [])

  const notify = useCallback((text, kind = 'ok') => setNotice({ kind, text }), [])

  // 버튼을 눌렀을 때의 공통 처리: 실행하고, 실패하면 서버의 안내 문구를 띄운다
  const run = useCallback(async (action, okText) => {
    try {
      const result = await action()
      setNotice(okText ? { kind: 'ok', text: okText } : null)
      return { ok: true, result }
    } catch (e) {
      if (e.status === 401) setUser(null)
      setNotice({ kind: 'error', text: e.message })
      return { ok: false }
    }
  }, [])

  return (
    <AppContext value={{ user, setUser, notice, setNotice, notify, run }}>{children}</AppContext>
  )
}

/** 화면을 열 때 데이터를 불러온다. load는 useCallback으로 감싼 함수. */
export function useLoad(load) {
  const [state, setState] = useState({ loading: true })
  const [version, setVersion] = useState(0)

  useEffect(() => {
    let stale = false // 늦게 도착한 예전 응답이 새 화면을 덮어쓰지 않게 한다
    load().then(
      (data) => stale || setState({ data }),
      (error) => stale || setState({ error }),
    )
    return () => { stale = true }
  }, [load, version])

  return { ...state, reload: () => setVersion((v) => v + 1) }
}
