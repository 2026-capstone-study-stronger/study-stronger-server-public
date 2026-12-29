# API 명세 확인

[로컬 실행 안내](../README.md#로컬-실행)로 서버를 시작한 뒤 `http://127.0.0.1:8000/docs`에서 API를 확인합니다. 이 스냅샷의 OpenAPI JSON은 `http://127.0.0.1:8000/openapi.json`에서 내려받을 수 있습니다.

앱의 API 기준 주소는 `http://127.0.0.1:8000/api/v1`입니다. 로그인 이후 개인 학습 API를 호출하려면 서비스 access token을 `Authorization: Bearer <token>` 헤더에 보냅니다. 클라이언트 예시는 [flutter_example](../flutter_example/)에 있습니다.
