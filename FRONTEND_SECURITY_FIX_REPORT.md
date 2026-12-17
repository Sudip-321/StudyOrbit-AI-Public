# StudyOrbit AI – Frontend Dependency Security Fix Report (Phase 8.3.1)

**Project:** StudyOrbit AI – Multi-Agent AI Study Planner  
**Advisory Addressed:** `GHSA-238p-pmpm-9mq7` — *KaTeX: Existing prototype pollution can bypass trust restrictions* (`>=0.11.0 and <0.18.2`)  
**Status:** Resolved cleanly (**0 npm audit vulnerabilities** across both full and production-only dependency trees)  

---

## 1. Root Cause & Upstream Compatibility Investigation

- **Previous Installed Dependency Tree (`frontend/`):**
  - `katex@0.19.1` (top-level)
  - `mermaid@12.4.0` -> `katex@0.18.10` *(patched `>=0.18.2`)*
  - `rehype-katex@7.0.1` -> `katex@0.16.47` *(vulnerable `<0.18.2`)*
  - `remark-math@6.0.0` -> `micromark-extension-math@3.1.0` -> `katex@0.16.47` *(vulnerable `<0.18.2`)*
- **Upstream Version Audit:**
  - Verified against npm registry: `rehype-katex@7.0.1`, `micromark-extension-math@3.1.0`, `remark-math@6.0.0`, and `katex@0.19.1` are the latest upstream versions.
  - Both `rehype-katex@7.0.1` and `micromark-extension-math@3.1.0` still declare `"katex": "^0.16.0"`, causing `npm` to install nested `katex@0.16.47` copies and flag **4 low-severity vulnerabilities** (with `npm audit fix --force` proposing a breaking downgrade to `rehype-katex@1.2.0`).
- **API & Export Compatibility Check:**
  - Inspected `node_modules/rehype-katex/lib/index.js` and `node_modules/katex/package.json`: `rehype-katex` calls `katex.renderToString(value, { ...settings, displayMode, throwOnError: true })`, which retains identical exports and ESM/CJS entrypoints (`dist/katex.mjs`, `dist/katex.js`, `dist/katex.min.css`) in `katex@0.19.1`.

---

## 2. Implemented Security Fixes

1. **Targeted npm Overrides ([frontend/package.json](frontend/package.json)) & Lockfile Refresh ([frontend/package-lock.json](frontend/package-lock.json)):**
   Added scoped overrides without downgrading `rehype-katex` or forcing breaking changes on `mermaid`:
   ```json
   "overrides": {
     "rehype-katex": {
       "katex": "0.19.1"
     },
     "micromark-extension-math": {
       "katex": "0.19.1"
     }
   }
   ```
   Pruned the stale nested `node_modules/micromark-extension-math/node_modules/katex@0.16.47` package and regenerated `package-lock.json` via `npm install`, deduping both nested edges directly to `katex@0.19.1`.
2. **Defense-in-Depth Rendering & Trust Hardening ([AcademicMarkdownRenderer.tsx](frontend/src/components/learning/AcademicMarkdownRenderer.tsx)):**
   - Explicitly passed `[rehypeKatex, { trust: false }]` so untrusted LaTeX commands (such as `\href{javascript:...}`, `\url`, `\htmlClass`, `\htmlData`) cannot bypass trust restrictions.
   - Preserved `[rehypeSanitize, katexSafeSchema]` sanitization for raw HTML/Markdown blocks alongside Mermaid code rendering (`MermaidDiagramViewer`).

---

## 3. Verification Results

| Check | Command (Run inside `frontend/` or repo root) | Observed Output |
| :--- | :--- | :--- |
| Dependency Tree (`npm ls`) | `npm ls katex rehype-katex remark-math` | Exit `0` — `katex@0.19.1`, `rehype-katex@7.0.1 -> katex@0.19.1 deduped`, `remark-math@6.0.0 -> micromark-extension-math@3.1.0 -> katex@0.19.1 deduped`, `mermaid@12.4.0 -> katex@0.18.10` |
| Full Dependency Audit | `npm audit` | Exit `0` — **`found 0 vulnerabilities`** |
| Production Dependency Audit | `npm audit --omit=dev` | Exit `0` — **`found 0 vulnerabilities`** |
| Frontend Test Suite | `npx vitest run` | **11 test files passed (11)**, **64 tests passed (64)** (`11.92s`), including inline/block/fraction/matrix LaTeX, EN/HI/NE formulas, `trust: false` / XSS blocking, Light/Dark re-render & Mermaid tests in [phase7_tutor_learning.test.tsx](frontend/src/test/phase7_tutor_learning.test.tsx) |
| TypeScript & Vite Bundle | `npm run build` | **`tsc -b` 0 errors**, **`4019` modules transformed**, built cleanly in `29.31s` |
| Backend PDF & Learning Suite | `.venv\Scripts\python.exe -m pytest backend/tests/test_phase7_tutor_rag_learning.py backend/tests/test_phase8_assessments_viva.py -q -o log_cli=false` | **16 passed in 16.54s** (`studyorbit_test_db` isolated; verifies Unicode/Devanagari PDF exports for Tutor, Notes, Viva & Assessment reports) |

---

## 4. Remaining Notes & Limitations

- Because `rehype-katex@7.0.1` and `micromark-extension-math@3.1.0` still declare `"katex": "^0.16.0"` upstream, the `"overrides"` block in [frontend/package.json](frontend/package.json) should be retained until upstream releases widen their `katex` semver range to `>=0.18.2`.
- Automated unit checks run in Vitest JSDOM (`mermaid` SVG rendering mocked in unit tests per existing test harness); full visual font kerning and interactive scrolling are preserved in Vite production bundle CSS (`katex/dist/katex.min.css` and `KaTeX_*.woff2` assets verified in `dist/assets/`).
