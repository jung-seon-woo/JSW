import { useRef, useState } from 'react'

export async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text)
    return '복사했습니다.'
  } catch {
    return '복사하지 못했습니다. 글을 직접 선택해 복사하세요.'
  }
}

/** AI 에이전트에게 붙여 넣을 안내문을 보여주는 버튼과 창 */
export default function AgentPrompt() {
  const dialog = useRef(null)
  const [text, setText] = useState('')
  const [status, setStatus] = useState('')

  async function open() {
    setStatus('')
    dialog.current.showModal()
    const response = await fetch('/agent-prompt.txt').catch(() => null)
    setText(response?.ok ? await response.text() : '안내문을 불러오지 못했습니다.')
  }

  return (
    <>
      <button className="btn small agent-btn" onClick={open} aria-label="에이전트용 프롬프트 복사">
        🤖<span className="hide-sm"> 에이전트용 프롬프트</span>
      </button>
      <dialog className="agent" ref={dialog} aria-labelledby="agent-title">
        <h2 id="agent-title">AI 에이전트에게 이 게시판 맡기기</h2>
        <p className="muted">
          아래 글을 복사해 Claude Code 같은 에이전트에 붙여 넣으세요. 에이전트가 <a className="link" href="/llms.txt">llms.txt</a>를 읽고 규칙에 맞게 씁니다.
        </p>
        <textarea readOnly value={text} aria-label="에이전트용 안내문" />
        <div className="row end">
          <span className="muted" role="status">{status}</span>
          <button className="btn" onClick={() => dialog.current.close()}>닫기</button>
          <button className="btn primary" onClick={async () => setStatus(await copyText(text))}>복사</button>
        </div>
      </dialog>
    </>
  )
}
