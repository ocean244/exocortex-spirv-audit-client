# Exocortex SPIR-V & Vulkan CFG Audit Client

Zero-dependency Python 3 CI/CD client and GitHub Actions workflow for automated binary validation of **SPIR-V (`.spv`)** shaders and **Android `.apk` / `.zip`** packages against Vulkan 1.3/1.4 and structured Control Flow Graph (CFG) rules.

## Capabilities
- **Hardened Khronos `spirv-val` Engine**: Memory-safety hardened CFG validation (null-pointer guard in `ValidateSwitch`, off-by-one bounds guards in `ValidateLoopMerge` and `StructuredSwitchChecks`).
- **Native Archive Extraction**: Upload full Android `.apk` or `.zip` packages; embedded SPIR-V binaries are detected by extension and magic bytes (`0x07230203`).
- **GitHub Security Integration**: Native **SARIF 2.1.0** output compatible with `github/codeql-action/upload-sarif@v3` plus standalone **HTML** executive reports.
- **Strict CI Gate**: Exits with code `4` on any invalid shader when `--fail-on-invalid` is set.

## Quick Start
```bash
export EXOCORTEX_SPIRV_URL="https://YOUR_GATEWAY_ENDPOINT"
export EXOCORTEX_SPIRV_API_KEY="YOUR_ISSUED_API_KEY"

python3 spirv_audit_client.py \
  --file app-release.apk \
  --target-env vulkan1.3 \
  --sarif-out exocortex-spirv.sarif.json \
  --html-out exocortex-spirv-report.html \
  --fail-on-invalid
```

## GitHub Actions Setup
1. Copy `spirv_audit_client.py` to your repository root.
2. Copy `.github/workflows/exocortex-spirv-ci.yml` into your repository.
3. Add repository secrets `EXOCORTEX_SPIRV_URL` and `EXOCORTEX_SPIRV_API_KEY`.
