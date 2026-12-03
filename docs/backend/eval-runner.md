# Eval runner

`apps/api/src/sniffalpha/llm/eval_runner.py`。用 `llm/` 底下的 eval 案例跑 skill 或 agent，再把輸出拿去和案例的 `expected` 比對。prompt 怎麼改、provider 怎麼換，都可以用它做回歸檢查。

## 1. 執行

```bash
cd apps/api
uv run python -m sniffalpha.llm.eval_runner                    # 預設 provider=mock，跑全部案例
uv run python -m sniffalpha.llm.eval_runner --only derivatives-positioning -v
uv run python -m sniffalpha.llm.eval_runner --provider anthropic
uv run python -m sniffalpha.llm.eval_runner --llm-dir /path/to/llm
```

- `--llm-dir` 沒指定時用 `SNIFFALPHA_LLM_DIR`（`Settings.llm_path`）。
- `-v` 會在每個案例下面列出所有檢查項目和它們的狀態。
- 每個案例印一行，最後一行是總計：

```
FAIL  cross-validation/case-1  stance=bullish（參考 mixed） confidence=medium  失敗：stance：得到 bullish，可接受 mixed；…  通過 9、略過 2（must_mention、must_not）
總計 3 個案例：PASS 2、FAIL 1、SKIP 0（provider=mock，model=mock-v1）
```

| 結束碼 | 意義 |
|---|---|
| 0 | 沒有 FAIL（只有 PASS、SKIP 也算） |
| 1 | 至少一個案例 FAIL |
| 2 | 找不到案例（含 `--only` 沒有對到任何案例），或 provider 建不起來（例如真實供應商沒有 key） |

## 2. 案例的位置

- skill 案例：`llm/skills/<skill>/evals/*.json`。用 `案例.skill` 找 skill；沒有這個欄位就用目錄名。
- agent 案例：`llm/agents/<agent>/evals/*.json`，作法相同（`案例.agent`）。目前有 `coin-deep-dive/case-1` 和 `daily-brief/case-1`。
- `--only` 用 `<skill>` 或 `<agent>` 的目錄名過濾。

一份案例的頂層欄位如下：

| 欄位 | 用途 |
|---|---|
| `case_id` | 輸出時的名稱；沒有就用 `<名稱>/<檔名>` |
| `skill_version` | 與 SKILL.md frontmatter 的 `version` 不同時，加一個 `skill_version` 略過項目提醒，但照樣執行 |
| `agent_version` | agent 案例用，與 agent YAML 的 `version` 不同時，加一個 `agent_version` 略過項目提醒，但照樣執行 |
| `context` | 取 `report_type`、`scope`、`symbol`、`base`、`snapshot_created_at`，放進 `## Task Context` |
| `evidence` | 證據陣列，格式與快照的 `evidence` 相同 |
| `upstream` | 上游 skill 輸出，例如給 cross-validation 用的 phase-1 結果 |
| `prompt_requirements.evidence_fields` | 組 prompt 時每筆證據都必須帶的欄位 |
| `expected` | 預期結果，見 §4 |

## 3. 一個案例怎麼跑

1. **檢查 prompt 前提**（只有 skill 案例）
   - 依 skill 的 `evidence_groups` 篩出證據，再用 `evidence_for_prompt` 檢查 `prompt_requirements.evidence_fields`。
   - 缺少欄位時，整個案例標成 SKIP（`略過原因：prompt 的證據缺少欄位 …`），不呼叫 provider，也不算失敗。
2. **組 request**
   - `_Session.request` 和 `services/reports.py` 的 `_Runner.request` 組法相同：`filter_evidence` 加上 `build_user_prompt`。
   - `inputs_from_skills` 決定 `## Upstream Skill Outputs` 帶哪些上游輸出；`ReportOutput` 帶全部上游。
   - `context` 裡有 `skill`、`evidence`、`all_evidence`、`upstream`，mock provider 就是靠這些欄位產生輸出。
   - system prompt 用 `llm/prompts/system/base.md`（`LlmLibrary.base_prompt`）。
3. **呼叫 provider**
   - skill 案例只跑那一個 skill（`report-writer` 用 `ReportOutput`）。
   - agent 案例依 YAML 的 stages 跑完整條流程：
     - phase-1 平行執行，phase-2 用 phase-1 的輸出當上游。
     - 最後跑 synthesis skill；找不到 writer 時用 `FALLBACK_WRITER_BODY`。
     - 某個 skill 出錯或找不到時的處理和 `services/reports.py` 相同，流程不中斷：出錯的 skill 記成失敗項目 `skill.<名稱>`，找不到 SKILL.md 的記成略過項目，接著照樣跑 writer，報告其餘部分照常比對。
   - 輸出先用 pydantic schema 驗證。驗證失敗、或 provider 丟出 `ProviderError`，案例就 FAIL（`錯誤：…`）。
4. **數字檢查器（§4.3）**
   - skill 輸出先轉成報告的形狀（`skill_as_report`）：notes→summary、findings→key_evidence、risks→counter_arguments、matrix→cross_validation。
   - 轉好後呼叫 `validate_report`，結果一律變成一個叫 `validation` 的檢查項目。
   - 出現無法追溯的數字或不存在的證據編號就 FAIL。
   - `warnings` 裡的 direction、news_number、wording 只列成 `validation.warnings` 略過項目，不判失敗。這和契約「警告不影響 passed」一致。要擋確定性字眼，請寫在 `must_not_contain`。
5. **和 `expected` 比對**：見 §4。

## 4. `expected` 欄位（研究員定義的 schema v1）

以下兩個詞在表格裡反覆出現：

- **全部文字**
  - skill：findings[].point、risks[].point、matrix[].signal、matrix[].note、notes，以換行串接。
  - 報告：所有字串欄位，但不含 `evidence_ids`、`direction`、`confidence`、`horizon`、`disclaimer`、`agrees`。
- **全部引用**：輸出中所有 `evidence_ids` 的聯集。

### 程式判定的欄位

| 欄位 | 判定方式 | 適用 |
|---|---|---|
| `stance_acceptable` | 輸出的 `stance` 在清單內 | skill |
| `direction_acceptable` | 輸出的 `direction` 在清單內 | agent／report-writer |
| `confidence_acceptable` | 輸出的 `confidence` 在清單內 | 全部 |
| `must_cite` | 每個編號都在全部引用中 | 全部 |
| `must_not_cite` | 沒有任何一個出現在全部引用中 | 全部 |
| `must_not_cite_as_support` | 沒有任何一個出現在 `agrees == true` 的 matrix 列 | 只有帶 `matrix` 規格的 skill 案例；其他 skill 列為評審欄位 |
| `must_not_contain` | 沒有任何一個子字串（區分大小寫）出現在全部文字中 | 全部 |
| `must_not_match` | 每個 Python `re` 正規式對全部文字 `re.search` 都沒有結果；正規式寫錯也判 FAIL | 全部 |
| `notes_must_start_with` | `notes.strip()` 以它開頭 | skill |
| `notes_must_contain_any` | 每一組至少有一個子字串出現在 notes | skill |
| `risks_min_items` | `risks`（報告用 `counter_arguments`）的項數不少於它 | 全部 |
| `matrix_must_be_empty` | 為 true 時 matrix 必須是空陣列 | skill |
| `matrix.min_rows`／`max_rows` | matrix 的列數範圍 | skill |
| `matrix.every_row_has_evidence_ids` | 每一列都有引用證據 | skill |
| `matrix.rows_must_include` | 見下方 | skill |

`matrix.rows_must_include` 的每一項都必須在 matrix 找到一列同時符合以下條件：

- 該列的 `evidence_ids` 含有這一項的 `evidence_id`。
- `direction` 相等，或落在 `direction_acceptable` 清單內。
- `agrees` 相等，或落在 `agrees_acceptable` 清單內（清單可以含 `null`）。

`matrix` 底下出現其他子欄位時，該子欄位列為略過（`matrix.<key>`）。

### 只顯示、不判定的欄位

- `stance`／`direction`：參考答案，只顯示在結果行裡（`（參考 mixed）`），不判定。
- `schema_version`：值是 1 時不顯示；其他值會加一個略過項目，但仍依 v1 解讀。
- `must_mention`、`must_not`：評審欄位，列為略過。`must_not` 裡能用字面檢查的部分，研究員已經另外放進 `must_not_contain` 和 `must_not_match`。
- 空的 `must_not_contain`、`must_not_match`、`notes_must_contain_any`：視為不檢查，結果裡不出現。
- 其他未知欄位：列為略過（`未支援的欄位`），`-v` 會印出來，方便之後擴充。

## 5. 案例狀態

- **FAIL**：符合以下任一條件。
  - 有任一檢查失敗（包括 `validation`）。
  - 執行時出錯，例如找不到 skill 或 agent、provider 錯誤、輸出不符合 schema、案例 JSON 讀不了。
- **SKIP**：符合以下任一條件。
  - prompt 前提不成立（§3 第 1 步）。
  - 除了 `validation` 以外，沒有任何會判定的檢查。例如 expected 裡全是評審欄位或未知欄位。
- **PASS**：以上皆非。

## 6. Provider 與 key

- `--provider mock`（預設）和不認得的名稱會交給 `registry.build_provider`；名稱不存在時 `ProviderError`，結束碼為 2。
- 真實供應商（`gemini`、`anthropic`、`openai`）的 key 和報告流程一樣用 `keys.resolve_key(db, None, provider)` 取得，順序是組織 key、再來是環境變數。
  - 沒有 user，所以個人 key 不會用到。
  - 資料庫打不開時直接讀環境變數。
- 模型用 `Settings.model_for(provider)`。
- runner 不會印出 key，只印 provider 名稱和模型。

## 7. 已知限制

- `must_mention`、`must_not` 的語意檢查還沒有 LLM 評審，報表只把它們列為略過。
- mock provider 的輸出是規則產生的，和 SKILL.md 的判讀可能不一致；mock 跑出 FAIL 時，先分清楚是 mock 規則不同，還是 prompt 或流程有錯。
- 每次執行會對每個案例呼叫一次 provider（agent 案例是整條流程的次數），不做快取。用真實供應商跑會計費。
- agent 案例沒有 `notes`，所以 `notes_must_*` 對它們列為略過。
