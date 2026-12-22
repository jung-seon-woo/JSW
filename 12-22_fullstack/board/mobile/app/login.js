import { router, Stack } from 'expo-router'
import { useState } from 'react'
import { Alert, ScrollView } from 'react-native'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { Button, Input, styles, Txt } from '../lib/ui'

export default function Login() {
  const { setUser, run } = useAuth()
  const [register, setRegister] = useState(false)
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [password2, setPassword2] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit() {
    if (register && password !== password2) return Alert.alert('알림', '비밀번호 확인이 다릅니다.')
    setBusy(true)
    const { ok, result } = await run(() => (register ? api.register : api.login)(username, password))
    setBusy(false)
    if (ok) {
      setUser(result)
      router.back()
    }
  }

  return (
    <ScrollView contentContainerStyle={styles.form} keyboardShouldPersistTaps="handled">
      <Stack.Screen options={{ title: register ? '가입' : '로그인' }} />
      <Input placeholder="아이디" accessibilityLabel="아이디" autoCapitalize="none" autoCorrect={false} autoComplete="username" maxLength={20} value={username} onChangeText={setUsername} />
      <Input placeholder="비밀번호" accessibilityLabel="비밀번호" secureTextEntry autoCapitalize="none" autoComplete={register ? 'new-password' : 'current-password'} value={password} onChangeText={setPassword} />
      {register && (
        <>
          <Input placeholder="비밀번호 확인" accessibilityLabel="비밀번호 확인" secureTextEntry autoCapitalize="none" value={password2} onChangeText={setPassword2} />
          <Txt muted>아이디 2~20자(한글·영문·숫자·_), 비밀번호 8자 이상</Txt>
        </>
      )}
      <Button title={register ? '가입하기' : '로그인하기'} kind="primary" disabled={busy || !username || !password} onPress={submit} />
      <Button title={register ? '이미 계정이 있어요' : '처음이에요 (가입)'} onPress={() => setRegister(!register)} />
    </ScrollView>
  )
}
