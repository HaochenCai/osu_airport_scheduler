# OSU Airport 运营吞吐 ILP（第一版）

对应 EJOR: Esmaeilbeigi et al., *The multiphase course timetabling problem*, EJOR 300 (2022)。

本版只做**机场运营**：在现有飞机、教员、模拟机下，最大化一周可完成的营运次数。  
不做飞行员培训进度、先修课、毕业节奏。天气与非计划维修是**外生参数**，不进入决策，因此模型是 **ILP**，不是 MINLP。

数据从 Excel 读入。空表也可建模型；没有需求时目标为 0。

---

## 1. 集合

| 符号 | Excel 来源 | 含义 |
|---|---|---|
| \(D\) | `calendar` | 规划日 |
| \(T\) | 由 `calendar` + `config.slot_minutes` 生成 | 时隙；\(T_d\subseteq T\) 为第 \(d\) 天 |
| \(K\) | `users` | 机场使用者（订场的人，不是教学进度对象） |
| \(L\) | `operation_types` | 营运类型 |
| \(L^{F}\subseteq L\) | `kind = air_dual` 或 `air_solo` | 空中营运 |
| \(L^{S}\subseteq L\) | `kind = sim` | 模拟机营运 |
| \(R^{F}\) | `aircraft`（`in_service=1`） | 飞机 |
| \(R^{I}\) | `instructors` | 教员 |
| \(R^{S}\) | `simulators`（`in_service=1`） | 模拟机 |
| \(R^{I}_{\ell},R^{F}_{\ell},R^{S}_{\ell}\) | `*_capability`（空表=全部可用） | 能执行类型 \(\ell\) 的资源 |

时隙按天内连续编号。一次营运必须在同一天内占满连续 \(\Delta_{\ell}\) 个时隙。

---

## 2. 参数（全部来自 Excel 或由其派生）

| 符号 | Excel | 说明 |
|---|---|---|
| \(\Delta_{\ell}\in\mathbb{Z}_{+}\) | `operation_types.duration_slots` | 占用时隙数 |
| \(w_{\ell}\ge 0\) | `operation_types.weight` | 目标权重，默认 1 |
| \(a^{I}_{\ell},a^{F}_{\ell},a^{S}_{\ell}\in\{0,1\}\) | `requires_*` | 是否需要教员 / 飞机 / 模拟机 |
| \(n_{k\ell}\in\mathbb{Z}_{+}\) | `demand` | 用户 \(k\) 在本视野内最多完成 \(\ell\) 的次数 |
| \(\omega_{t}\in[0,1]\) | `weather`，缺省 `config.default_omega` | 时隙 \(t\) 空中可飞比例 |
| \(\mu_{r}\in[0,1]\) | `aircraft.mu`，缺省 `config.default_mu` | 飞机 \(r\) 扣除非计划停场后的可用比例 |
| \(M_{r}\subseteq T\) | `planned_maintenance` | 飞机 \(r\) 计划维修时隙 |
| \(A^{K}_{kt},A^{I}_{rt},A^{F}_{rt},A^{S}_{rt}\) | `availability_*`，空表=开放时间内可用 | 可用性（0/1） |
| \(\alpha^{K}_{k},\alpha^{I}_{r}\) | `users` / `instructors` | 每日最大占用时隙 |
| \(\beta^{K}_{k},\beta^{I}_{r}\) | `users` / `instructors` | 全视野最大占用时隙 |

**天气 / 维修怎么进模型（保持线性）**

- \(\omega_t,\mu_r\) 是常数，不是变量。  
- \(\omega_t=0\)：禁止在 \(t\) 开始空中营运。  
- 飞机空中工时预算（参数乘变量，仍线性）：

\[
\sum_{k\in K}\sum_{\ell\in L^{F}}\sum_{t\in T}\Delta_{\ell}\, y^{F}_{k\ell rt}
\le \mu_r\sum_{t\in T\setminus M_r} A^{F}_{rt}\,\omega_t
\qquad r\in R^{F}.
\]

模拟机不受 \(\omega\) 限制。计划维修只通过 \(M_r\) 和可用性进入。

`demand` 为空且 `config.demand_mode = unconstrained` 时，取 \(n_{k\ell}=|T|\)，用来算“需求不限、资源封顶”的理想上限。

---

## 3. 决策变量（0-1）

只在“可开始”的三元组 \((k,\ell,t)\in\mathcal{F}\) 上建变量。\(\mathcal{F}\) 要求：同一天装得下 \(\Delta_{\ell}\)；用户在占用期内可用；空中营运若 \(\omega_t=0\) 则剔除；存在合格资源。

\[
\begin{aligned}
x_{k\ell t} &\in\{0,1\}
&& \text{用户 }k\text{ 的类型 }\ell\text{ 从时隙 }t\text{ 开始}\\
y^{I}_{k\ell rt} &\in\{0,1\}
&& \text{该次营运使用教员 }r\\
y^{F}_{k\ell rt} &\in\{0,1\}
&& \text{该次营运使用飞机 }r\\
y^{S}_{k\ell rt} &\in\{0,1\}
&& \text{该次营运使用模拟机 }r
\end{aligned}
\]

对应 EJOR 的 \(v_{k\ell},x^{t}_{\ell j},z^{rg}_{\ell j}\)，但去掉 session 编号，用开始时刻区分平行班，因此不需要 Benders 割。

---

## 4. 目标

最大化加权营运次数（EJOR (1.1) 的运营版，无培训优先级 \(\pi_k\)）：

\[
\max \sum_{(k,\ell,t)\in\mathcal{F}} w_{\ell}\, x_{k\ell t}.
\]

记 \(Q^{\star}\) 为最优目标。人数换算在模型外：

\[
N \approx Q^{\star}\big/\bar{q},\qquad
\bar{q}=\text{历史每名活跃用户每周平均订场次数}.
\]

---

## 5. 约束

**需求上界**

\[
\sum_{t:(k,\ell,t)\in\mathcal{F}} x_{k\ell t}\le n_{k\ell}
\qquad k\in K,\;\ell\in L.
\tag{C1}
\]

**资源耦合（lesson group，线性，禁止写成 \(y^I y^F=x\)）**

\[
\sum_{r\in R^{I}_{\ell}} y^{I}_{k\ell rt}=a^{I}_{\ell}\, x_{k\ell t}
\tag{C2}
\]

\[
\sum_{r\in R^{F}_{\ell}} y^{F}_{k\ell rt}=a^{F}_{\ell}\, x_{k\ell t}
\tag{C3}
\]

\[
\sum_{r\in R^{S}_{\ell}} y^{S}_{k\ell rt}=a^{S}_{\ell}\, x_{k\ell t}
\tag{C4}
\]

对每个 \((k,\ell,t)\in\mathcal{F}\)。`air_solo` 取 \(a^{I}=0,a^{F}=1\)；`air_dual` 取 \(a^{I}=a^{F}=1\)；`sim` 取 \(a^{I}=a^{S}=1,a^{F}=0\)。

**占用：同一实体同一时隙最多一次**

记 \(O(\ell,t)=\{\tau\in T: t\le \tau\le t+\Delta_{\ell}-1\}\) 为开始于 \(t\) 的占用集。

\[
\sum_{\substack{(k',\ell,t)\in\mathcal{F}\\k'=k,\;\tau\in O(\ell,t)}} x_{k\ell t}\le 1
\qquad k\in K,\;\tau\in T.
\tag{C5}
\]

\[
\sum_{\substack{(k,\ell,t)\in\mathcal{F}\\\tau\in O(\ell,t)}} y^{I}_{k\ell r t}\le 1
\qquad r\in R^{I},\;\tau\in T.
\tag{C6}
\]

飞机、模拟机同理（C7）（C8）。飞机在 \(t\in M_r\) 或 \(A^{F}_{rt}=0\) 时不建 \(y^{F}\)。

**教员 / 用户工时（EJOR duty 的简化：日上限 + 视野上限）**

\[
\sum_{\substack{(k,\ell,t)\in\mathcal{F}\\\tau\in T_d\cap O(\ell,t)}} y^{I}_{k\ell r t}\le \alpha^{I}_{r}
\qquad r\in R^{I},\;d\in D.
\tag{C9}
\]

\[
\sum_{\substack{(k,\ell,t)\in\mathcal{F}\\\tau\in O(\ell,t)}} y^{I}_{k\ell r t}\le \beta^{I}_{r}
\qquad r\in R^{I}.
\tag{C10}
\]

用户的 \(\alpha^{K},\beta^{K}\) 对 \(x\) 同样书写（C11）（C12）。

**飞机空中工时 × 天气 / 非计划维修参数（C13）** 见第 2 节。模拟机无此式。

---

## 6. 第一版不做

- 先修、cohort、double bubble、shared lesson、飞机构型（EJOR 第 5 节）
- session 编号与 B&CH
- 最大时间跨度、隔夜休息（可在下一版加，仍可保持线性）
- 把 \(\omega,\mu\) 当决策变量，或目标里写利用率比值（那会变成 MINLP）
- 取消后重排（Monte Carlo 层）

---

## 7. Excel 接口

输入工作簿默认 `optimization/data/input_template.xlsx`。  
程序读表、生成时隙、建 ILP、把课表写到输出工作簿。

详见各表表头与 `optimization/excel_io.py`。
