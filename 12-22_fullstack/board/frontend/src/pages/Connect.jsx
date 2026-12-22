import { useState } from 'react'
import { copyText } from '../AgentPrompt'
import { api } from '../api'
import { useApp, useLoad } from '../state'

// 개발 화면(5173)에서 보고 있어도 AI는 백엔드에 직접 연결해야 한다
const MCP_URL = `${import.meta.env.DEV ? 'http://127.0.0.1:8100' : location.origin}/mcp`

/** AI(Claude)를 내 계정으로 연결하는 토큰을 만들고 지우는 화면 */
export default function Connect() {
  const { run } = useApp()
  const { data: tokens, error, reload } = useLoad(api.mcpTokens)
  const [created, setCreated] = useState(null)
  const [status, setStatus] = useState('')

  async function create(e) {
    e.preventDefault()
    const form = e.target
    const { ok, result } = await run(() => api.createMcpToken(new FormData(form).get('name')))
    if (ok) {
      form.reset()
      setStatus('')
      setCreated(result)
      reload()
    }
  }

  async function remove(token) {
    if (!confirm(`'${token.name}' 연결을 끊을까요? 이 토큰을 쓰는 AI는 바로 접속할 수 없게 됩니다.`)) return
    const { ok } = await run(() => api.deleteMcpToken(token.id), '연결을 끊었습니다.')
    if (ok) {
      if (created?.id === token.id) setCreated(null)
      reload()
    }
  }

  const command = created && `claude mcp add --transport http board-http ${MCP_URL} --header "Authorization: Bearer ${created.token}"`

  return (
    <>
      <section className="card pad">
        <h1>MCP 연결</h1>
        <p>Claude 같은 AI가 <b>내 계정으로</b> 이 게시판을 읽고 쓰게 합니다. 비밀번호를 알려줄 필요가 없고, 언제든 여기서 끊을 수 있습니다.</p>
        <form className="row" onSubmit={create}>
          <input className="grow" name="name" required maxLength={40} placeholder="이름 (예: 내 노트북 Claude)" aria-label="토큰 이름" />
          <button className="btn primary">토큰 만들기</button>
        </form>
        {created && (
          <div className="token">
            <p><b>지금만 보입니다.</b> 터미널에서 아래 명령을 실행한 뒤 Claude Code를 새로 시작하세요. 토큰은 비밀번호처럼 다루세요.</p>
            <pre>{command}</pre>
            <div className="row end">
              <span className="muted" role="status">{status}</span>
              <button className="btn" onClick={async () => setStatus(await copyText(command))}>명령 복사</button>
            </div>
          </div>
        )}
      </section>

      <section className="card list">
        <h2 className="pad">연결 목록</h2>
        {error && <p className="comment">{error.message}</p>}
        {tokens?.length === 0 && <p className="comment muted">아직 연결이 없습니다.</p>}
        {tokens?.map((t) => (
          <div className="comment row" key={t.id}>
            <b>{t.name}</b>
            <span className="muted">{t.created_at.slice(0, 10)} 만듦 · {t.expires_at.slice(0, 10)}까지</span>
            <div className="spacer" />
            <button className="btn small danger" onClick={() => remove(t)}>끊기</button>
          </div>
        ))}
      </section>
    </>
  )
}
