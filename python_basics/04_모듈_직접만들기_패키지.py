# =====================================================================
# 04. 모듈 심화 - 내가 직접 모듈과 패키지 만들어 쓰기
# =====================================================================
# 같은 폴더에 함께 있는 파일들
#
#   master/
#   ├── 04_모듈_직접만들기_패키지.py   ← 지금 이 파일 (모듈을 "사용"하는 쪽)
#   ├── mymath.py                      ← 직접 만든 모듈
#   └── mypackage/                     ← 직접 만든 패키지 (모듈들의 폴더)
#       ├── __init__.py
#       ├── greeting.py
#       └── shapes.py
#
# 핵심 개념
#   모듈   = .py 파일 하나
#   패키지 = 모듈들을 모아 둔 폴더 (__init__.py 포함)
#   import 할 때 확장자 .py 는 쓰지 않는다!  (import mymath.py  X)
# =====================================================================

import sys
import importlib


def 제목(text):
    """구분선과 함께 제목을 출력하는 도우미 함수"""
    print("\n" + "=" * 60)
    print(f"  {text}")
    print("=" * 60)


# ---------------------------------------------------------------------
# 1. 내가 만든 모듈 불러오기 - import 모듈명
# ---------------------------------------------------------------------
제목("1. import mymath")

import mymath                                   # mymath.py 파일을 불러온다

print("mymath.PI             =", mymath.PI)     # 모듈 안의 변수
print("mymath.add(3, 4)      =", mymath.add(3, 4))
print("mymath.circle_area(3) =", mymath.circle_area(3))

calc = mymath.Calculator()                      # 모듈 안의 클래스
calc.multiply(3, 7)
calc.multiply(6, 6)
print("계산 기록             =", calc.history)

# mymath.py 맨 아래 "if __name__ == '__main__':" 코드는 import 시 실행되지 않았다!
print("mymath.__name__       =", mymath.__name__, "  ← import 되면 파일 이름이 된다")
print("이 파일의 __name__    =", __name__, "  ← 직접 실행한 파일은 '__main__'")


# ---------------------------------------------------------------------
# 2. 여러 가지 import 방식
# ---------------------------------------------------------------------
제목("2. 여러 가지 import 방식")

import mymath as mm                             # 별명 붙이기
print("mm.is_even(10)        =", mm.is_even(10))

from mymath import add, PI                      # 필요한 것만 꺼내기
print("add(1, 1)             =", add(1, 1), "/ PI =", PI)

from mymath import circle_area as area          # 꺼내면서 별명 붙이기
print("area(1)               =", area(1))


# ---------------------------------------------------------------------
# 3. 패키지 불러오기 - 폴더.모듈
# ---------------------------------------------------------------------
제목("3. 패키지 (mypackage)")

# (1) 패키지.모듈 전체 경로로 불러오기
import mypackage.greeting
print("mypackage.greeting.bye('철수') =", mypackage.greeting.bye("철수"))

# (2) 패키지에서 모듈만 꺼내기
from mypackage import shapes
print("shapes.triangle_area(4, 5)     =", shapes.triangle_area(4, 5))

# (3) 모듈 안의 함수만 꺼내기
from mypackage.shapes import rectangle_area
print("rectangle_area(3, 4)           =", rectangle_area(3, 4))

# (4) __init__.py 에서 미리 꺼내 둔 함수는 패키지에서 바로 사용 가능
from mypackage import hello
print("hello('영희')                  =", hello("영희"))
print("mypackage.__version__          =", mypackage.__version__)


# ---------------------------------------------------------------------
# 4. 파이썬은 모듈을 어디서 찾을까? - sys.path
# ---------------------------------------------------------------------
제목("4. 모듈 검색 경로 sys.path")
# import 하면 아래 폴더들을 "순서대로" 뒤져서 파일을 찾는다.
# 첫 번째는 보통 "실행한 파일이 있는 폴더" → 그래서 같은 폴더의 mymath.py를 찾을 수 있었다.
for i, p in enumerate(sys.path[:4]):
    print(f"  {i}: {p}")
print("  ...")
# 다른 폴더의 모듈을 쓰고 싶다면:  sys.path.append("C:/다른/폴더")

# ※ 주의: 내 파일 이름을 random.py, math.py 처럼 표준 모듈 이름과 같게 지으면
#         표준 모듈 대신 내 파일이 불려 와서 오류가 난다!


# ---------------------------------------------------------------------
# 5. 모듈은 한 번만 로딩된다 (캐시)
# ---------------------------------------------------------------------
제목("5. 모듈 캐시 / 다시 불러오기")
# 같은 모듈을 여러 번 import 해도 실제 실행은 처음 한 번뿐. sys.modules 에 저장된다.
print("'mymath' in sys.modules =", "mymath" in sys.modules)
print("mymath is mm            =", mymath is mm, " ← 이름만 다를 뿐 같은 모듈 객체")
# 모듈 파일을 고친 뒤 실행 중에 다시 불러오고 싶다면 reload
importlib.reload(mymath)
print("importlib.reload(mymath) 완료")


print("""
[정리]
  1) 모듈 만들기   : 함수/변수/클래스를 .py 파일에 작성
  2) 모듈 쓰기     : import 파일이름  (확장자 제외)
  3) 패키지 만들기 : 폴더 + __init__.py + 모듈 파일들
  4) 패키지 쓰기   : from 패키지 import 모듈 / from 패키지.모듈 import 함수
  5) 테스트 코드   : if __name__ == "__main__": 아래에 작성
""")
