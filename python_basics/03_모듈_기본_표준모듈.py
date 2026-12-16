# =====================================================================
# 03. 모듈(module) 기본 - 파이썬에 내장된 "표준 모듈" 사용하기
# =====================================================================
# 모듈 = 함수, 변수, 클래스를 모아 놓은 "파이썬 파일(.py)"
#        → 남이 만들어 둔 도구 상자를 빌려 쓰는 것!
#
# 불러오는 방법 4가지
#   import math                 → math.sqrt(16)   처럼 '모듈명.' 붙여서 사용
#   import math as m            → m.sqrt(16)      별명 붙이기
#   from math import sqrt       → sqrt(16)        필요한 것만 꺼내 쓰기
#   from math import *          → 전부 꺼내기 (이름 충돌 위험 → 비추천)
#
# ※ 직접 모듈을 만드는 방법은 04번 파일에서 다룹니다.
# =====================================================================

# ---- 모듈 불러오기 (보통 파일 맨 위에 모아서 작성) ----
import math                         # 방법 1 : 모듈 전체
import random as rd                 # 방법 2 : 별명(as)
from datetime import datetime, timedelta   # 방법 3 : 필요한 것만
import os
import sys
import time
import json
from collections import Counter


def 제목(text):
    """구분선과 함께 제목을 출력하는 도우미 함수"""
    print("\n" + "=" * 60)
    print(f"  {text}")
    print("=" * 60)


# ---------------------------------------------------------------------
# 1. math : 수학 계산
# ---------------------------------------------------------------------
제목("1. math - 수학")
print("math.pi         =", math.pi)
print("math.sqrt(16)   =", math.sqrt(16))      # 제곱근
print("math.pow(2, 10) =", math.pow(2, 10))    # 거듭제곱
print("math.ceil(3.2)  =", math.ceil(3.2))     # 올림
print("math.floor(3.8) =", math.floor(3.8))    # 내림
print("math.gcd(12,18) =", math.gcd(12, 18))   # 최대공약수


# ---------------------------------------------------------------------
# 2. random : 무작위 값 (as 로 rd 라는 별명을 붙였음)
# ---------------------------------------------------------------------
제목("2. random - 무작위")
rd.seed(42)                                    # seed를 고정하면 매번 같은 결과
print("rd.random()          =", rd.random())               # 0.0 ~ 1.0 실수
print("rd.randint(1, 6)     =", rd.randint(1, 6))          # 주사위 (1~6 포함)
menu = ["짜장면", "짬뽕", "볶음밥"]
print("rd.choice(menu)      =", rd.choice(menu))           # 하나 뽑기
print("rd.sample(range(1,46), 6) =", sorted(rd.sample(range(1, 46), 6)))  # 로또
cards = [1, 2, 3, 4, 5]
rd.shuffle(cards)                                          # 섞기 (원본이 바뀜)
print("rd.shuffle(cards)    =", cards)


# ---------------------------------------------------------------------
# 3. datetime : 날짜와 시간 (from ... import 로 가져왔으므로 바로 사용)
# ---------------------------------------------------------------------
제목("3. datetime - 날짜/시간")
now = datetime.now()
print("지금               =", now)
print("보기 좋게 포맷     =", now.strftime("%Y년 %m월 %d일 %H시 %M분"))
print("100일 뒤           =", (now + timedelta(days=100)).strftime("%Y-%m-%d"))
birthday = datetime(2000, 1, 1)
print("2000-01-01부터 경과 =", (now - birthday).days, "일")


# ---------------------------------------------------------------------
# 4. os / sys : 운영체제, 파이썬 환경 정보
# ---------------------------------------------------------------------
제목("4. os / sys - 시스템 정보")
print("현재 작업 폴더  =", os.getcwd())
print("이 폴더의 파일  =", os.listdir("."))
print("경로 합치기     =", os.path.join("폴더", "파일.txt"))   # OS에 맞게 / 또는 \ 사용
print("파이썬 버전     =", sys.version.split()[0])
print("운영체제        =", sys.platform)


# ---------------------------------------------------------------------
# 5. time : 시간 측정, 잠깐 멈추기
# ---------------------------------------------------------------------
제목("5. time - 시간 측정")
start = time.time()
time.sleep(0.3)                                # 0.3초 멈춤
print(f"걸린 시간 = {time.time() - start:.2f}초")


# ---------------------------------------------------------------------
# 6. json : 파이썬 자료형 ↔ 문자열(JSON) 변환
# ---------------------------------------------------------------------
제목("6. json - 데이터 변환")
data = {"이름": "철수", "점수": [90, 85]}
text = json.dumps(data, ensure_ascii=False)    # dict → 문자열
print("dict → JSON 문자열 :", text, type(text))
back = json.loads(text)                        # 문자열 → dict
print("JSON 문자열 → dict :", back, type(back))


# ---------------------------------------------------------------------
# 7. collections.Counter : 개수 세기 끝판왕
# ---------------------------------------------------------------------
제목("7. collections.Counter - 개수 세기")
votes = ["A", "B", "A", "C", "A", "B"]
c = Counter(votes)
print("투표 결과       =", c)
print("가장 많은 1개   =", c.most_common(1))


# ---------------------------------------------------------------------
# 8. 모듈 속을 들여다보는 방법
# ---------------------------------------------------------------------
제목("8. 모듈 탐색하기")
# dir(모듈) → 그 모듈 안에 무엇이 있는지 목록 보기
print("math 안의 기능 일부 :", [n for n in dir(math) if not n.startswith("_")][:10])
# help(math.sqrt) 를 실행하면 사용법 설명서가 나온다 (여기서는 __doc__ 로 대신)
print("math.sqrt 설명      :", math.sqrt.__doc__)
# 모듈 파일이 실제로 어디 있는지
print("json 모듈 위치      :", json.__file__)

print("""
[정리]
  - 표준 모듈 : 파이썬 설치 시 기본 포함 (math, random, datetime, os, json ...)
  - 외부 모듈 : pip install 이름  으로 설치 후 사용 (예: pip install requests)
  - 내가 만든 모듈 : .py 파일을 만들고 import  → 04번 파일 참고
""")
