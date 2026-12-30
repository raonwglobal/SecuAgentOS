# 실행 시점 패키지 트리 무결성 검증 v1

## 목적
서명된 아카이브 검증 이후 설치 디렉터리에서 발생하는 파일 변조를 실행 전에 탐지한다.

## 기준값
- PackageRecord는 설치 시점의 `installed_tree_digest`를 보관한다.
- 정규화된 트리 해시는 상대 경로, 항목 종류(디렉터리/일반 파일), 실행 권한 비트, 파일 내용 SHA-256을 포함한다.
- 디렉터리와 파일은 경로 순으로 정렬하고 canonical JSON으로 직렬화한다.
- 심볼릭 링크, 특수 파일, 스캔 중 inode 변경은 거부한다.
- 원본 아카이브 digest(`manifest.artifact_digest`)와 설치 트리 digest는 서로 다른 값이며 별도로 유지한다.

## 실행 경계
- PackageManager.install()에서 설치 트리 digest를 저장한다.
- PackageManager.execute()는 ACTIVATED 상태 확인 후 Sandbox 호출 직전에 트리 digest를 다시 계산한다.
- 불일치, 누락, 스캔 오류는 fail-closed 처리한다. Sandbox 실행을 호출하지 않고 패키지를 QUARANTINED로 전환하며 감사 이벤트 `package_integrity_failure`를 남긴다.
- 격리된 패키지는 별도 승인·복구 절차 없이는 실행할 수 없다.

## 검증
내용 변경, 파일 추가/삭제, 심볼릭 링크 삽입, 실행 권한 변경 및 정상 실행 경로를 테스트한다.

## 제한 사항
이 검증은 실행 직전의 스냅샷 비교다. 스캔과 실제 프로세스가 파일을 여는 사이의 경쟁(TOCTOU)을 완전히 제거하지 않는다. 배포된 읽기 전용 트리, root 소유권, OS Sandbox의 읽기 전용 bind mount와 함께 사용해야 하며, 향후 immutable filesystem 또는 fd 기반 실행으로 강화해야 한다.
