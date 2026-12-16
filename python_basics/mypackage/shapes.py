# mypackage/shapes.py  -  도형 계산 기능을 모아 둔 모듈


def rectangle_area(w, h):
    """사각형 넓이 = 가로 x 세로"""
    return w * h


def triangle_area(base, height):
    """삼각형 넓이 = 밑변 x 높이 / 2"""
    return base * height / 2
