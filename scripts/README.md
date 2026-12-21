# scripts

WSL2 환경 재현용.

1. Windows에서 `wslconfig.example` 내용을 `%USERPROFILE%\.wslconfig`로 복사 → `wsl --shutdown` → `wsl -d Ubuntu`.
2. WSL 안에서 `setup_mind2web2.sh` 실행.
3. Windows PowerShell에서 `wsl_exec.ps1 -ScriptPath <스크립트 경로>`로 WSL 스크립트 실행 가능.

```powershell
wsl.exe -d Ubuntu -- bash ~/bench/../setup_mind2web2.sh
```
