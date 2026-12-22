import { router, useFocusEffect, useLocalSearchParams } from 'expo-router'
import { useCallback, useState } from 'react'
import { ActivityIndicator, Alert, Keyboard, KeyboardAvoidingView, Platform, Pressable, ScrollView, View } from 'react-native'
import { useSafeAreaInsets } from 'react-native-safe-area-context'
import { api } from '../../lib/api'
import { useAuth } from '../../lib/auth'
import { Badge, Button, Input, styles, Txt, useColors } from '../../lib/ui'

// 안드로이드는 키보드가 뜨면 화면을 스스로 줄인다. 여기서 또 줄이면 입력칸이 너무 위로 올라간다.
const KEYBOARD = Platform.OS === 'ios' ? 'padding' : undefined

const seen = new Set() // 앱을 켜 둔 동안 글마다 조회수를 한 번만 올린다

export default function PostView() {
  const { id } = useLocalSearchParams()
  const c = useColors()
  const insets = useSafeAreaInsets()
  const { user, run } = useAuth()
  const [post, setPost] = useState(null)
  const [error, setError] = useState('')
  const [comment, setComment] = useState('')
  const [reporting, setReporting] = useState(null) // { type, id }
  const [busy, setBusy] = useState(false)

  const load = useCallback(async () => {
    try {
      if (!seen.has(id)) {
        seen.add(id)
        await api.addView(id).catch(() => {})
      }
      setPost(await api.post(id))
      setError('')
    } catch (e) {
      setError(e.message)
    }
  }, [id])

  useFocusEffect(useCallback(() => { load() }, [load, user?.id]))

  if (error) return <View style={styles.form}><Txt>{error}</Txt><Button title="다시 시도" onPress={load} /></View>
  if (!post) return <ActivityIndicator style={{ padding: 40 }} />

  const isAdmin = user?.role === 'admin'
  const isMine = user?.username === post.author
  const act = async (action) => (await run(action)).ok && load()

  const confirm = (message, onPress) => Alert.alert('확인', message, [
    { text: '취소', style: 'cancel' },
    { text: '삭제', style: 'destructive', onPress },
  ])

  const removePost = () => confirm('이 글을 삭제할까요?', async () => {
    if ((await run(() => api.deletePost(id))).ok) router.back()
  })

  async function sendComment() {
    setBusy(true)
    const { ok } = await run(() => api.addComment(id, comment))
    setBusy(false)
    if (ok) {
      setComment('')
      Keyboard.dismiss()
      load()
    }
  }

  return (
    <KeyboardAvoidingView style={{ flex: 1 }} behavior={KEYBOARD} keyboardVerticalOffset={insets.top + 56}>
      <ScrollView contentContainerStyle={{ paddingBottom: 24 }} keyboardShouldPersistTaps="handled">
        <View style={{ padding: 16, gap: 10, backgroundColor: c.surface }}>
          <View style={styles.row}>
            <Badge>{post.board}</Badge>
            {post.pinned && <Badge kind="pin">고정</Badge>}
            {post.hidden && <Badge kind="danger">숨김</Badge>}
          </View>
          <Txt bold size={21} accessibilityRole="header">{post.title}</Txt>
          <Txt muted>{post.author} · {post.created_at.slice(0, 16)}{post.updated_at ? ' (수정됨)' : ''} · 조회 {post.views}</Txt>
          <Txt selectable size={16} style={{ lineHeight: 26, marginVertical: 10 }}>{post.content}</Txt>
          {post.videos.length > 0 && <Txt muted>녹화 영상 {post.videos.length}개는 웹 화면에서 볼 수 있습니다.</Txt>}
          <View style={styles.row}>
            {user && !isMine
              ? <Button title={`👍 추천 ${post.likes}`} on={post.liked_by_me} onPress={() => act(() => api.setLike(id, !post.liked_by_me))} />
              : <Txt muted>👍 추천 {post.likes}</Txt>}
            <View style={{ flex: 1 }} />
            {isMine && <Button title="수정" onPress={() => router.push({ pathname: '/write', params: { id } })} />}
            {(isMine || isAdmin) && <Button title="삭제" kind="danger" onPress={removePost} />}
            {user && !isMine && <Button title="신고" onPress={() => setReporting({ type: 'post', id: post.id })} />}
          </View>
          {reporting?.type === 'post' && <ReportForm target={reporting} onClose={() => setReporting(null)} />}
        </View>

        <Txt bold size={16} style={{ padding: 16 }}>댓글 {post.comments.length}</Txt>
        {post.comments.map((item) => (
          <View key={item.id} style={{ padding: 16, gap: 6, backgroundColor: c.surface, borderBottomWidth: 1, borderColor: c.line }}>
            <View style={styles.row}>
              <Txt bold size={14}>{item.author}</Txt>
              <Txt muted>{item.created_at.slice(5, 16)}</Txt>
              {item.hidden && <Badge kind="danger">숨김</Badge>}
              <View style={{ flex: 1 }} />
              {(isAdmin || item.author === user?.username) && (
                <Link title="삭제" color={c.danger} onPress={() => confirm('댓글을 삭제할까요?', () => act(() => api.deleteComment(item.id)))} />
              )}
              {user && item.author !== user.username && <Link title="신고" color={c.muted} onPress={() => setReporting({ type: 'comment', id: item.id })} />}
            </View>
            <Txt selectable>{item.content}</Txt>
            {reporting?.type === 'comment' && reporting.id === item.id && <ReportForm target={reporting} onClose={() => setReporting(null)} />}
          </View>
        ))}
      </ScrollView>

      <View style={{ flexDirection: 'row', gap: 8, padding: 10, paddingBottom: insets.bottom + 10, backgroundColor: c.surface, borderTopWidth: 1, borderColor: c.line }}>
        {user ? (
          <>
            <Input style={{ flex: 1, maxHeight: 120 }} multiline maxLength={1000} value={comment} onChangeText={setComment} placeholder="댓글을 입력하세요" accessibilityLabel="댓글" />
            <Button title="쓰기" kind="primary" disabled={busy || !comment.trim()} onPress={sendComment} />
          </>
        ) : <Button title="로그인하고 댓글 쓰기" style={{ flex: 1 }} onPress={() => router.push('/login')} />}
      </View>
    </KeyboardAvoidingView>
  )
}

function Link({ title, color, onPress }) {
  return <Pressable accessibilityRole="button" onPress={onPress} hitSlop={14}><Txt size={13} color={color}>{title}</Txt></Pressable>
}

function ReportForm({ target, onClose }) {
  const { run } = useAuth()
  const [reason, setReason] = useState('')
  async function send() {
    const { ok } = await run(() => api.report(target.type, target.id, reason))
    if (ok) {
      Alert.alert('알림', '신고했습니다. 관리자가 검토합니다.')
      onClose()
    }
  }
  return (
    <View style={{ gap: 8 }}>
      <Input autoFocus maxLength={200} value={reason} onChangeText={setReason} placeholder="신고 사유" accessibilityLabel="신고 사유" />
      <View style={[styles.row, { justifyContent: 'flex-end' }]}>
        <Button title="취소" onPress={onClose} />
        <Button title="신고하기" kind="danger" disabled={!reason.trim()} onPress={send} />
      </View>
    </View>
  )
}
