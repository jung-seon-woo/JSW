// app 폴더의 파일 하나가 화면 하나다 (expo-router).
//   index.js → 목록,  post/[id].js → 글 3번이면 /post/3,  write.js → 글쓰기,  login.js → 로그인

import { Stack } from 'expo-router'
import { StatusBar } from 'expo-status-bar'
import { AuthProvider } from '../lib/auth'
import { useColors } from '../lib/ui'

export default function Layout() {
  const c = useColors()
  return (
    <AuthProvider>
      <StatusBar style="auto" />
      <Stack
        screenOptions={{
          headerStyle: { backgroundColor: c.surface },
          headerTintColor: c.text,
          contentStyle: { backgroundColor: c.bg },
        }}
      >
        <Stack.Screen name="index" options={{ title: '우리게시판' }} />
        <Stack.Screen name="post/[id]" options={{ title: '글' }} />
        <Stack.Screen name="write" options={{ title: '글쓰기' }} />
        <Stack.Screen name="login" options={{ title: '로그인' }} />
      </Stack>
    </AuthProvider>
  )
}
