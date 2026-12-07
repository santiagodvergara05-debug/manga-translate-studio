# 🌌 Manga Translate Studio

**만화, 코믹스, 웹툰을 번역하고 검토하기 위한 데스크톱 작업 공간입니다.**

[![라이선스](https://img.shields.io/badge/라이선스-Apache_2.0-blue.svg)](https://opensource.org/licenses/Apache-2.0)
[![인터페이스 언어](https://img.shields.io/badge/인터페이스%20언어-10-7b61ff)](../../locales/index.json)
[![Windows](https://img.shields.io/badge/Windows-사용%20가능-2ea44f)](#platform-availability)
[![macOS](https://img.shields.io/badge/macOS-출시%20예정-lightgrey)](#platform-availability)
[![Linux](https://img.shields.io/badge/Linux-출시%20예정-lightgrey)](#platform-availability)
[![자매 프로젝트](https://img.shields.io/badge/자매_프로젝트-Manga_Cleaner_Studio-ff007f)](https://github.com/NeTRuNNeRGLiTCH/manga-cleaner)

---

## 📖 소개

Manga Translate Studio는 만화 페이지를 번역하고, 결과를 검토하며, [Manga Cleaner Studio](https://github.com/NeTRuNNeRGLiTCH/manga-cleaner)에서 사용할 텍스트 스크립트를 준비하도록 도와줍니다. 또한 번역 없이 페이지의 텍스트만 전사(추출)할 수 있어 프로젝트에 맞는 작업 방식을 자유롭게 선택할 수 있습니다.

인터페이스는 10개 언어로 제공됩니다. 번역에 사용되는 원본 및 대상 언어와 별개로 인터페이스 언어를 독립적으로 설정할 수 있습니다.

### <a id="platform-availability"></a>지원 플랫폼

패키지된 애플리케이션은 현재 **Windows**에서 사용할 수 있습니다. macOS 및 Linux용 패키지는 아직 제공되지 않습니다.

---

## 🖥️ 스튜디오 작업 흐름

![MANGA TRANSLATE STUDIO UI](../Ui.png)

> **이미지 안내:** 이 스크린샷의 만화 컷은 애플리케이션 인터페이스와 번역 작업 흐름을 시연하기 위한 목적으로만 포함되었습니다. 해당 아트워크의 저작권은 원저작자에게 있습니다.

---

## ✨ 주요 기능

- **번역 또는 전사:** 페이지 번역을 진행하거나 번역 없이 화면에 보이는 텍스트만 추출할 수 있습니다.
- **페이지별 검토:** 번역 결과를 수정하고, 대체 번역안을 비교하며, 각 페이지의 진행 상태를 관리할 수 있습니다.
- **일괄(배치) 작업 처리:** 페이지를 순차적으로 번역하면서 나머지 작업이 계속 진행되는 동안 완료된 페이지를 먼저 검토할 수 있습니다.
- **읽기 환경 설정:** 만화 매체 유형, 원본 및 대상 언어, 선택적 텍스트 읽기 설정을 지정할 수 있습니다.
- **번역 가이드라인 맞춤 설정:** 스타일 및 용어 규칙을 추가하고, AI가 처리할 텍스트 유형과 주석을 선택할 수 있습니다.
- **저장된 공급자 프로필 사용:** 공급자 계정, 인증 정보, 모델 및 지원 설정을 개별 프로필로 분리해 관리할 수 있습니다.
- **사용량 및 비용 확인:** 설정 가능한 공급자 요율을 기준으로 사용 가능한 토큰 사용량과 로컬 예상 비용을 확인할 수 있습니다.
- **작업물 내보내기:** Manga Cleaner 스크립트, 일반 텍스트 파일 또는 Word 문서로 내보낼 수 있습니다.
- **편리한 캔버스 조작:** 긴 페이지를 스크롤하고, Ctrl 또는 Alt + 마우스 휠로 확대/축소하며, Space 키를 누른 채 화면을 이동하고, 마우스 휠 클릭으로 배율을 초기화할 수 있습니다.

현재 지원되는 AI 공급자는 Google Gemini와 Ollama입니다. 공급자 사용 가능 여부 및 모델 기능은 각 공급자의 설정에 따라 달라집니다.

---

## 🤝 관련 프로젝트 및 크레딧

Manga Translate Studio는 [Manga Cleaner Studio](https://github.com/NeTRuNNeRGLiTCH/manga-cleaner)의 자매 프로젝트로, 디자인 언어와 파일 규칙을 공유합니다.

- **[NeTRuNNeRGLiTCH](https://github.com/NeTRuNNeRGLiTCH):** Manga Cleaner Studio 및 기본 스튜디오 아키텍처 개발자.
- **[MavikBow](https://github.com/MavikBow):** Manga Cleaner Studio v3.2.0에 도입된 멀티태스킹 배치 대기열 시스템, 다크 테마 안정화 및 UI 개선 아키텍처의 원작자.
- **[santiagodvergara05-debug](https://github.com/santiagodvergara05-debug):** Manga Cleaner Studio 핵심 기여자이자 Manga Translate Studio의 수석 아키텍트.

---

## 🧑‍💻 개발자 및 기여자

소스 코드 설정, 프로젝트 디렉터리 구조, 패키징 안내, 공급자 기여 가이드 및 Pull Request 확인 사항은 [CONTRIBUTING.md](../../CONTRIBUTING.md)에서 확인할 수 있습니다. 인터페이스 언어 번역 기여는 [TRANSLATION.md](../../TRANSLATION.md)를 참고해 주세요.

## 📜 라이선스

**Apache License 2.0**에 따라 배포됩니다. 자세한 내용은 [LICENSE](../../LICENSE)를 확인하세요.