# =====================================================================
# mypackage/__init__.py
# =====================================================================
# 패키지(package) = 모듈(.py 파일)들을 모아 놓은 "폴더"
#
#   mypackage/
#   ├── __init__.py     ← 이 파일. "이 폴더는 패키지입니다" 라는 표시 + 초기화 코드
#   ├── greeting.py     ← 모듈 1
#   └── shapes.py       ← 모듈 2
#
# import mypackage 할 때 이 파일이 가장 먼저 실행됩니다.
# 여기서 자주 쓰는 함수를 미리 꺼내 두면, 사용하는 쪽에서 더 짧게 쓸 수 있어요.
#   예) from mypackage import hello   (mypackage.greeting.hello 대신)
# =====================================================================

from .greeting import hello          # 앞의 점(.) = "같은 패키지 안의" 라는 뜻
from .shapes import rectangle_area

__version__ = "0.1"

# from mypackage import *  를 했을 때 가져갈 이름 목록
__all__ = ["hello", "rectangle_area"]
