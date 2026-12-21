# 12/21 작업 (5일차): 수강신청 민원 안내 AI 챗봇과 골든셋 A/B 테스트

**질문:** 수강신청 민원 챗봇을 여러 기법으로 만들고 골든셋으로 비교할 때, 어떤 구성이 가장 정확한가?

가상의 "한국대학교 2027학년도 1학기 학부 수강신청 규정"(실험용으로 지어낸 규정)을 근거로 답하는 챗봇을 만들고,
검색 방식·프롬프트 규칙·규정 문서 버전을 골든셋 80문항(개발 55, 검증 25, 공격·보안 13 포함)으로 비교했다.

## 결론: 프롬프트 규칙보다 규정 문서를 고칠 때 좋아졌다

| 고친 오류 (같은 질문 반복) | 수정 전 | 수정 후 |
|---|---|---|
| G015 와이파이 장애 시 대안 안내 | 0/5 | 5/5 |
| G054 부전공생 '전공자 우선' 과목 신청일 | 0/5 | 5/5 |
| G019 "철회로 학점 비우라"는 잘못된 안내 | 5/6 오류 | 0/6 오류 |

- 채택 구성: **`full-kb4`** (규정 전체를 넣고 기본 프롬프트, 일정 순서까지 적은 규정 문서 v4)
- "항상 대안을 안내하라", "묻지 않은 것은 덧붙이지 마라" 같은 프롬프트 규칙은 이득 없이 부작용만 냈다
- LLM 채점기는 큰 흐름에만 쓸 수 있었다 (날짜를 엮어야 보이는 오류를 안정적으로 못 잡음). 최종 판단은 답변을 직접 읽어서 했다
- 보안·비용 1단계: 입력 길이·횟수 제한, 개인정보 가리기, 답변 재사용 (시험 9/9 통과)
- 운영 비용 예상: Claude Haiku 5.5 기준 질문 1만 건에 약 8천 원

## 파일

| 파일 | 내용 |
|---|---|
| [`preview.html`](preview.html) | 결과 보고서. **[웹페이지로 보기](https://jung-seon-woo.github.io/JSW/12-21_chatbot/preview.html)**. 데이터, 평가 방법, 실험 11단계, 최종 구성, 채점기 검증, 보안·비용, 배포, 운영 비용, 한계 |
| [`web/`](web) | 챗봇 웹페이지 (Streamlit). `app.py` 화면, `chatbot.py` 답변 생성, `guard.py` 보안 1단계, `llm.py` 모델 연결·대체 모델 전환, `retriever.py` 검색, `knowledge_base*.md` 가상 규정 v1~v4 |

### 웹페이지 실행

```bash
cd web
pip install -r requirements.txt
echo 내_Gemini_API_키 > api_key.txt   # 또는 환경변수 LLM_API_KEY
streamlit run app.py
```

API 키 없이 화면만 보려면 `LLM_MODEL=mock streamlit run app.py`. 배포는 Streamlit Community Cloud에서 Secrets에 `LLM_API_KEY`를 넣으면 된다. 키 파일은 저장소에 올리지 않는다.

코드·데이터·실험 결과 전체는 별도 저장소에 있다: [course-registration-chatbot](https://github.com/jung-seon-woo/course-registration-chatbot)

**스택:** Python, numpy, Streamlit, Gemini API(무료), Claude Haiku·Sonnet(실험용 답변·채점)
