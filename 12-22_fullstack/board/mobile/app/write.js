import { router, Stack, useLocalSearchParams } from 'expo-router'
import { useEffect, useState } from 'react'
import { ActivityIndicator, KeyboardAvoidingView, Platform, ScrollView, View } from 'react-native'
import { useSafeAreaInsets } from 'react-native-safe-area-context'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { Button, Input, styles, Txt } from '../lib/ui'

// 안드로이드는 키보드가 뜨면 화면을 스스로 줄인다. 여기서 또 줄이면 입력칸이 너무 위로 올라간다.
const KEYBOARD = Platform.OS === 'ios' ? 'padding' : undefined

/** 새 글 쓰기와 글 고치기. id가 있으면 고치기다. */
export default function Write() {
  const params = useLocalSearchParams()
  const { id } = params
  const insets = useSafeAreaInsets()
  const { user, run } = useAuth()
  const [boards, setBoards] = useState([])
  const [form, setForm] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    async function load() {
      if (id) {
        const { title, content } = await api.post(id)
        return setForm({ title, content })
      }
      const writable = (await api.boards()).filter((b) => !b.admin_only || user?.role === 'admin')
      setBoards(writable)
      setForm({ title: '', content: '', board: writable.some((b) => b.name === params.board) ? params.board : '자유' })
    }
    load().catch((e) => setError(e.message))
  }, [id, params.board, user?.role])

  if (!user) return <View style={styles.form}><Txt>로그인이 필요합니다.</Txt><Button title="로그인" kind="primary" onPress={() => router.replace('/login')} /></View>
  if (error) return <View style={styles.form}><Txt>{error}</Txt></View>
  if (!form) return <ActivityIndicator style={{ padding: 40 }} />

  const set = (name) => (value) => setForm((f) => ({ ...f, [name]: value }))

  async function submit() {
    setBusy(true)
    const { ok, result } = await run(() => (id ? api.updatePost(id, form) : api.createPost(form)))
    setBusy(false)
    if (!ok) return
    if (id) router.back()
    else router.replace(`/post/${result.id}`)
  }

  return (
    <KeyboardAvoidingView style={{ flex: 1 }} behavior={KEYBOARD} keyboardVerticalOffset={insets.top + 56}>
      <Stack.Screen options={{ title: id ? '글 고치기' : '글쓰기' }} />
      <ScrollView contentContainerStyle={[styles.form, { paddingBottom: insets.bottom + 16 }]} keyboardShouldPersistTaps="handled">
        {!id && (
          <View style={styles.row}>
            {boards.map((b) => <Button key={b.name} title={b.name} on={form.board === b.name} onPress={() => set('board')(b.name)} />)}
          </View>
        )}
        <Input placeholder="제목" accessibilityLabel="제목" maxLength={100} value={form.title} onChangeText={set('title')} />
        <Input placeholder="내용" accessibilityLabel="내용" maxLength={10000} multiline textAlignVertical="top" style={{ minHeight: 220 }} value={form.content} onChangeText={set('content')} />
        <Button title={id ? '저장' : '올리기'} kind="primary" disabled={busy || !form.title.trim() || !form.content.trim()} onPress={submit} />
      </ScrollView>
    </KeyboardAvoidingView>
  )
}
