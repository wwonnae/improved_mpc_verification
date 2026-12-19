"""lanechange 패키지.

수치 재현성(docs/design/DESIGN_IMPROVED_V3.md §6): numpy·scipy에 들어 있는 OpenBLAS는 CPU에 따라 다른 계산 커널을 고른다.
v3의 I6(KKT 정밀해)는 LU 분해·행렬 곱에 BLAS/LAPACK을 쓰므로, 커널이 다르면 해의 끝자리가 달라지고 저장 결과를 비트 단위로
재현할 수 없었다(같은 Linux라도 AVX-512 커널 PC와 AVX2 커널 PC가 달랐다). 그래서 numpy가 처음 로드되기 전에 커널과 스레드 수를
고정한다. 이미 환경 변수로 정해져 있으면 그 값을 따른다.

커널 고정(Haswell = AVX2)은 x86-64에서만 한다. 다른 CPU(ARM 등)에는 그 커널이 없으므로 정하지 않고, 그 경우 저장 결과와의 비트 단위
재현은 보장하지 않는다(스레드 수 고정은 모든 CPU에서 한다).
"""
import os
import platform

if platform.machine().lower() in ("x86_64", "amd64"):
    os.environ.setdefault("OPENBLAS_CORETYPE", "Haswell")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
