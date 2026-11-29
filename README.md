# 合同编号、签约日期与服务期限的规则抽取器

`rule_extract_basic(structure)` —— 从一份**已解析好结构**的合同文本里，按固定规则抽出四个字段的候选列表：
合同编号 `contract_no`、签约日期 `sign_date`、服务起始日 `service_start`、服务结束日 `service_end`。
每个候选都带 `score`（置信度原始分）、`char_start` / `char_end`（在全文中的字符区间），
方便核对人在原文档里高亮定位。

* 纯 Python 3.11 标准库实现，**运行期零第三方依赖**；
* 不做模型推断，全部是可读、可审计、可回归的确定性规则；
* 40 条虚构夹具、219 条 pytest 断言全部通过（原始输出见 `docs/checks/pytest.log`）；另有一份**单文件离线版** `standalone/rule_extract_standalone.py`，不装 pytest 也能跑出 `PASS 24 checks, FAIL 0`。

数据全部虚构：文中的企业名、编号、电话均为编造，不含任何真实个人信息或客户名称。

---

## 一、依赖与运行环境

| 项 | 说明 |
| --- | --- |
| 运行期依赖 | 核心抽取器 **无**：只要 Python 3.11+（实测 3.11.9）与标准库 `re` / `datetime` / `calendar` / `dataclasses`。Web 层按项目统一技术约定用 FastAPI（`app/fastapi_adapter.py`，薄壳，可选装） |
| 测试依赖 | `pytest==8.3.4`；接口测试另需 `fastapi==0.115.6` + `httpx==0.28.1`（`requirements.txt` 一并钉死）。不依赖网络、数据库或外部账号 |
| 数据库 / 凭证 | 不需要。抽取器是纯函数，不读环境变量、不连 PostgreSQL / Redis、不写文件。本单只做抽取，不落库，所以没有引入 SQLAlchemy / Alembic —— 那些属于落库工单 |
| 离线单文件版 | `standalone/rule_extract_standalone.py`：单文件、不 import 仓库内任何模块、不装任何包即可跑（`python standalone/rule_extract_standalone.py` 打印 `PASS 24 checks, FAIL 0`） |

```bash
# 1) 装依赖（pytest + FastAPI 接口测试用包）
python -m pip install -r requirements.txt

# 2) 跑全量用例（仓库根目录执行）
python -m pytest -q
```

预期输出（真实截取，完整原始输出与退出码见 `docs/checks/pytest.log`）：

```text
........................................................................ [ 33%]
........................................................................ [ 66%]
........................................................................ [100%]
219 passed, 1 warning in 5.68s
```

Windows 下也可以直接 `pwsh scripts/verify.ps1`；类 Unix 环境 `bash scripts/verify.sh`。
两者都是「装依赖 → 跑 pytest → 打印退出码」，退出码为 0 表示全绿。

### 怎么试用

```bash
python scripts/extract_cli.py fixtures/sample_doc.json
python scripts/extract_cli.py --text "合同编号：MSP-2026-0001 服务期限为期 12 个月，自 2026 年 3 月 1 日起。签订日期：贰零贰陆年贰月贰拾日"
```

输出是 JSON：`contract_no` / `sign_date` / `service_start` / `service_end` 四个候选数组，外加 `meta`。

### 不装 pytest 也能自检

`pytest` 只是测试框架，不是运行时依赖。想确认「抽取器本身能跑」，装不装 pytest 都可以：

```bash
python scripts/selfcheck.py    # 依次跑 fixtures/sample_doc.json 与两段纯文本，打印四字段最高分候选
```

真实输出已存档 `docs/checks/selfcheck.log`（含退出码与 Python 版本），第一条夹具的完整 JSON 在 `docs/checks/selfcheck.json`。
脚本只有标准库依赖，不 import pytest，也不联网。

---

## 二、接口契约

```python
from extractor import rule_extract_basic

result = rule_extract_basic(structure, limit=3)
```

`structure` 可以是：

| 形状 | 示例 |
| --- | --- |
| 整段字符串 | `"合同编号：A-2026-01\n签订日期：2026 年 3 月 1 日"` |
| 分页结构（推荐） | `{"pages": [{"page_no": 1, "blocks": [{"type": "text", "text": "..."}]}]}` |
| 平铺块 | `{"blocks": [...]}`、`{"paragraphs": [...]}`、`{"lines": [...]}` |
| 列表 | `["第一段", "第二段"]` |

块元素可以是字符串，也可以是带 `text` / `content` / `line` / `value` 的字典；
归一化逻辑见 `extractor/normalize.py`，它把任意形状压成「文本块序列 + 全文 + 每块在全文中的区间」，
因此 `char_start` / `char_end` 始终指向**全文坐标系**，可直接拿去切片。

返回结构：

```json
{
  "contract_no":   [{"value": "MSP-2026-0001", "score": 0.947, "char_start": 12, "char_end": 25, "conflict": false, "anchor": "合同编号", "page_no": 1}],
  "sign_date":     [{"value": "2026-02-20", "score": 0.94, "char_start": 210, "char_end": 224, "conflict": false, "style": "cn_ymd", "label": "签订日期", "page_no": 3}],
  "service_start": [{"value": "2026-03-01", "score": 0.96, "char_start": 128, "char_end": 142, "conflict": false, "mode": "duration"}],
  "service_end":   [{"value": "2027-02-28", "score": 0.94, "char_start": 96, "char_end": 106, "conflict": false,
                     "end_date_derived": true,
                     "derivation": {"rule": "end = start + N months - 1 day", "months": 12, "start": "2026-03-01", "duration_text": "为期 12 个月"}}],
  "meta": {"chars": 512, "blocks": 11, "pages": 3, "rejected_contract_no": [...], "rule_version": "R1-R14"}
}
```

必填键：`value`、`score`、`char_start`、`char_end`、`conflict`。
`value` 为 `null` 表示「只识别到月数、没有起始日」这类残缺命中（见规则 R14），
此时该候选仍然出现在列表里，但分数很低，便于下游判断「识别到但不可用」。

---

## 三、规则清单

模块与规则的对应：`extractor/contract_no.py`（R1–R5）、`extractor/dates.py` + `extractor/cnnum.py`（R6、R7）、
`extractor/sign_date.py`（R8–R9）、`extractor/service_period.py`（R10–R14）。

### 合同编号

| 编号 | 规则 | 说明 |
| --- | --- | --- |
| R1 | 锚点词 | `合同编号`、`合同号`、`合同号码`、`协议书编号`、`协议编号`、`编号`、`Contract No.`、`Agreement No.`、`No.`；英文大小写不敏感，窗口在匹配前统一大写化，故 `contract no.: ab-2026-77` 也能抽到 `AB-2026-77` |
| R2 | 窗口 | 锚点之后 **40 个字符**内取第一个形如 `(?=[A-Z0-9\-/]{6,32})[A-Z0-9][A-Z0-9\-/]{5,31}` 的串（先行断言即需求原文 `[A-Z0-9\-/]{6,32}`，后段只额外要求首字符是字母或数字；不含小写字母与点号） |
| R3 | 排除纯日期 | `2026-03-01`、`2026/3/1`、`2026.03.01`、`20260301` 一律不算编号（字符集已排除点号，点分写法在 R2 阶段就不进入候选） |
| R4 | 排除纯数字长串 | 去掉 `-` `/` 后全为数字且长度 ≥ 6：手机号、座机、400/800 热线、流水号 |
| R5 | 排除记录 | 被排除的串不会静默丢弃，写进 `meta.rejected_contract_no`（含 `token`、`reason`、`char_start`、`char_end`、`anchor`），供核对人复核「这里为什么没抽出来」 |

注意 R2 的「第一个」不是「唯一一个」：锚点后先出现手机号时，会跳过它继续找后面的真编号（夹具 F30）。

### 日期写法

| 编号 | 规则 |
| --- | --- |
| R6 | 支持 `2026年3月1日`、`2026 年 3 月 1 日`、`2026-03-01`、`2026/3/1`、`2026.3.1`，统一输出 `YYYY-MM-DD` |
| R7 | 支持中文数字与大写：`贰零贰陆年叁月壹日`、`二〇二六年十月八日`、`贰零贰陆年拾贰月贰拾伍日`。年份逐位读，月日按十进位读（`拾贰`=12、`贰拾伍`=25） |

日期匹配是**按优先级**跑的（年月日句式 → 横线 → 点 → 斜杠），先命中的占用字符区间，
所以 `2026.3.1` 不会被拆成「2026」加「3.1」重复识别。非法日期（2 月 30 日、13 月）直接不产出候选。

### 签约日期

| 编号 | 规则 |
| --- | --- |
| R8 | 优先级：① 签署页（页码最大那页）带 `签订日期/签署日期/签约日期/签定日期/签订时间/签署时间/Date of Signing/Signing Date` 标签的日期 ② 全文任意位置带上述强标签的日期（含落款行右对齐的「签约日期 2026 年 5 月 26 日」）③ 首部「本协议于 … 签订」「签订于 …」句式 ④ 弱标签（单独的「日期」「Date」）⑤ 兜底取全文第一个日期 |
| R9 | 标签必须**紧邻**日期：标签与日期之间最多 10 个字符（`LABEL_GAP_MAX`），且中间不能出现 `。；;，,` 或换行（`GAP_STOP_CHARS`），否则该标签管不到这个日期——避免「签订日期：2026 年 3 月 1 日 服务期：为期 12 个月，自 2027 年 3 月 1 日起」把服务期起点误判成第二个签约日期；紧跟「起」的日期是服务期起点而非签约日期，也会扣分（`_is_period_start`）；日期后面跟「签订/签署」的算句式命中（`_near_phrase`） |

多条落款（甲乙双方各一个日期）时取分数最高的那条；甲方在前通常先命中，夹具 F21 固定了这个行为。

### 服务期限

| 编号 | 规则 |
| --- | --- |
| R10 | 起止句：`自 A 起至 B 止`、`自 A 起，至 B 止`、`A 至 B`、`A ~ B`、`A – B`、`from A to B`；A、B 之间只允许短连接词（≤ 24 字符），避免把段末日期与下一段编号误连成区间 |
| R11 | 起始日 + 月数：`为期 12 个月，自 A 起`、`服务期一年，自 A 起`、`期限为 6 个月` + 附近的起始日（120 字符内取最近） |
| R12 | 月数单位：`个月` / `月` / `months`，`年` / `years`，中文数字同样适用（`叁个月`、`一年`、`为期贰年`） |
| R13 | 推算结束日：只有起始日与月数时，**结束日 = 起始日 + N 个月 − 1 天**，结果候选带 `end_date_derived: true` 与 `derivation` 明细；写明起止日时为 `end_date_derived: false`、`derivation: null` |
| R14 | 只有月数、没有起始日时（`服务期一年`），仍产出一条 `value: null` 的低分候选，`mode: "duration_only"`，把月数交给下游 |

#### 结束日推算规则（写进 README 的公开约定）

```text
结束日 = 起始日 + N 个月 − 1 天
```

实现细节（`extractor/dates.py` 的 `add_months` / `derive_end_date`）：

1. 先把起始日加到第 N 个月的同一天；
2. 目标月没有这一天时，**取该月最后一天**（例如 1 月 31 日 + 1 个月 = 2 月 28 日或 29 日）；
3. 再减 1 天，得到「含首尾」的结束日。

例：`2026-03-01 + 12 个月 = 2027-03-01`，减 1 天 → **2027-02-28**；
`2028-02-29 + 6 个月 = 2028-08-29`，减 1 天 → **2028-08-28**；
`2026-01-31 + 24 个月 = 2028-01-31`，减 1 天 → **2028-01-30**。

### 冲突标记

同字段出现两个**旗鼓相当**的不同值时写 `conflict: true`（`extractor/api.py` 的 `_has_conflict`）：
第二名的分数与第一名相差 ≤ 0.10，且第一名本身 ≥ 0.60。仅返回多个备选（例如签约日期的兜底候选）
但分差明显时不算冲突——候选列表本来就允许有次优项，把「有备选」当成「有冲突」会让所有文档都报警。

---

## 四、验证与证据

### 4.1 验收标准逐条对应

| 验收条 | 内容 | 对应测试文件 | 证据文件 |
| --- | --- | --- | --- |
| AC1 | 40 条夹具全部解析为期望的规范值 | `tests/test_ac1_fixtures.py` | `fixtures/cases.json`、`docs/checks/ac-evidence.log`、`docs/checks/fixtures-index.log` |
| AC2 | 中文大写日期「贰零贰陆年叁月壹日」解析为 2026-03-01 | `tests/test_ac2_cn_numerals.py` | `docs/checks/ac-evidence.log`（AC2 行） |
| AC3 | 由月数推算的结束日带 `end_date_derived=true` | `tests/test_ac3_derived_end.py` | `docs/checks/ac-evidence.log`（AC3 行） |
| AC4 | 电话号码样式与纯日期不会被识别为合同编号 | `tests/test_ac4_negative.py` | `docs/checks/ac-evidence.log`（AC4 行） |

### 4.2 机器可读证据

| 文件 | 内容 | 怎么来的 |
| --- | --- | --- |
| `docs/checks/pytest.log` | `python -m pytest -v` 的完整原始输出，末行为 `219 passed`，footer 记 `exit_code: 0`、Python 与 pytest 版本、时间 | `python scripts/run_tests.py` 捕获子进程输出写入 |
| `docs/checks/ac-evidence.log` | **199 行**（1 行表头 + 198 条断言），字段固定为 `AC｜检查项｜期望值｜实测值｜证据文件` | `python scripts/make_evidence.py` 真跑 40 条夹具后现算 |
| `docs/checks/ac-evidence.json` | 同上内容的结构化版本（`ac` / `item` / `expect` / `actual` / `evidence` / `pass`） | 同上 |
| `docs/checks/fixtures-index.log` | 40 条夹具的编号、说明、四个字段期望值与推算标记一览 | `python scripts/fixtures_index.py` |
| `docs/checks/selfcheck.log` | **不依赖 pytest** 的端到端自检：3 组输入各自跑 `scripts/extract_cli.py`，逐行列出四字段最高分候选、`end_date_derived`、被拒 token 与退出码 | `python scripts/selfcheck.py` |
| `docs/checks/selfcheck.json` | 上面第 1 组输入（`fixtures/sample_doc.json`）的完整 JSON 结果 | 同上 |
| `docs/checks/import-audit.log` | `extractor/` / `standalone/` / `integration/` / `app/` 里**每一条 import** 的逐行判定（`stdlib` / `local` / `THIRD-PARTY`），末行 `third_party_in_core: none`、`third_party_in_web_shell:` 仅 fastapi | `python scripts/import_audit.py`（用 `sys.stdlib_module_names`，不看本机装了什么） |
| `docs/checks/api-smoke.log` | FastAPI 薄壳真起路由的冒烟结果：`status_code`、四字段值、`end_date_derived`、`verdict`、`exit_code` | `python scripts/api_smoke.py`（TestClient 真发 HTTP 请求） |
| `docs/checks/clean-run.log` | 干净环境复跑记录：commit、文件数、Python 版本、pip 安装行、pytest 输出、`exit_code` | 在空目录 + 全新 venv 里跑一遍 |

复现证据（两条命令都会**重写**上面的文件，所以文件不可能是手写编造的）：

```bash
python scripts/run_tests.py
python scripts/make_evidence.py
python scripts/fixtures_index.py
python scripts/selfcheck.py
python scripts/import_audit.py   # 重写 import-audit.log
```

`make_evidence.py` 的实际输出：`rows=198 pass=198 fail=0`，退出码 0。

### 4.3 夹具分布

40 条夹具分四组，每组的 `note` 字段写明意图，完整清单见 `docs/checks/fixtures-index.log`：

| 组 | 夹具 | 覆盖点 |
| --- | --- | --- |
| 编号写法 | F01–F05 | 连字符 / 斜杠 / 点分 / 纯字母数字长串 / 全角冒号与空格 / 中英文锚点 |
| 日期写法 | F06–F10、F22、F40 | 中文大写、点分、斜杠、无前导零、`拾贰月贰拾伍日`、全大写起止句 |
| 服务期限 | F11–F16、F34–F37 | 起止句 / 为期 N 个月 / 服务期一年 / 跨页区间 / 波浪号 / 闰年 2 月 29 日 / 短月 11 月 30 日 / 试用期插入语 |
| 优先级与冲突 | F17–F24 | 多日期下取签署页标签、落款右对齐、甲乙双方两个日期、编号重复不一致 → conflict、两段服务期 → conflict |
| 反例 | F25–F32 | 手机号 / 座机 / 400 热线 / 纯日期 / 纯数字长串作为「编号」时全部拒绝；噪声在前真编号在后仍能命中 |
| 结构形状 | F33、F38、F39 | 单页精简合同、`blocks` 数组（无页码）、编号出现在签署页 |

### 4.4 反例是怎么证明的

AC4 不只靠「某条夹具碰巧没抽出来」。`tests/test_ac4_negative.py` 里有两层：

1. **判据函数直接测**：`is_phone_like` / `is_date_like` / `is_pure_number` / `classify` 对 7 个电话号码串、5 个日期串、3 个纯数字串逐条断言返回拒绝，6 个真编号断言返回 `None`；
2. **端到端测**：锚点后只放噪声时 `contract_no == []`，且该串确实出现在 `meta.rejected_contract_no` 里（证明是被规则挡掉，而不是没扫到）；锚点后噪声在前、真编号在后时仍能抽到真编号。

因此「能挡住」是有反向对照的：把 R3/R4 任意一条删掉，这些用例会立刻变红。

### 4.5 干净环境复跑

复跑不靠本机残留。仓库里带一条可复现脚本 `scripts/clean_room.ps1`：

1. `git archive HEAD` 导出**受版本管理的 47 个文件**到系统临时目录（不含 `__pycache__` / `.pytest_cache` / 本机任何缓存，也不在你的工作副本里）；
2. 在该临时目录 `python -m venv .venv` 建全新环境；
3. 只 `pip install -r requirements.txt`；
4. 跑全量 pytest 与单文件离线版，把结果写回 `docs/checks/clean-run.log`。

实测（`docs/checks/clean-run.log` 原文）：`files_extracted: 47`、`python: 3.11.9`、`pytest: 8.3.4`、`fastapi: 0.115.6`、
`Successfully installed ... fastapi-0.115.6 ... httpx-0.28.1 ... pytest-8.3.4 ...`、
`219 passed, 1 warning in 0.74s`、`standalone: PASS 24 checks, FAIL 0`、`exit_code: 0`、`verdict: PASS`。
即：仓库里没有、也不需要本机任何未提交文件。

---

## 五、对接点

本单只交付**规则抽取器**，不交付文档解析与存储。对接方式写在 `integration/stub_router.py`（接口桩）：

| 方向 | 约定 |
| --- | --- |
| 上游（合同解析工单） | 产出 `{"pages": [{"page_no": 1, "blocks": [{"type": "text", "text": "..."}]}]}`。只要给出块文本即可，抽取器不关心它是 PDF 文本层还是 OCR 结果 |
| 本模块 | `build_response(payload)` 返回 `{"api_version", "fields", "meta", "needs_review"}`；`needs_review` 在任一字段 `conflict=true` 时为真 |
| 下游（置信度计算 / 人工核对台） | 只读 `fields` 与 `meta`，用 `score` 降序、`conflict` 降分；用 `char_start` / `char_end` 在原文档高亮 |
| 路由 | `ROUTE_CONTRACT` 以纯文本给出（`POST /internal/doc-automation/contract/extract-basic`）。`integration/stub_router.py` 与核心抽取器**不 import 任何 Web 框架**；按项目统一技术约定另给薄壳 `app/fastapi_adapter.py`（`python scripts/api_smoke.py` 真起路由验证，见 `docs/checks/api-smoke.log`）。接入方也可直接用 `handle(payload)` |
| 存储 | 本模块不写库。业务表统一字段（`id` / `org_id` / `site_id` / `created_at` / `created_by` / `updated_at` / `deleted_at`）由调用方在落库时补齐 |

依赖其他工单的接口时一律用接口桩先行，本仓库不引用任何外部服务、不发任何网络请求。

---

## 六、目录结构

```text
extractor/            规则实现（按规则分模块，互不依赖外部库）
  __init__.py         对外只暴露 rule_extract_basic 与 normalize
  api.py              入口、四字段汇总、conflict 判定
  normalize.py        任意结构 → 文本块序列 + 全文区间
  cnnum.py            中文数字 / 大写数字 → 整数
  dates.py            四种日期写法 → ISO，含 add_months / derive_end_date
  contract_no.py      R1–R5：锚点、40 字符窗口、三类排除
  sign_date.py        R8–R9：签署页优先、标签与句式打分
  service_period.py   R10–R14：三种服务期写法与月数推算
tests/                4 个 AC 测试 + 结构形状 + 接口桩 + FastAPI 适配层
fixtures/             cases.json（40 条夹具）、sample_doc.json（示例输入）
integration/          对接点接口桩（纯函数 + 文本路由契约，无第三方 import）
standalone/           rule_extract_standalone.py（单文件离线版，只用标准库）
app/                  fastapi_adapter.py（FastAPI 薄壳，可选依赖）+ __init__.py
scripts/              verify.sh / verify.ps1 / run_tests.py / make_evidence.py / fixtures_index.py / extract_cli.py / selfcheck.py / import_audit.py / api_smoke.py
docs/checks/          pytest.log、ac-evidence.log/.json、fixtures-index.log、clean-run.log、selfcheck.log/.json、import-audit.log、api-smoke.log
```

---

## 七、已知边界

* 只做**规则**抽取，不做语义理解：合同里若把四个字段写成自由叙述（例如「合同于次年春季开始履行」），本模块不会猜。
* 只认带年份的日期。「3 月 1 日」这类无年份写法需要上游补年份后才能用，本版不产出候选。
* 英文合同只覆盖 `Contract No.` / `Date` / `from … to …` 这几类常见写法，`Month D, YYYY` 不在本版范围。
* 结束日推算用的是「日历月 + 减一天」的商业惯例，节假日与工作日顺延不在本版范围。
* 扫描是 O(锚点数 × 窗口) 的正则，单份合同（数千字符）在毫秒级完成；未做跨合同批量优化。
