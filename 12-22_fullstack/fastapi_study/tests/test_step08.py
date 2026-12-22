# =====================================================================
# 자동 테스트 - 실행:  uv run pytest -v
# =====================================================================
# /docs 에서 매번 손으로 눌러보는 대신, 코드가 대신 요청을 보내고 결과를 확인한다.
# 코드를 고친 뒤 한 번 실행하면 기존 기능이 망가졌는지 바로 알 수 있다.
#
#   assert 조건   → 조건이 거짓이면 테스트 실패
#   @pytest.fixture → 테스트에 필요한 준비물. 테스트 함수의 인자 이름으로 받는다
#                     (FastAPI 의 Depends 와 비슷한 생각!)
# =====================================================================

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

from step08_project.database import get_session
from step08_project.main import app


@pytest.fixture
def client():
    # 진짜 app.db 를 건드리지 않도록 메모리에만 존재하는 DB 를 테스트마다 새로 만든다
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)

    def get_test_session():
        with Session(engine) as session:
            yield session

    # 의존성 주입의 큰 장점: 엔드포인트 코드를 고치지 않고 DB 만 바꿔치기할 수 있다
    app.dependency_overrides[get_session] = get_test_session
    yield TestClient(app)
    app.dependency_overrides.clear()
    engine.dispose()


def login(client: TestClient, username: str) -> dict:
    """가입하고 로그인한 뒤, 요청에 붙일 헤더를 돌려준다"""
    account = {"username": username, "password": "password123"}
    assert client.post("/signup", json=account).status_code == 201
    response = client.post("/login", data=account)      # 로그인은 폼 형식이라 data=
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_가입_응답에_비밀번호가_없다(client):
    response = client.post("/signup", json={"username": "minsu", "password": "password123"})
    assert response.status_code == 201
    assert response.json() == {"id": 1, "username": "minsu"}


def test_같은_아이디로_두번_가입할_수_없다(client):
    login(client, "minsu")
    response = client.post("/signup", json={"username": "minsu", "password": "password456"})
    assert response.status_code == 409


def test_비밀번호가_틀리면_로그인_실패(client):
    login(client, "minsu")
    response = client.post("/login", data={"username": "minsu", "password": "wrong"})
    assert response.status_code == 401


def test_로그인하지_않으면_401(client):
    assert client.get("/todos").status_code == 401
    bad = {"Authorization": "Bearer fake-token"}
    assert client.get("/todos", headers=bad).status_code == 401


def test_할일_생성_조회_수정_삭제(client):
    headers = login(client, "minsu")

    response = client.post("/todos", json={"title": "공부"}, headers=headers)
    assert response.status_code == 201
    todo = response.json()
    assert todo == {"id": 1, "title": "공부", "done": False}

    url = f"/todos/{todo['id']}"
    response = client.patch(url, json={"done": True}, headers=headers)
    assert response.json() == {"id": 1, "title": "공부", "done": True}
    assert len(client.get("/todos?done=true", headers=headers).json()) == 1
    assert client.get("/todos?done=false", headers=headers).json() == []

    assert client.delete(url, headers=headers).status_code == 204
    assert client.get(url, headers=headers).status_code == 404


def test_빈_제목은_거절된다(client):
    headers = login(client, "minsu")
    assert client.post("/todos", json={"title": ""}, headers=headers).status_code == 422


def test_남의_할일은_볼_수도_고칠_수도_없다(client):
    minsu = login(client, "minsu")
    jiyoung = login(client, "jiyoung")
    client.post("/todos", json={"title": "민수의 비밀"}, headers=minsu)

    assert client.get("/todos", headers=jiyoung).json() == []
    assert client.get("/todos/1", headers=jiyoung).status_code == 404
    assert client.patch("/todos/1", json={"done": True}, headers=jiyoung).status_code == 404
    assert client.delete("/todos/1", headers=jiyoung).status_code == 404
    assert client.get("/todos/1", headers=minsu).json()["done"] is False
