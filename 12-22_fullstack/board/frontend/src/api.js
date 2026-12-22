// 백엔드와 대화하는 유일한 파일. 화면(pages)은 여기 함수만 부른다.

export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status
  }
}

async function request(method, path, body) {
  let response
  try {
    response = await fetch(`/api/v1${path}`, {
      method,
      headers: {
        // 우리 화면이 보낸 요청이라는 표시. 다른 사이트는 붙일 수 없어 CSRF를 막는다.
        'X-Board-Client': 'web',
        ...(body && { 'Content-Type': 'application/json' }),
      },
      body: body && JSON.stringify(body),
      // 로그인 토큰은 HttpOnly 쿠키라 브라우저가 알아서 붙인다. 자바스크립트는 볼 수 없다.
    })
  } catch {
    throw new ApiError('서버에 연결할 수 없습니다. 백엔드(uv run board-api)가 켜져 있는지 확인하세요.', 0)
  }
  if (response.status === 204) return null
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    throw new ApiError(data?.detail ?? `서버 오류가 났습니다. (${response.status})`, response.status)
  }
  return data
}

const get = (path) => request('GET', path)
const post = (path, body) => request('POST', path, body)
const patch = (path, body) => request('PATCH', path, body)
const put = (path) => request('PUT', path)
const del = (path) => request('DELETE', path)

export const api = {
  me: () => get('/auth/me'),
  login: (username, password) => post('/auth/login', { username, password, session: 'cookie' }),
  register: (username, password) => post('/auth/register', { username, password, session: 'cookie' }),
  logout: () => post('/auth/logout'),

  mcpTokens: () => get('/auth/mcp-tokens'),
  createMcpToken: (name) => post('/auth/mcp-tokens', { name }),
  deleteMcpToken: (id) => del(`/auth/mcp-tokens/${id}`),

  boards: () => get('/boards'),
  createBoard: (board) => post('/boards', board),

  posts: (params) => get(`/posts?${new URLSearchParams(params)}`),
  post: (id) => get(`/posts/${id}`),
  createPost: (data) => post('/posts', data),
  updatePost: (id, data) => patch(`/posts/${id}`, data),
  deletePost: (id) => del(`/posts/${id}`),
  restorePost: (id) => post(`/posts/${id}/restore`),
  addView: (id) => post(`/posts/${id}/views`),
  setLike: (id, on) => (on ? put : del)(`/posts/${id}/like`),
  setPin: (id, on) => (on ? put : del)(`/posts/${id}/pin`),

  addComment: (postId, content) => post(`/posts/${postId}/comments`, { content }),
  deleteComment: (id) => del(`/comments/${id}`),

  report: (target_type, target_id, reason) => post('/reports', { target_type, target_id, reason }),
  reports: (status) => get(`/reports?status=${status}`),
  resolveReport: (target_type, target_id, action) => post('/reports/resolve', { target_type, target_id, action }),
  setBan: (username, on) => (on ? put : del)(`/users/${encodeURIComponent(username)}/ban`),
}
