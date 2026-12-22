import { router, Stack, useFocusEffect } from 'expo-router'
import { useCallback, useRef, useState } from 'react'
import { ActivityIndicator, Alert, FlatList, Pressable, RefreshControl, ScrollView, StyleSheet, View } from 'react-native'
import { useSafeAreaInsets } from 'react-native-safe-area-context'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { Badge, Button, Input, styles, Txt, useColors } from '../lib/ui'

export default function PostList() {
  const c = useColors()
  const insets = useSafeAreaInsets()
  const { user, setUser } = useAuth()
  const [boards, setBoards] = useState([])
  const [board, setBoard] = useState('')
  const [q, setQ] = useState('')
  const [list, setList] = useState(null)
  const [error, setError] = useState('')
  const [refreshing, setRefreshing] = useState(false)
  const latest = useRef(0) // 가장 최근 요청 번호. 늦게 온 예전 응답은 버린다
  const loadingMore = useRef(false)

  const load = useCallback(async () => {
    const mine = ++latest.current
    try {
      const [nextBoards, nextList] = await Promise.all([api.boards(), api.posts({ board, q, page: 1 })])
      if (mine !== latest.current) return
      setBoards(nextBoards)
      setList(nextList)
      setError('')
    } catch (e) {
      if (mine === latest.current) setError(e.message)
    }
  }, [board, q])

  // 화면이 보일 때마다 새로 불러온다. 글을 쓰고 돌아오면 새 글이 바로 보인다.
  useFocusEffect(useCallback(() => { load() }, [load, user?.id]))

  async function refresh() {
    setRefreshing(true)
    await load()
    setRefreshing(false)
  }

  /** 목록 끝에 닿으면 다음 쪽을 이어 붙인다. */
  async function loadMore() {
    if (loadingMore.current || !list || list.page >= list.total_pages) return
    loadingMore.current = true
    const mine = latest.current
    try {
      const next = await api.posts({ board, q, page: list.page + 1 })
      if (mine === latest.current) {
        const known = new Set(list.posts.map((p) => p.id)) // 그사이 새 글이 올라오면 겹칠 수 있다
        setList({ ...next, posts: [...list.posts, ...next.posts.filter((p) => !known.has(p.id))] })
      }
    } catch (e) {
      setError(e.message)
    } finally {
      loadingMore.current = false
    }
  }

  function account() {
    if (!user) return router.push('/login')
    Alert.alert(user.username, '로그아웃할까요?', [
      { text: '취소', style: 'cancel' },
      { text: '로그아웃', onPress: async () => { await api.logout(); setUser(null) } },
    ])
  }

  return (
    <View style={{ flex: 1 }}>
      <Stack.Screen
        options={{
          headerRight: () => (
            <Pressable accessibilityRole="button" onPress={account} hitSlop={12}>
              <Txt bold color={c.accent}>{user ? user.username : '로그인'}</Txt>
            </Pressable>
          ),
        }}
      />
      <View style={{ padding: 12, gap: 10 }}>
        <Input placeholder="제목·내용·작성자 검색" accessibilityLabel="검색어" returnKeyType="search" maxLength={100}
          onSubmitEditing={(e) => setQ(e.nativeEvent.text.trim())}
          onChangeText={(text) => text === '' && setQ('')} />
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6 }} keyboardShouldPersistTaps="handled">
          <Button title="전체" on={!board} onPress={() => setBoard('')} />
          {boards.map((b) => <Button key={b.name} title={b.name} on={board === b.name} onPress={() => setBoard(b.name)} />)}
        </ScrollView>
      </View>

      {!!error && (
        <View style={{ padding: 16, gap: 12, backgroundColor: c.dangerSoft }}>
          <Txt color={c.danger}>{error}</Txt>
          <Button title="다시 시도" onPress={load} />
        </View>
      )}

      <FlatList
        data={list?.posts}
        keyExtractor={(p) => String(p.id)}
        renderItem={({ item }) => <Item post={item} />}
        onEndReached={loadMore}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={refresh} />}
        contentContainerStyle={{ paddingBottom: insets.bottom + 90 }}
        ListEmptyComponent={
          list ? <Txt muted style={{ textAlign: 'center', padding: 40 }}>{q ? '찾는 글이 없습니다.' : '아직 글이 없습니다.'}</Txt>
            : !error && <ActivityIndicator style={{ padding: 40 }} />
        }
      />

      {user && (
        <Button title="글쓰기" kind="primary" style={[local.fab, { bottom: insets.bottom + 20 }]}
          onPress={() => router.push({ pathname: '/write', params: board ? { board } : {} })} />
      )}
    </View>
  )
}

function Item({ post }) {
  const c = useColors()
  return (
    <Pressable
      accessibilityRole="button"
      onPress={() => router.push(`/post/${post.id}`)}
      style={({ pressed }) => [local.item, { backgroundColor: pressed ? c.accentSoft : c.surface, borderColor: c.line }]}
    >
      <View style={styles.row}>
        {post.pinned && <Badge kind="pin">고정</Badge>}
        {post.hidden && <Badge kind="danger">숨김</Badge>}
        <Badge>{post.board}</Badge>
        <Txt numberOfLines={1} style={{ flex: 1, fontWeight: '500' }}>{post.title}</Txt>
      </View>
      <Txt muted>{post.author} · {post.created_at.slice(5, 16)} · 조회 {post.views} · 추천 {post.likes} · 댓글 {post.comments}</Txt>
    </Pressable>
  )
}

const local = StyleSheet.create({
  item: { paddingHorizontal: 16, paddingVertical: 12, gap: 6, borderBottomWidth: StyleSheet.hairlineWidth },
  fab: { position: 'absolute', right: 20, borderRadius: 99, paddingHorizontal: 22, minHeight: 50, elevation: 4 },
})
