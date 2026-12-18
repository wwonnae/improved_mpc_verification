"""Windows 기준 재계산본을 CI 로그에서 만든다.

배경: 같은 코드·같은 입력이라도 Windows와 Linux는 수학 라이브러리(cos·sin·tan 등)가 달라 실수값 끝자리가 다르다. 이 저장소의 작업
환경은 Linux라 Windows 재계산본을 직접 만들 수 없고, CI 아티팩트 저장소에도 접근할 수 없다. 그래서 CI `results-check`의 windows 잡이
`CHECK_DUMP_B64=1`로 불일치한 폴더의 재계산본(각 스크립트 `--check`가 만든 `_check_*` 파일)을 로그에 남기게 하고, 그 로그로 만든다.

- 입력: windows 잡 로그(텍스트, `gh api repos/<repo>/actions/jobs/<job id>/logs`로 받은 것), 잡 정보(run id, job id, 커밋).
- 출력: lanechange/results/anomaly/windows_reference/<원본 폴더 이름>/ — 원본 폴더를 복사한 뒤, 로그의 재계산 파일로 같은 이름의 파일을 바꾼다.
  env.json은 출처(CI 잡, 커밋, 로그에 기록된 러너 환경)로 바꾼다. 파일마다 로그에 적힌 sha256과 복원한 내용이 같은지 확인한다.
- 같은 폴더가 이미 있으면 덮어쓰지 않는다.

사용(저장소 루트):
    python analysis/anomaly/make_windows_reference.py <로그 파일> --run <run id> --job <job id> --commit <커밋>
"""
import argparse
import base64
import gzip
import hashlib
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "lanechange" / "results" / "anomaly"
OUT_ROOT = RES / "windows_reference"
_TS = re.compile(r"^\d{4}-\d\d-\d\dT[\d:.]+Z ")


def parse(log_text: str) -> dict:
    """로그에서 {폴더: {파일 이름: (sha256, bytes)}}를 복원한다."""
    out, cur, buf = {}, None, []
    for line in log_text.splitlines():
        line = _TS.sub("", line, count=1)
        if line.startswith("[DUMP-BEGIN] "):
            key, sha, _ = line[len("[DUMP-BEGIN] "):].split(" ")
            cur, buf = (key, sha.split("=", 1)[1]), []
        elif line.startswith("[DUMP] ") and cur:
            buf.append(line[len("[DUMP] "):])
        elif line.startswith("[DUMP-END] ") and cur:
            raw = gzip.decompress(base64.b64decode("".join(buf)))
            if hashlib.sha256(raw).hexdigest() != cur[1]:
                raise SystemExit(f"sha256 불일치: {cur[0]}")
            folder, fname = cur[0].split("/", 1)
            out.setdefault(folder, {})[fname] = raw
            cur = None
    return out


def runner_env(log_text: str) -> dict:
    """'Record environment' 단계가 남긴 플랫폼·파이썬·패키지 줄을 모은다."""
    lines = [_TS.sub("", x, count=1) for x in log_text.splitlines()]
    plat = next((x for x in lines if x.startswith("Windows-")), None)
    pkgs = sorted({x for x in lines if re.match(r"^[A-Za-z0-9_.\-]+==[\w.+\-]+$", x)})
    return dict(platform=plat, packages=pkgs)


def build(log_path: Path, run: str, job: str, commit: str) -> list:
    text = log_path.read_text(encoding="utf-8", errors="replace")
    dumps = parse(text)
    made = []
    for folder, files in sorted(dumps.items()):
        src = RES / folder
        out = OUT_ROOT / folder
        if out.exists():
            raise SystemExit(f"이미 있음: {out} (덮어쓰지 않는다)")
        shutil.copytree(src, out)
        for fname, raw in files.items():
            assert fname.startswith("_check_"), fname
            (out / fname[len("_check_"):]).write_bytes(raw)
        env = dict(purpose="Windows 기준 재계산본(원본과 같은 코드·같은 입력, CI windows 잡의 --check 재계산 결과)",
                   source=dict(workflow="results-check", run_id=run, job_id=job, commit=commit,
                               files=sorted(f[len("_check_"):] for f in files)),
                   runner=runner_env(text))
        (out / "env.json").write_text(json.dumps(env, ensure_ascii=False, indent=2), encoding="utf-8")
        made.append(out)
    return made


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("log")
    ap.add_argument("--run", required=True)
    ap.add_argument("--job", required=True)
    ap.add_argument("--commit", required=True)
    a = ap.parse_args()
    for out in build(Path(a.log), a.run, a.job, a.commit):
        print("만듦:", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
