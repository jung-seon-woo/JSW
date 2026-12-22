// 백엔드와 대화하는 유일한 파일. 웹(frontend/src/api.js)과 같은 REST API를 부른다.
// 차이점: 웹은 쿠키로, 앱은 토큰을 직접 보관했다가 헤더에 붙여 로그인 상태를 증명한다.

import * as SecureStore from 'expo-secure-store'
import { AppState, PermissionsAndroid, Platform } from 'react-native'

// 에뮬레이터 안에서 127.0.0.1은 '에뮬레이터 자신'이다. 내 컴퓨터는 10.0.2.2로 부른다.
// 실제 휴대폰에서 쓸 때는 EXPO_PUBLIC_API_URL로 컴퓨터의 주소를 알려준다 (README 참고).
const BASE = process.env.EXPO_PUBLIC_API_URL
  ?? (Platform.OS === 'android' ? 'http://10.0.2.2:8100' : 'http://127.0.0.1:8100')

const TOKEN_KEY = 'board_token'
const TIMEOUT = 10_000
let token = null

export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status
  }
}

// 안드로이드 17(API 37)부터는 내 컴퓨터(10.0.2.2)나 같은 와이파이의 기기에 접속하려면 허락이 필요하다.
// 허락이 없으면 오류도 없이 시간만 초과된다. 인터넷에 공개한 https 서버를 쓸 때는 묻지 않는다.
const LOCAL_NETWORK = 'android.permission.ACCESS_LOCAL_NETWORK'
const needsPermission = Platform.OS === 'android' && Platform.Version >= 37 && BASE.startsWith('http://')
let asking = null

async function askLocalNetwork() {
  if (await PermissionsAndroid.check(LOCAL_NETWORK)) return true
  // request()의 결과가 돌아오지 않는 경우가 있어(Expo Go), 창이 닫혀 앱이 다시 앞으로 오면 직접 확인한다
  let listener
  const closed = new Promise((resolve) => {
    listener = AppState.addEventListener('change', (state) => state === 'active' && setTimeout(resolve, 300))
  })
  await Promise.race([PermissionsAndroid.request(LOCAL_NETWORK).catch(() => {}), closed])
  listener.remove()
  return PermissionsAndroid.check(LOCAL_NETWORK)
}

async function request(method, path, body) {
  if (needsPermission) {
    // 여러 요청이 동시에 와도 창은 한 번만 띄운다
    asking ??= askLocalNetwork().finally(() => { asking = null })
    if (!(await asking)) throw new ApiError('게시판 서버에 접속하려면 근처 기기(로컬 네트워크) 접근을 허용해 주세요.\n허용 창이 다시 뜨지 않으면 휴대폰 설정 > 앱 > 권한 > 근처 기기에서 켤 수 있습니다.', 0)
  }
  const abort = new AbortController()
  const timer = setTimeout(() => abort.abort(), TIMEOUT)
  try {
    const response = await fetch(`${BASE}/api/v1${path}`, {
      method,
      headers: {
        ...(token && { Authorization: `Bearer ${token}` }),
        ...(body && { 'Content-Type': 'application/json' }),
      },
      body: body && JSON.stringify(body),
      credentials: 'omit',
      signal: abort.signal,
    })
    if (response.status === 204) return null
    const data = await response.json().catch(() => null)
    if (!response.ok) throw new ApiError(data?.detail ?? `서버 오류가 났습니다. (${response.status})`, response.status)
    return data
  } catch (e) {
    if (e instanceof ApiError) throw e
    throw new ApiError(`서버에 연결할 수 없습니다. 백엔드가 켜져 있는지 확인하세요.\n(${BASE})`, 0)
  } finally {
    clearTimeout(timer)
  }
}

async function saveToken(value) {
  token = value
  if (value) await SecureStore.setItemAsync(TOKEN_KEY, value)
  else await SecureStore.deleteItemAsync(TOKEN_KEY)
}

async function startSession(path, username, password) {
  const { user, token } = await request('POST', path, { username, password, session: 'token' })
  await saveToken(token)
  return user
}

export const api = {
  /** 앱을 켤 때: 저장해 둔 토큰으로 로그인 상태를 되살린다. */
  async restore() {
    token = await SecureStore.getItemAsync(TOKEN_KEY)
    if (!token) return null
    const { user } = await request('GET', '/auth/me')
    if (!user) await saveToken(null) // 만료된 토큰
    return user
  },
  login: (username, password) => startSession('/auth/login', username, password),
  register: (username, password) => startSession('/auth/register', username, password),
  async logout() {
    // 서버에 못 알려도 이 휴대폰에서는 로그아웃한다
    await request('POST', '/auth/logout').catch(() => {})
    await saveToken(null)
  },

  boards: () => request('GET', '/boards'),
  posts: ({ board, q, page }) => {
    const query = [`page=${page}`, board && `board=${encodeURIComponent(board)}`, q && `q=${encodeURIComponent(q)}`]
    return request('GET', `/posts?${query.filter(Boolean).join('&')}`)
  },
  post: (id) => request('GET', `/posts/${id}`),
  createPost: (data) => request('POST', '/posts', data),
  updatePost: (id, data) => request('PATCH', `/posts/${id}`, data),
  deletePost: (id) => request('DELETE', `/posts/${id}`),
  addView: (id) => request('POST', `/posts/${id}/views`),
  setLike: (id, on) => request(on ? 'PUT' : 'DELETE', `/posts/${id}/like`),
  addComment: (id, content) => request('POST', `/posts/${id}/comments`, { content }),
  deleteComment: (id) => request('DELETE', `/comments/${id}`),
  report: (target_type, target_id, reason) => request('POST', '/reports', { target_type, target_id, reason }),
}
