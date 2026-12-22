import { createContext, useContext, useEffect, useState } from 'react'
import { Alert } from 'react-native'
import { api } from './api'

const AuthContext = createContext(null)
export const useAuth = () => useContext(AuthContext)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)

  useEffect(() => {
    api.restore().then(setUser, () => {}) // 서버가 꺼져 있으면 목록 화면이 안내한다
  }, [])

  /** 버튼을 눌렀을 때의 공통 처리. 실패하면 서버의 안내 문구를 띄우고 false를 돌려준다. */
  async function run(action) {
    try {
      return { ok: true, result: await action() }
    } catch (e) {
      if (e.status === 401) setUser(null)
      Alert.alert('알림', e.message)
      return { ok: false }
    }
  }

  return <AuthContext value={{ user, setUser, run }}>{children}</AuthContext>
}
